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
    """Longest-first, non-overlapping phrase matches."""
    hits, consumed = [], []
    for entry in phrases:
        phrase = entry[0]
        if len(phrase) < 3:
            continue
        pos = q.find(phrase)
        if pos < 0:
            continue
        span = (pos, pos + len(phrase))
        if any(not (span[1] <= s or span[0] >= e) for s, e in consumed):
            continue
        consumed.append(span)
        hits.append(entry)
    return hits


def resolve_stations(question: str, station_names: list[dict]) -> list[Filter]:
    q = normalise(question)
    out = []
    for st in station_names:
        for candidate in (st["name"], st["name_kn"], st["code"]):
            c = normalise(str(candidate))
            if len(c) >= 3 and c in q:
                out.append(Filter("station", "==", st["name"], str(candidate)))
                break
    return out


def resolve(
    question: str,
    stations: list[dict] | None = None,
    now: datetime | None = None,
    max_candidates: int = 4,
) -> tuple[list[Resolution], RefusalSignal | None]:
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

    idx = index()
    q = normalise(question)
    tokens = set(tokenize(question))

    metric_hits = _phrase_hits(q, idx.metric_phrases)

    if not metric_hits:
        # Fallback: the question names an entity but no measure of it.
        # "theft cases by district" is a count of cases; refusing it would be
        # pedantry, and the default metric is declared in layer.yaml rather
        # than guessed at here.
        for phrase, entity in idx.entity_phrases:
            if phrase in q:
                metric = idx.metrics_by_name.get(entity["default_metric"])
                if metric:
                    # weight 1.6 offsets the generic-opener penalty below: the
                    # phrase IS generic, but here it is the only signal there is.
                    metric_hits = [(phrase, metric, 1.6)]
                    break

    if not metric_hits:
        return [], refusal_by_code("UNRESOLVED_METRIC")

    # Score each distinct metric.
    scored: dict[str, tuple[dict, float, list[str]]] = {}
    for phrase, metric, weight in metric_hits:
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
    for phrase, dim in _phrase_hits(q, idx.dimension_phrases):
        if re.search(rf"\b(by|per|wise|each|ವಾರು|ಪ್ರಕಾರ)\b.{{0,12}}{re.escape(phrase)}", q) \
           or phrase.startswith("by ") or phrase.endswith("wise") or "ವಾರು" in phrase:
            if dim["name"] not in group_by:
                group_by.append(dim["name"])

    # Filters from dimension value vocabulary.
    filters: list[Filter] = []
    for phrase, dim_name, canonical in _phrase_hits(q, idx.value_phrases):
        if not any(f.dimension == dim_name for f in filters):
            filters.append(Filter(dim_name, "==", canonical, phrase))

    if stations:
        filters.extend(resolve_stations(question, stations))

    window = parse_time_window(question, now)
    if window:
        filters.append(window)

    m = re.search(r"\btop (\d+)\b", q)
    limit = int(m.group(1)) if m else None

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
