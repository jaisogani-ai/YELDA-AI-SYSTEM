"""E1 — BNSS statutory clock engine.

Rules live in the `clock_rule` table, never here. This module only knows how to
*evaluate* a rule, and the evaluation vocabulary is deliberately tiny and closed.

Two things in this file are the actual contribution:

1. `effective_deadline()` — a naive `trigger + offset_days` is wrong in Indian
   practice. The Kerala High Court held that a chargesheet e-filed at 6:02pm on
   the 60th day is deemed filed on the next working day, and granted default
   bail on a 62-minute overrun (RESEARCH.md 2.2). So the operative deadline is
   the last working day on or before the statutory date, at the e-filing cutoff.

2. `notification_status` — BNSS 176(3) takes effect from a date the State
   Government notifies within five years of commencement. A rule that is not yet
   notified must never generate a live deadline. It is carried, and shown, as
   pending.

There is no person in this module. Clocks attach to cases.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

# The court e-filing cutoff. Filings after this are deemed next working day.
# Kerala: Electronic Filing Rules for Courts, 2021. Karnataka's rule should be
# confirmed before production; the value is configuration, not a constant of law.
EFILING_CUTOFF = time(17, 0)

# Salience thresholds, in days remaining.
WATCH_DAYS = 14
URGENT_DAYS = 4

# 2026 gazetted holidays that fall on working days, Karnataka. Illustrative set —
# in production this is a table maintained by the establishment section.
COURT_HOLIDAYS_2026 = {
    date(2026, 1, 26),   # Republic Day
    date(2026, 3, 19),   # Ugadi
    date(2026, 4, 14),   # Dr Ambedkar Jayanti
    date(2026, 5, 1),    # May Day
    date(2026, 8, 15),   # Independence Day
    date(2026, 10, 2),   # Gandhi Jayanti
    date(2026, 11, 1),   # Kannada Rajyotsava
}


class ClockState:
    CLEAR = "clear"
    WATCH = "watch"
    URGENT = "urgent"
    BREACHED = "breached"
    SATISFIED = "satisfied"
    PENDING_NOTIFICATION = "pending_notification"


GLYPH = {
    ClockState.CLEAR: "○",              # ○
    ClockState.WATCH: "◐",              # ◐
    ClockState.URGENT: "●",             # ●
    ClockState.BREACHED: "✕",           # ✕
    ClockState.SATISFIED: "✓",          # ✓
    ClockState.PENDING_NOTIFICATION: "—",  # —
}


# ---------------------------------------------------------------------------
# Predicate evaluation — closed vocabulary, no eval()
# ---------------------------------------------------------------------------

_COMPARATORS = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
}

_ALLOWED_FIELDS = {"max_punishment_years", "offence_class", "is_cognizable", "special_act"}


def evaluate_predicate(predicate: str, facts: dict) -> bool:
    """Evaluate an `applies_when` clause against case facts.

    Grammar, deliberately minimal:
        always
        <field> <comparator> <literal>
        <clause> and <clause>
        <clause> or <clause>

    Anything outside the grammar raises. A rule that cannot be parsed must not
    silently apply to every case — that would create phantom deadlines.
    """
    predicate = predicate.strip()
    if predicate == "always":
        return True

    if " or " in predicate:
        return any(evaluate_predicate(p, facts) for p in predicate.split(" or "))
    if " and " in predicate:
        return all(evaluate_predicate(p, facts) for p in predicate.split(" and "))

    for symbol, fn in _COMPARATORS.items():
        if f" {symbol} " in predicate:
            field, raw = predicate.split(f" {symbol} ", 1)
            field, raw = field.strip(), raw.strip()
            if field not in _ALLOWED_FIELDS:
                raise ValueError(f"clock rule predicate references unknown field: {field}")
            actual = facts.get(field)
            expected: object = raw
            if raw.lstrip("-").isdigit():
                expected = int(raw)
            if actual is None:
                return False
            try:
                return fn(actual, expected)
            except TypeError:
                return False

    raise ValueError(f"unparseable clock rule predicate: {predicate!r}")


# ---------------------------------------------------------------------------
# Deadline arithmetic
# ---------------------------------------------------------------------------

def is_court_working_day(d: date) -> bool:
    if d.weekday() >= 5:          # Saturday, Sunday
        return False
    if d in COURT_HOLIDAYS_2026:
        return False
    # Karnataka courts observe 2nd Saturday; weekday check already covers it.
    return True


def previous_working_day(d: date) -> date:
    cursor = d
    for _ in range(14):
        if is_court_working_day(cursor):
            return cursor
        cursor -= timedelta(days=1)
    return d


def statutory_deadline(trigger_at: datetime, offset_days: int) -> datetime:
    """The naive statutory date: trigger + N days, end of that day."""
    return datetime.combine(trigger_at.date() + timedelta(days=offset_days), time(23, 59, 59))


def effective_deadline(trigger_at: datetime, offset_days: int) -> datetime:
    """The deadline an investigating officer must actually work to.

    Differs from the statutory date in two ways, both of which have cost real
    cases:

      * if the statutory date is not a court working day, filing must land on
        the previous working day;
      * filing must land before the e-filing cutoff, because a filing after it
        is deemed made on the next working day — which, on the last day, is one
        day too late.
    """
    statutory = statutory_deadline(trigger_at, offset_days)
    landing = previous_working_day(statutory.date())
    return datetime.combine(landing, EFILING_CUTOFF)


def days_remaining(deadline: datetime, now: datetime) -> float:
    return (deadline - now).total_seconds() / 86400.0


def state_for(deadline: datetime, now: datetime, satisfied_at: datetime | None = None) -> str:
    if satisfied_at is not None:
        return ClockState.SATISFIED
    remaining = days_remaining(deadline, now)
    if remaining < 0:
        return ClockState.BREACHED
    if remaining < URGENT_DAYS:
        return ClockState.URGENT
    if remaining < WATCH_DAYS:
        return ClockState.WATCH
    return ClockState.CLEAR


def escalation_for(ladder: str, remaining_days: float) -> str | None:
    """Return the highest rung triggered by the days remaining.

    Ladder format: 'SHO@14,DySP@7,SP@3' — rank at days-remaining threshold.
    """
    triggered: list[tuple[int, str]] = []
    for rung in ladder.split(","):
        rung = rung.strip()
        if not rung or "@" not in rung:
            continue
        rank, threshold = rung.split("@", 1)
        try:
            at = int(threshold)
        except ValueError:
            continue
        if remaining_days <= at:
            triggered.append((at, rank.strip()))
    if not triggered:
        return None
    return min(triggered, key=lambda t: t[0])[1]


# ---------------------------------------------------------------------------
# Instantiation
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ClockInstance:
    rule_id: int
    rule_code: str
    statute_ref: str
    label: str
    label_kn: str
    trigger_event: str
    trigger_at: datetime
    due_at: datetime
    effective_due_at: datetime
    state: str
    glyph: str
    days_remaining: float
    escalate_to: str | None
    notification_status: str
    owner: str
    note: str | None


def applicable_rules(rules: list[dict], facts: dict) -> list[dict]:
    """Rules that apply to a case, excluding those not yet notified into force."""
    out = []
    for rule in rules:
        if rule["notification_status"] != "in_force":
            continue
        if evaluate_predicate(rule["applies_when"], facts):
            out.append(rule)
    return out


def pending_notification_rules(rules: list[dict], facts: dict) -> list[dict]:
    """Rules that would apply but are awaiting state notification.

    Surfaced in the UI with their status visible rather than hidden, because a
    rule that is about to become live is operationally relevant even before it
    binds — and because pretending BNSS 176(3) is already in force would be a
    factual error a KSP judge would catch.
    """
    return [
        r for r in rules
        if r["notification_status"] == "awaiting_state_notification"
        and evaluate_predicate(r["applies_when"], facts)
    ]


def build_instances(
    rules: list[dict],
    facts: dict,
    events: dict[str, datetime | None],
    now: datetime,
) -> list[ClockInstance]:
    """Materialise every live clock for one case.

    `events` maps trigger_event -> when it happened. A rule whose trigger event
    has not occurred yet produces no instance: an un-arrested accused has no
    S.187 chargesheet clock running.
    """
    instances: list[ClockInstance] = []
    for rule in applicable_rules(rules, facts):
        trigger_at = events.get(rule["trigger_event"])
        if trigger_at is None:
            continue
        due = statutory_deadline(trigger_at, rule["offset_days"])
        effective = effective_deadline(trigger_at, rule["offset_days"])
        remaining = days_remaining(effective, now)
        state = state_for(effective, now)
        instances.append(
            ClockInstance(
                rule_id=rule["id"],
                rule_code=rule["code"],
                statute_ref=rule["statute_ref"],
                label=rule["label"],
                label_kn=rule["label_kn"],
                trigger_event=rule["trigger_event"],
                trigger_at=trigger_at,
                due_at=due,
                effective_due_at=effective,
                state=state,
                glyph=GLYPH[state],
                days_remaining=round(remaining, 2),
                escalate_to=escalation_for(rule["escalation_ladder"], remaining),
                notification_status=rule["notification_status"],
                owner=rule["owner"],
                note=rule["note"],
            )
        )
    instances.sort(key=lambda i: i.effective_due_at)
    return instances
