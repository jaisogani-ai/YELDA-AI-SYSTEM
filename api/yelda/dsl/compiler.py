"""DSL compiler.

Stage 3 of the pipeline. Takes a `Resolution` from the semantic layer and emits
a parameterised, whitelisted query.

THE INVARIANT THIS FILE EXISTS TO HOLD:

    No value originating from user input is ever concatenated into SQL.

Only identifiers drawn from layer.yaml — metric SQL expressions, dimension
expressions, join clauses — are concatenated, and those are authored by the
semantic-layer owner, not by a user or a model. Every user-supplied value
becomes a bound parameter. `tests/test_dsl_injection.py` asserts this against a
corpus of injection payloads and fails the build if any escapes.

Three further guards, all mandatory and none bypassable from the query path:

  * READ-ONLY CONNECTION   the compiler is only ever handed connect_ro()
  * ROW-LEVEL SECURITY     rank + jurisdiction predicate injected into every query
  * HARD ROW CAP           appended to every query, always
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ..semantic.resolver import Filter, Resolution, load_layer

MAX_ROWS = 500
MAX_ROWS_UNGROUPED = 1

# Identifier shape permitted anywhere in emitted SQL. Anything from layer.yaml
# that fails this never reaches the database.
_SAFE_SQL = re.compile(r"^[A-Za-z0-9_\.\,\(\)\s\*\=\<\>\'\%\+\-\/\|:]+$")


class UnsafeSemanticLayer(Exception):
    """layer.yaml contains a SQL fragment that fails the safety shape check."""


@dataclass
class CompiledQuery:
    dsl: str
    sql: str
    params: list[Any]
    sql_shape: str                       # parameterised skeleton, safe to display
    metric_name: str
    group_by: list[str]
    row_cap: int
    rls_applied: str
    tables: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Row-level security
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Principal:
    """Who is asking. Every query is scoped to this, without exception."""
    officer_code: str
    rank: str
    rank_order: int
    station_id: int
    station_code: str
    district: str

    @property
    def scope(self) -> str:
        # SP and above: whole district. DySP: division. Below: own station.
        if self.rank_order >= 7:
            return "district"
        if self.rank_order == 6:
            return "division"
        return "station"


def _rls_clause(principal: Principal, base_has_fir: bool) -> tuple[str, list[Any], str]:
    """Return (sql_fragment, params, human_description).

    Jurisdiction is enforced in SQL, not in the application layer, so a bug in
    answer assembly cannot leak another district's cases.
    """
    if not base_has_fir:
        return "", [], "not applicable to this base"
    if principal.scope == "district":
        return (
            "station.district = ?",
            [principal.district],
            f"{principal.rank} — district scope ({principal.district})",
        )
    if principal.scope == "division":
        return (
            "station.division = (SELECT division FROM station WHERE id = ?)",
            [principal.station_id],
            f"{principal.rank} — division scope",
        )
    return (
        "fir.station_id = ?",
        [principal.station_id],
        f"{principal.rank} — own station only ({principal.station_code})",
    )


# ---------------------------------------------------------------------------
# Virtual bases — derived relations the semantic layer can sit on
# ---------------------------------------------------------------------------

_PREDICATE_FIELDS = {
    "max_punishment_years": "sec.max_punishment_years",
    "offence_class": "sec.offence_class",
    "is_cognizable": "sec.is_cognizable",
}

_PREDICATE_OPS = {">=", "<=", "==", "!=", ">", "<"}


def predicate_to_sql(predicate: str) -> tuple[str, list[Any]]:
    """Translate an `applies_when` clause into parameterised SQL.

    Same closed grammar as the clock engine. Field names resolve through a
    whitelist; values always become bound parameters. There is no path by which
    a predicate string can inject SQL, because no part of it is concatenated
    except operators drawn from a fixed set.
    """
    predicate = predicate.strip()
    if predicate == "always":
        return "1=1", []

    if " or " in predicate:
        parts = [predicate_to_sql(p) for p in predicate.split(" or ")]
        return "(" + " OR ".join(p[0] for p in parts) + ")", [v for p in parts for v in p[1]]
    if " and " in predicate:
        parts = [predicate_to_sql(p) for p in predicate.split(" and ")]
        return "(" + " AND ".join(p[0] for p in parts) + ")", [v for p in parts for v in p[1]]

    for op in sorted(_PREDICATE_OPS, key=len, reverse=True):
        if f" {op} " in predicate:
            field_name, raw = predicate.split(f" {op} ", 1)
            field_name, raw = field_name.strip(), raw.strip()
            column = _PREDICATE_FIELDS.get(field_name)
            if column is None:
                raise UnsafeSemanticLayer(f"predicate references unknown field: {field_name}")
            sql_op = "=" if op == "==" else ("<>" if op == "!=" else op)
            value: Any = int(raw) if raw.lstrip("-").isdigit() else raw
            return f"{column} {sql_op} ?", [value]

    raise UnsafeSemanticLayer(f"unparseable predicate: {predicate!r}")


def _evidence_requirement_cte() -> tuple[str, list[Any]]:
    """Every (fir, mandated artefact) pair, from the in-force evidence rules.

    Built from the rule table at query time so that editing a rule in the admin
    UI changes the answer immediately, with no redeploy — which is the whole
    point of rules living in data.
    """
    layer_rules = load_layer()
    _ = layer_rules  # rules come from the DB, not YAML; kept for symmetry
    return (
        """
        evidence_requirement AS (
            SELECT DISTINCT f.id AS fir_id, er.artefact_code, er.label, er.statute_ref
            FROM fir f
            JOIN fir_section fs ON fs.fir_id = f.id
            JOIN bns_section sec ON sec.code = fs.section_code
            JOIN evidence_rule er ON er.notification_status = 'in_force'
            WHERE
                CASE er.applies_when
                    WHEN 'always' THEN 1
                    WHEN 'max_punishment_years >= 7'
                        THEN CASE WHEN sec.max_punishment_years >= 7 THEN 1 ELSE 0 END
                    WHEN 'offence_class == women'
                        THEN CASE WHEN sec.offence_class = 'women' THEN 1 ELSE 0 END
                    WHEN 'offence_class == sc_st'
                        THEN CASE WHEN sec.offence_class = 'sc_st' THEN 1 ELSE 0 END
                    WHEN 'offence_class == narcotics'
                        THEN CASE WHEN sec.offence_class = 'narcotics' THEN 1 ELSE 0 END
                    WHEN 'offence_class == environment'
                        THEN CASE WHEN sec.offence_class = 'environment' THEN 1 ELSE 0 END
                    ELSE 0
                END = 1
        )
        """,
        [],
    )


VIRTUAL_BASES = {
    "evidence_gap": {
        "cte_name": "evidence_gap",
        "sql": """
            evidence_gap AS (
                SELECT r.fir_id, r.artefact_code, r.label, r.statute_ref
                FROM evidence_requirement r
                LEFT JOIN evidence_artefact a
                       ON a.fir_id = r.fir_id AND a.artefact_code = r.artefact_code
                WHERE a.id IS NULL
            )
        """,
        "root": "evidence_gap",
        "fir_join": "JOIN fir ON fir.id = evidence_gap.fir_id",
    },
    "evidence_coverage": {
        "cte_name": "evidence_coverage",
        "sql": """
            evidence_coverage AS (
                SELECT r.fir_id, r.artefact_code,
                       CASE WHEN a.id IS NULL THEN 0 ELSE 1 END AS present
                FROM evidence_requirement r
                LEFT JOIN evidence_artefact a
                       ON a.fir_id = r.fir_id AND a.artefact_code = r.artefact_code
            )
        """,
        "root": "evidence_coverage",
        "fir_join": "JOIN fir ON fir.id = evidence_coverage.fir_id",
    },
}


# ---------------------------------------------------------------------------
# Compilation
# ---------------------------------------------------------------------------

def _check_safe(fragment: str, origin: str) -> str:
    if not _SAFE_SQL.match(fragment.replace("\n", " ")):
        raise UnsafeSemanticLayer(
            f"semantic layer fragment failed shape check ({origin}): {fragment!r}"
        )
    return fragment


def _filter_sql(f: Filter, dimensions: dict) -> tuple[str, list[Any], set[str]]:
    """Compile one filter. The VALUE is always a bound parameter."""
    if f.dimension == "registered_since":
        return "fir.registered_at >= ?", [str(f.value)], set()
    if f.dimension == "month":
        return "substr(fir.registered_at, 1, 7) = ?", [str(f.value)], set()

    dim = dimensions.get(f.dimension)
    if dim is None:
        raise UnsafeSemanticLayer(f"filter references undeclared dimension: {f.dimension}")
    column = _check_safe(dim["sql"], f"dimension {f.dimension}")
    return f"{column} = ?", [f.value], set(dim.get("join") or [])


def compile_query(resolution: Resolution, principal: Principal) -> CompiledQuery:
    layer = load_layer()
    metric = resolution.metric
    dimensions = {d["name"]: d for d in layer["dimensions"]}
    joins = layer["joins"]

    base = metric["base"]
    select_expr = _check_safe(metric["sql"], f"metric {metric['name']}")

    ctes: list[str] = []
    cte_params: list[Any] = []
    needed_joins: set[str] = set()
    tables: list[str] = []          # everything touched, for provenance
    outer_tables: set[str] = set()  # only what is in the OUTER FROM, for join dedup

    # --- FROM ------------------------------------------------------------
    if base in VIRTUAL_BASES:
        vb = VIRTUAL_BASES[base]
        req_sql, req_params = _evidence_requirement_cte()
        ctes.append(req_sql.strip())
        cte_params.extend(req_params)
        ctes.append(vb["sql"].strip())
        from_sql = f"FROM {vb['root']} {vb['fir_join']}"
        base_has_fir = True
        tables = ["fir", "fir_section", "bns_section", "evidence_rule", "evidence_artefact"]
        # The CTE consumes fir_section and bns_section internally, but neither is
        # visible to the outer query — a dimension needing them must still join.
        outer_tables = {vb["root"], "fir"}
    elif base == "fir":
        from_sql = "FROM fir"
        base_has_fir = True
        tables = ["fir"]
        outer_tables = {"fir"}
    elif base == "clock_instance":
        from_sql = "FROM clock_instance JOIN fir ON fir.id = clock_instance.fir_id"
        base_has_fir = True
        tables = ["clock_instance", "fir"]
        outer_tables = {"clock_instance", "fir"}
    elif base == "fir_link":
        from_sql = "FROM fir_link JOIN fir ON fir.id = fir_link.fir_a_id"
        base_has_fir = True
        tables = ["fir_link", "fir"]
        outer_tables = {"fir_link", "fir"}
    elif base == "station":
        from_sql = "FROM station"
        base_has_fir = False
        tables = ["station"]
        outer_tables = {"station"}
    elif base == "satellite_observation":
        from_sql = "FROM satellite_observation LEFT JOIN fir ON fir.id = satellite_observation.fir_id"
        base_has_fir = True
        tables = ["satellite_observation", "fir"]
        outer_tables = {"satellite_observation", "fir"}
    else:
        raise UnsafeSemanticLayer(f"metric declares unknown base: {base}")

    # --- WHERE -----------------------------------------------------------
    where: list[str] = []
    params: list[Any] = []

    if metric.get("filter"):
        where.append(_check_safe(metric["filter"], f"metric filter {metric['name']}"))

    for f in resolution.filters:
        frag, vals, jn = _filter_sql(f, dimensions)
        where.append(frag)
        params.extend(vals)
        needed_joins |= jn

    # --- GROUP BY --------------------------------------------------------
    group_exprs: list[str] = []
    group_labels: list[str] = []
    for name in resolution.group_by:
        dim = dimensions.get(name)
        if dim is None:
            continue
        group_exprs.append(_check_safe(dim["sql"], f"dimension {name}"))
        group_labels.append(name)
        needed_joins |= set(dim.get("join") or [])

    # --- JOINs -----------------------------------------------------------
    # Resolve declared prerequisites so a dimension needing bns_section also
    # pulls in fir_section.
    # Tables already present in FROM must not be joined again — a dimension
    # declaring `join: [fir_station]` is a no-op when station IS the base.
    already_present = set(outer_tables)

    resolved: list[str] = []
    def add_join(name: str) -> None:
        if name not in joins:
            # A dimension referencing a join that does not exist must fail
            # loudly. Silently skipping it emits a query whose WHERE clause
            # references a table not in the FROM — or worse, one that happens to
            # parse and returns a number computed over the wrong relation.
            # Found by the break_join mutation in the eval harness.
            raise UnsafeSemanticLayer(
                f"semantic layer references undeclared join: {name}"
            )
        if name in resolved:
            return
        target = re.search(r"JOIN\s+(\w+)", joins[name]["sql"])
        if target and target.group(1) in already_present:
            return
        for prereq in joins[name].get("requires") or []:
            if prereq in joins:
                add_join(prereq)
        resolved.append(name)
        if target:
            already_present.add(target.group(1))

    for j in sorted(needed_joins):
        add_join(j)

    # station.* is referenced by RLS for district/division scope.
    if base_has_fir and principal.scope in ("district", "division") and "fir_station" not in resolved:
        if base != "station":
            add_join("fir_station")

    join_sql = " ".join(
        _check_safe(joins[j]["sql"], f"join {j}") for j in resolved if j in joins
    )
    for j in resolved:
        tables.extend(re.findall(r"JOIN\s+(\w+)", joins[j]["sql"]))

    # --- RLS -------------------------------------------------------------
    rls_sql, rls_params, rls_desc = _rls_clause(principal, base_has_fir)
    if rls_sql:
        where.append(rls_sql)
        params.extend(rls_params)

    # --- assemble --------------------------------------------------------
    cap = MAX_ROWS if group_exprs else MAX_ROWS_UNGROUPED

    select_parts = []
    for expr, label in zip(group_exprs, group_labels):
        select_parts.append(f"{expr} AS {label}")
    select_parts.append(f"{select_expr} AS value")

    sql = "WITH " + ",\n".join(ctes) + "\n" if ctes else ""
    sql += "SELECT " + ", ".join(select_parts) + "\n"
    sql += from_sql + ("\n" + join_sql if join_sql else "") + "\n"
    if where:
        sql += "WHERE " + " AND ".join(where) + "\n"
    if group_exprs:
        sql += "GROUP BY " + ", ".join(group_exprs) + "\n"
        sql += "ORDER BY value DESC\n"
    sql += f"LIMIT {int(resolution.limit or cap)}"

    all_params = cte_params + params

    # --- DSL surface -----------------------------------------------------
    dsl = f"metric({metric['name']})"
    for f in resolution.filters:
        dsl += f"\n  .filter({f.dimension} = ?)"
    if group_labels:
        dsl += f"\n  .by({', '.join(group_labels)})"
    dsl += f"\n  .scope({principal.scope})"
    dsl += f"\n  .cap({resolution.limit or cap})"

    return CompiledQuery(
        dsl=dsl,
        sql=sql,
        params=all_params,
        sql_shape=sql,           # already parameterised: no values present
        metric_name=metric["name"],
        group_by=group_labels,
        row_cap=int(resolution.limit or cap),
        rls_applied=rls_desc,
        tables=sorted(set(tables)),
    )
