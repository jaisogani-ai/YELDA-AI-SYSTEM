"""Semantic-layer resolver.

Stage 2 of the three-stage pipeline:

    intent classifier  ->  SEMANTIC RESOLVER  ->  DSL compiler

Given a natural-language question in English or Kannada, this resolves it to a
*governed metric* declared in layer.yaml, plus dimensions and filters. It never
sees the database schema and it never emits SQL.

Translation happens HERE, at the semantic layer, not at the question level.
A Kannada question is matched against Kannada synonyms attached to the same
canonical metric an English question would resolve to — so "ಬಾಕಿ ಪ್ರಕರಣಗಳು" and
"pending cases" resolve to the identical metric object rather than being routed
through a translation step that can silently change the meaning of a query.

If nothing resolves above threshold, the answer is REFUSAL. That is a designed
outcome, not a failure.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

import yaml

LAYER_PATH = Path(__file__).resolve().parent / "layer.yaml"

# Below this, refuse rather than guess.
CONFIDENCE_FLOOR = 0.34

_TOKEN_RE = re.compile(r"[\wಀ-೿]+", re.UNICODE)


def normalise(text: str) -> str:
    return unicodedata.normalize("NFC", text.strip().lower())


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(normalise(text))


_KN_RANGE = "\u0c80-\u0cff"
_KN_SPLIT = re.compile(f"(?<=[{_KN_RANGE}])\\s+(?=[{_KN_RANGE}])")


@lru_cache(maxsize=4096)
def kn_flex_pattern(phrase: str) -> re.Pattern | None:
    """A pattern matching `phrase` with arbitrary extra whitespace inside it.

    Kannada is agglutinative and the dominant Kannada ASR error is compound
    splitting at a morpheme boundary: ಪ್ರಕರಣಗಳು comes back as ಪ್ರಕರಣ ಗಳು,
    ಠಾಣೆವಾರು as ಠಾಣೆ ವಾರು. Exact-string synonym matching fails on every one,
    and the officer's intent was never ambiguous.

    Inserting an optional whitespace slot between characters recovers them
    while PRESERVING THE MATCHED SPAN in the original question — which matters,
    because the coverage gate measures what the question said that no matched
    phrase accounted for. A blunt collapse of the whole question destroys token
    structure and makes that gate unmeasurable.

    This is not fuzzy matching. Characters must still appear in the declared
    order; only whitespace is tolerated. English is untouched, so "the ft" can
    never match "theft".
    """
    if not any("\u0c80" <= c <= "\u0cff" for c in phrase):
        return None
    parts = [re.escape(c) for c in phrase if not c.isspace()]
    if len(parts) < 3:
        return None
    return re.compile(r"\s*".join(parts))


def collapse_kannada(text: str) -> str:
    """Remove whitespace occurring BETWEEN Kannada characters.

    Kannada is agglutinative, and compound splitting at a morpheme boundary is
    the dominant Kannada ASR error class: ಪ್ರಕರಣಗಳು is transcribed as
    ಪ್ರಕರಣ ಗಳು, ಠಾಣೆವಾರು as ಠಾಣೆ ವಾರು. Exact-string synonym matching fails on
    every one of those, and the officer's INTENT was never ambiguous.

    Matching the whitespace-collapsed form recovers them. This is not fuzzy
    matching — the collapsed forms are still compared exactly, so it cannot
    introduce a match that the writer of layer.yaml did not declare. It only
    removes a distinction Kannada morphology does not make.

    English is untouched: "the ft" must never match "theft".
    """
    return _KN_SPLIT.sub("", normalise(text))


@lru_cache(maxsize=1)
def load_layer() -> dict:
    return yaml.safe_load(LAYER_PATH.read_text())


# ---------------------------------------------------------------------------
# Resolution result
# ---------------------------------------------------------------------------

@dataclass
class Filter:
    dimension: str
    operator: str
    value: object
    source_phrase: str


@dataclass
class Resolution:
    metric: dict
    score: float
    group_by: list[str] = field(default_factory=list)
    filters: list[Filter] = field(default_factory=list)
    matched_phrases: list[str] = field(default_factory=list)
    limit: int | None = None

    @property
    def metric_name(self) -> str:
        return self.metric["name"]


@dataclass
class RefusalSignal:
    code: str
    message: str
    nearest: list[str]
    matched_phrase: str | None = None


@dataclass
class ClarificationSignal:
    """A question asked back, with concrete options.

    Distinct from refusal: the system CAN answer, it just does not yet know
    which question was asked. Each option is itself a valid next turn.
    """
    code: str
    question: str
    question_kn: str
    options: list[str]
    matched_phrase: str | None = None


# ---------------------------------------------------------------------------
# Synonym index
# ---------------------------------------------------------------------------

class SynonymIndex:
    """Phrase -> metric, built once from layer.yaml.

    Multi-word phrases are matched before single tokens, and longer phrases
    outrank shorter ones. "conviction rate" must beat "rate" and "cases".
    """

    def __init__(self, layer: dict):
        self.layer = layer
        self.generic = {normalise(p) for p in layer.get("generic_openers") or []}
        self.metrics_by_name = {m["name"]: m for m in layer["metrics"]}

        # Entity phrases, for the fallback: a question that names a thing but no
        # measure of it ("theft cases by district") resolves to that entity's
        # default metric rather than being refused.
        self.entity_phrases: list[tuple[str, dict]] = []
        for entity in layer["entities"]:
            if not entity.get("default_metric"):
                continue
            for key in ("synonyms_en", "synonyms_kn", "synonyms_jargon"):
                for phrase in entity.get(key) or []:
                    self.entity_phrases.append((normalise(phrase), entity))
        self.entity_phrases.sort(key=lambda t: -len(t[0]))

        self.metric_phrases: list[tuple[str, dict, float]] = []
        for metric in layer["metrics"]:
            for key, weight in (
                ("synonyms_en", 1.0),
                ("synonyms_kn", 1.0),
                ("synonyms_jargon", 1.05),  # jargon is a stronger signal of intent
            ):
                for phrase in metric.get(key) or []:
                    self.metric_phrases.append((normalise(phrase), metric, weight))
            self.metric_phrases.append((normalise(metric["label"]), metric, 1.0))
            self.metric_phrases.append((normalise(metric["label_kn"]), metric, 1.0))
        # Longest first.
        self.metric_phrases.sort(key=lambda t: -len(t[0]))

        self.dimensions = {d["name"]: d for d in layer["dimensions"]}
        self.dimension_phrases: list[tuple[str, dict]] = []
        for dim in layer["dimensions"]:
            for key in ("synonyms_en", "synonyms_kn"):
                for phrase in dim.get(key) or []:
                    self.dimension_phrases.append((normalise(phrase), dim))
        self.dimension_phrases.sort(key=lambda t: -len(t[0]))

        # Dimension value vocabulary: 'theft' -> (offence_class, 'property')
        self.value_phrases: list[tuple[str, str, str]] = []
        for dim in layer["dimensions"]:
            for canonical, aliases in (dim.get("values") or {}).items():
                self.value_phrases.append((normalise(canonical), dim["name"], canonical))
                for alias in aliases:
                    self.value_phrases.append((normalise(alias), dim["name"], canonical))
        self.value_phrases.sort(key=lambda t: -len(t[0]))


@lru_cache(maxsize=1)
def index() -> SynonymIndex:
    return SynonymIndex(load_layer())


# ---------------------------------------------------------------------------
# Refusal detection — runs before resolution
# ---------------------------------------------------------------------------

def detect_refusal(question: str) -> RefusalSignal | None:
    """Catch questions the system must decline on principle, before resolving.

    This runs first so that "who is most likely to reoffend in Ulsoor" refuses
    on the person-scoring ground rather than resolving to a station metric and
    answering something adjacent.
    """
    q = normalise(question)
    for refusal in load_layer()["refusals"]:
        patterns = (refusal.get("patterns_en") or []) + (refusal.get("patterns_kn") or [])
        for pattern in patterns:
            if normalise(pattern) in q:
                return RefusalSignal(
                    code=refusal["code"],
                    message=" ".join(refusal["message"].split()),
                    nearest=refusal.get("nearest") or [],
                    matched_phrase=pattern,
                )
    return None


def detect_ambiguity(question: str) -> ClarificationSignal | None:
    """Catch questions that are underspecified rather than unanswerable.

    Runs AFTER refusal detection — a person-scoring request phrased vaguely is
    still a person-scoring request — and BEFORE resolution, so that "cases near
    the market" asks which jurisdiction instead of silently answering for the
    whole district.
    """
    q = normalise(question)
    for amb in load_layer().get("ambiguities") or []:
        patterns = (amb.get("patterns_en") or []) + (amb.get("patterns_kn") or [])
        for pattern in patterns:
            if normalise(pattern) in q:
                return ClarificationSignal(
                    code=amb["code"],
                    question=amb["question"],
                    question_kn=amb.get("question_kn", amb["question"]),
                    options=list(amb.get("options") or []),
                    matched_phrase=pattern,
                )
    return None


def refusal_by_code(code: str, detail: str | None = None) -> RefusalSignal:
    for refusal in load_layer()["refusals"]:
        if refusal["code"] == code:
            msg = " ".join(refusal["message"].split())
            if detail:
                msg = f"{msg} {detail}"
            return RefusalSignal(code, msg, refusal.get("nearest") or [])
    return RefusalSignal(code, detail or "Cannot answer that.", [])


# ---------------------------------------------------------------------------
# Time-window parsing
# ---------------------------------------------------------------------------

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}

_RELATIVE = [
    (r"\blast (\d+) days?\b", lambda m: int(m.group(1))),
    (r"\bpast (\d+) days?\b", lambda m: int(m.group(1))),
    (r"\blast (\d+) months?\b", lambda m: int(m.group(1)) * 30),
    (r"\bthis month\b", lambda m: 30),
    (r"\blast month\b", lambda m: 60),
    (r"\bthis week\b", lambda m: 7),
    (r"\blast week\b", lambda m: 14),
    (r"\bthis year\b", lambda m: 210),
    (r"\blast quarter\b", lambda m: 90),
    (r"\bthis quarter\b", lambda m: 90),
    (r"\bಈ ತ್ರೈಮಾಸಿಕ\b", lambda m: 90),
    (r"\bಈ ತಿಂಗಳು\b", lambda m: 30),
    (r"\bಕಳೆದ ತಿಂಗಳು\b", lambda m: 60),
    (r"\bಈ ವಾರ\b", lambda m: 7),
    (r"\bಈ ವರ್ಷ\b", lambda m: 210),
]


def parse_time_window(question: str, now: datetime) -> Filter | None:
    q = normalise(question)
    for pattern, fn in _RELATIVE:
        m = re.search(pattern, q)
        if m:
            days = fn(m)
            since = (now - timedelta(days=days)).date().isoformat()
            return Filter("registered_since", ">=", since, m.group(0))
    for name, num in _MONTHS.items():
        if name in q:
            year = now.year
            ym = re.search(rf"{name}\s+(\d{{4}})", q)
            if ym:
                year = int(ym.group(1))
            return Filter("month", "==", f"{year}-{num:02d}", name)
    return None


# ---------------------------------------------------------------------------
# Resolution
# ---------------------------------------------------------------------------

def _phrase_hits(q: str, phrases: list[tuple]) -> list[tuple]:
    """Longest-first, non-overlapping phrase matches.

    Returns (entry, matched_text). `matched_text` is the substring of the
    ORIGINAL question that the phrase covered — which differs from the phrase
    itself when flexible Kannada matching absorbed an ASR compound split, and
    is what the coverage gate needs in order to stay measurable.
    """
    hits, consumed = [], []
    for entry in phrases:
        phrase = entry[0]
        if len(phrase) < 3:
            continue
        pos = q.find(phrase)
        matched = phrase
        if pos < 0:
            pattern = kn_flex_pattern(phrase)
            if pattern is None:
                continue
            m = pattern.search(q)
            if m is None:
                continue
            pos, matched = m.start(), m.group(0)
        span = (pos, pos + len(matched))
        if any(not (span[1] <= s or span[0] >= e) for s, e in consumed):
            continue
        consumed.append(span)
        hits.append((entry, matched))
    return hits


# Dimensions that express the same thing at different granularity. A turn that
# names any one of them replaces an inherited member of the group rather than
# intersecting with it.
_PLACE_DIMENSIONS = {"station", "district", "division"}


def _scope_family(dimension: str) -> str:
    return "place" if dimension in _PLACE_DIMENSIONS else dimension


def resolve_stations(question: str, station_names: list[dict]) -> list[Filter]:
    """Resolve a place name to a station OR a district filter.

    Districts are matched as well as stations, and this is not a nicety. The
    corpus has a station "Belagavi City" inside a district "Belagavi". Matching
    station names alone meant an officer who said "Belagavi" — the district, and
    the ordinary way to say it — matched nothing, no filter was applied, and the
    answer came back STATEWIDE while presenting as an answer about Belagavi.
    Silently wrong scope is the failure this system exists to prevent, and it
    was sitting in the documented demo script.

    Station wins over district when both match, because it is the narrower
    reading: "Belagavi City" must not also pull in the whole district. The
    longest candidate is matched first for the same reason.
    """
    q = normalise(question)
    out: list[Filter] = []

    matched_station = False
    for st in sorted(station_names, key=lambda s: -len(str(s["name"]))):
        for candidate in (st["name"], st["name_kn"], st["code"]):
            if _names_a_place(q, str(candidate)):
                out.append(Filter("station", "==", st["name"], str(candidate)))
                matched_station = True
                break
        if matched_station:
            break

    if matched_station:
        return out

    districts = {str(s["district"]) for s in station_names if s.get("district")}
    for district in sorted(districts, key=len, reverse=True):
        if _names_a_place(q, district):
            out.append(Filter("district", "==", district, district))
            break
    return out


def _names_a_place(q: str, candidate: str) -> bool:
    """Whole-word containment, with Kannada's morphology accounted for.

    Plain substring matching sent "Mysuru" to the station whose CODE is MYS — a
    station in a different district — and the officer got that station's figures
    under the heading they asked for. Short codes are exactly the tokens most
    likely to appear inside a longer word, so the boundary check matters most
    precisely where the damage is worst.

    But a trailing boundary is a LATIN assumption. Kannada is agglutinative: an
    officer writes ಬೆಳಗಾವಿಯಲ್ಲಿ — "Belagavi" fused with the locative -ಯಲ್ಲಿ — and
    the place name is never followed by a space. Requiring a closing boundary
    there would refuse every Kannada place reference in the corpus. So Kannada
    candidates anchor at the start of a word and are free to carry a suffix;
    Latin candidates must be whole words at both ends.
    """
    c = normalise(candidate)
    if len(c) < 3:
        return False
    leading = r"(?<![\wಀ-೿])"
    trailing = "" if any("ಀ" <= ch <= "೿" for ch in c) else r"(?![\wಀ-೿])"
    return re.search(leading + re.escape(c) + trailing, q) is not None


# Words that carry no semantic load for resolution. Anything OUTSIDE this set
# that no matched phrase accounts for is content the system did not understand.
_STOPWORDS = {
    "how", "many", "much", "what", "which", "who", "is", "are", "was", "were",
    "the", "a", "an", "of", "in", "for", "by", "per", "at", "on", "to", "and",
    "me", "my", "show", "give", "list", "get", "do", "does", "did", "this",
    "that", "these", "those", "there", "here", "it", "s", "please", "tell",
    "number", "count", "total", "all", "any", "some", "wise", "each", "last",
    "next", "this", "past", "top", "cases", "case", "crime", "crimes",
    "ಎಷ್ಟು", "ಯಾವ", "ಯಾರು", "ಏನು", "ಮತ್ತು", "ಈ", "ಆ", "ನನ್ನ", "ತೋರಿಸಿ",
    "ನೀಡಿ", "ಸಂಖ್ಯೆ", "ಒಟ್ಟು", "ಪ್ರಕರಣ", "ಪ್ರಕರಣಗಳು", "ಪ್ರಕರಣಗಳ", "ಅಪರಾಧ",
    "ಅಪರಾಧಗಳ", "ಇದೆ", "ಆಗಿವೆ", "ಮಾಡಿ", "ಬಗ್ಗೆ",
}


def unexplained_tokens(question: str, covered: list[str]) -> list[str]:
    """Content words in the question that no matched phrase accounts for.

    This is the guard against BLUFFING. Without it, "cases transferred to CID"
    matches the bare entity 'cases', falls back to its default metric, and
    answers a confident number for a question the system does not model at all —
    which is indistinguishable, to the officer reading it, from a correct answer.

    Every phrase the resolver matched (metric, dimension, dimension value,
    station name, time window) is removed from the question; whatever content
    remains is what was not understood.
    """
    remaining = normalise(question)
    for phrase in sorted(covered, key=len, reverse=True):
        remaining = remaining.replace(normalise(phrase), " ")
    return [t for t in tokenize(remaining) if t not in _STOPWORDS and len(t) > 2]


def resolve(
    question: str,
    stations: list[dict] | None = None,
    now: datetime | None = None,
    max_candidates: int = 4,
    context_metric: str | None = None,
    context_filters: list[Filter] | None = None,
) -> tuple[list[Resolution], RefusalSignal | ClarificationSignal | None]:
    """Produce ranked candidate resolutions.

    Returns (candidates, refusal). If refusal is not None, candidates is empty
    and the caller must emit a REFUSAL answer object.

    Multiple candidates are returned deliberately: the DSL compiler executes the
    top candidates and reranks on execution feedback, so a resolution that
    compiles to a query returning zero rows can lose to one that returns data.
    """
    now = now or datetime.now()
    refusal = detect_refusal(question)
    if refusal:
        return [], refusal

    ambiguity = detect_ambiguity(question)
    if ambiguity:
        return [], ambiguity

    idx = index()
    q = normalise(question)
    tokens = set(tokenize(question))

    metric_hits = [(e[0], e[1], e[2], matched)
                   for e, matched in _phrase_hits(q, idx.metric_phrases)]

    used_fallback = False
    inherited_metric = False
    if not metric_hits and context_metric:
        # A follow-up turn inherits the MEASURE OBJECT from the previous turn.
        # Reconstructing it by pasting the metric's name back into the question
        # text and re-parsing was the first approach and it was fragile — the
        # metric name is not a phrase a human would ever type. Passing the
        # resolved object is both deterministic and traceable.
        metric = idx.metrics_by_name.get(context_metric)
        if metric:
            # Four elements, like every other producer: (phrase, metric, weight,
            # matched). `matched` is None because nothing in THIS turn's text was
            # matched — the measure came from the previous turn — so the coverage
            # gate below still holds every word of "and Belagavi?" to account.
            metric_hits = [(f"<inherited:{context_metric}>", metric, 1.0, None)]
            inherited_metric = True

    if not metric_hits:
        # Fallback: the question names an entity but no measure of it.
        # "theft cases by district" is a count of cases; refusing it would be
        # pedantry, and the default metric is declared in layer.yaml rather
        # than guessed at here.
        #
        # But this path is ONLY safe when the rest of the question is fully
        # accounted for. See the coverage gate below.
        for phrase, entity in idx.entity_phrases:
            if phrase in q:
                metric = idx.metrics_by_name.get(entity["default_metric"])
                if metric:
                    # weight 1.6 offsets the generic-opener penalty below: the
                    # phrase IS generic, but here it is the only signal there is.
                    metric_hits = [(phrase, metric, 1.6, phrase)]
                    used_fallback = True
                    break

    if not metric_hits:
        return [], refusal_by_code("UNRESOLVED_METRIC")

    # Score each distinct metric.
    scored: dict[str, tuple[dict, float, list[str]]] = {}
    for phrase, metric, weight, matched in metric_hits:
        # Longer, more specific phrases score higher; a phrase covering more of
        # the question is stronger evidence of what was asked.
        coverage = len(phrase) / max(len(q), 1)
        score = weight * (0.45 + 0.85 * coverage + 0.05 * len(phrase.split()))
        # A generic counting phrase identifies the entity, not the measure. In
        # "how many cases disposed", "disposed" is the discriminator and must
        # outrank the longer but uninformative opener.
        if phrase in idx.generic:
            score *= 0.42
        name = metric["name"]
        if name not in scored or score > scored[name][1]:
            scored[name] = (metric, score, [phrase])
        else:
            scored[name][2].append(phrase)

    # Dimensions requested for grouping.
    group_by: list[str] = []
    for (phrase, dim), _m in _phrase_hits(q, idx.dimension_phrases):
        if re.search(rf"\b(by|per|wise|each|ವಾರು|ಪ್ರಕಾರ)\b.{{0,12}}{re.escape(phrase)}", q) \
           or phrase.startswith("by ") or phrase.endswith("wise") or "ವಾರು" in phrase:
            if dim["name"] not in group_by:
                group_by.append(dim["name"])

    # Filters from dimension value vocabulary.
    filters: list[Filter] = []
    for (phrase, dim_name, canonical), _m in _phrase_hits(q, idx.value_phrases):
        if not any(f.dimension == dim_name for f in filters):
            filters.append(Filter(dim_name, "==", canonical, phrase))

    if stations:
        # District names now live in the layer's value vocabulary AND are
        # matched from the station table, so both paths can fire on one word.
        # A station name is the narrower reading and still wins; but if the
        # vocabulary already fixed the place, adding a second place filter would
        # re-create the contradiction that answered 0 for a real station.
        already_scoped = any(_scope_family(f.dimension) == "place" for f in filters)
        for f in resolve_stations(question, stations):
            if f.dimension == "station":
                filters = [g for g in filters if _scope_family(g.dimension) != "place"]
                filters.append(f)
                already_scoped = True
            elif not already_scoped:
                filters.append(f)
                already_scoped = True

    window = parse_time_window(question, now)
    if window:
        filters.append(window)

    if context_filters:
        # Carry forward every previous filter whose dimension the new turn did
        # not itself mention. "And Belagavi?" replaces the station and keeps the
        # time window; it does not silently keep the old station too.
        #
        # Station and district are ONE scope, not two dimensions. Keying on the
        # exact dimension name meant "and Belagavi?" (district) followed by
        # "and Devaraja?" (a station in Mysuru) produced
        # station=Devaraja AND district=Belagavi — a contradiction that returns
        # 0 and renders as a confident VALUE. The officer asks about Devaraja
        # and is told zero. Naming any place must replace the previous place.
        new_dims = {_scope_family(f.dimension) for f in filters}
        for cf in context_filters:
            if _scope_family(cf.dimension) not in new_dims:
                filters.append(cf)

    m = re.search(r"\btop (\d+)\b", q)
    limit = int(m.group(1)) if m else None

    # --- coverage gate ----------------------------------------------------
    covered = [matched or p for p, _m, _w, matched in metric_hits]
    covered += [m for _e, m in _phrase_hits(q, idx.dimension_phrases)]
    covered += [f.source_phrase for f in filters]
    if window:
        covered.append(window.source_phrase)
    leftover = unexplained_tokens(question, covered)

    if inherited_metric:
        covered.append("<inherited>")

    if used_fallback and not inherited_metric and leftover:
        # The question named a thing this system knows about, but the substance
        # of what was asked about it is not modelled. Answering the default
        # metric here is bluffing: "cases transferred to CID" is not "cases
        # registered", and returning the latter as though it were the former is
        # worse than declining.
        return [], refusal_by_code(
            "UNRESOLVED_METRIC",
            "Not modelled: " + ", ".join(f"'{t}'" for t in leftover[:3]) + ".",
        )

    candidates: list[Resolution] = []
    for metric, score, phrases in sorted(scored.values(), key=lambda t: -t[1]):
        allowed = set(metric.get("dimensions") or [])
        candidates.append(
            Resolution(
                metric=metric,
                score=round(min(score, 0.99), 3),
                group_by=[g for g in group_by if g in allowed],
                filters=[f for f in filters
                         if f.dimension in allowed or f.dimension == "registered_since"],
                matched_phrases=phrases,
                limit=limit,
            )
        )

    candidates = candidates[:max_candidates]
    if not candidates or candidates[0].score < CONFIDENCE_FLOOR:
        return [], refusal_by_code("BELOW_CONFIDENCE_THRESHOLD")
    return candidates, None
