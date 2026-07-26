"""PS1 §7 — financial link analysis. Structural, case-scoped, explainable.

THE SCOPE GATE IS THE DESIGN

Every function in this module requires a case ID. There is no scan-all-accounts
mode, no standing sweep, and no way to ask "show me suspicious accounts" outside
a case. That is the difference between investigation and surveillance: an
investigator follows money OUT from a case; a surveillance system scores
accounts waiting for a case to happen to them. The API enforces the gate and
`tests/test_financial.py` asserts no financial endpoint is callable without a
case ID.

MOTIFS ARE STRUCTURAL, NOT BEHAVIOURAL

Detection is over the SHAPE of the transaction graph — fan-in, layering chains,
cycles, rapid pass-through — never over a person's profile. Each detection
outputs the motif, the accounts and transactions constituting it, the window,
and the exact threshold that fired. Thresholds live in the motif_threshold
table, editable by an investigator, with a last_reviewed_by field — the same
rules-are-data discipline as the BNSS clock table.

Accounts are pseudonymous handles surfaced BY a case. No holder name, no real
account number, no balance. What matters to a money trail is the topology.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

DEFAULT_THRESHOLDS = [
    ("fan_in", "min_sources", 4,
     "Distinct source accounts crediting one account inside the window — the "
     "classic mule-collection signature.", "Financial Crimes Cell"),
    ("fan_in", "window_hours", 72, "Collection window.", "Financial Crimes Cell"),
    ("layering", "min_hops", 3,
     "Chain length of onward transfers of similar value.", "Financial Crimes Cell"),
    ("layering", "value_tolerance_pct", 15,
     "How much value may shrink per hop and still count as the same trail.",
     "Financial Crimes Cell"),
    ("cycle", "max_length", 5,
     "Longest cycle reported. Money returning to origin has no innocent "
     "topology at short lengths.", "Financial Crimes Cell"),
    ("pass_through", "window_hours", 24,
     "Credit and matching debit inside this window.", "Financial Crimes Cell"),
    ("pass_through", "retention_pct", 10,
     "Account keeps at most this share — a true pass-through keeps nearly "
     "nothing.", "Financial Crimes Cell"),
]


def seed_thresholds(conn) -> None:
    for motif, param, value, note, owner in DEFAULT_THRESHOLDS:
        conn.execute(
            "INSERT OR IGNORE INTO motif_threshold VALUES (?,?,?,?,?)",
            (f"{motif}.{param}", motif, value, note, owner),
        )
    conn.commit()


def _thresholds(conn) -> dict[str, float]:
    return {r["motif"]: r["value"]
            for r in conn.execute("SELECT motif, value FROM motif_threshold")}


def _case_graph(conn, fir_id: int):
    """Accounts surfaced by this case plus one hop outward — never the world."""
    accounts = {r["id"]: dict(r) for r in conn.execute(
        "SELECT * FROM financial_account WHERE fir_id = ?", (fir_id,))}
    if not accounts:
        return {}, []
    ids = list(accounts)
    q = ",".join("?" * len(ids))
    txns = [dict(r) for r in conn.execute(
        f"""SELECT * FROM financial_txn
            WHERE from_account IN ({q}) OR to_account IN ({q})
            ORDER BY occurred_at""", ids + ids)]
    # One hop outward: counterparties appear as handles, flagged external.
    seen = set(ids)
    for t in txns:
        for aid in (t["from_account"], t["to_account"]):
            if aid not in seen:
                row = conn.execute(
                    "SELECT * FROM financial_account WHERE id = ?", (aid,)
                ).fetchone()
                if row:
                    accounts[aid] = {**dict(row), "external_to_case": True}
                seen.add(aid)
    return accounts, txns


def detect_motifs(conn, fir_id: int) -> dict:
    """All structural motifs in this case's transaction neighbourhood."""
    th = _thresholds(conn)
    accounts, txns = _case_graph(conn, fir_id)
    if not txns:
        return {"fir_id": fir_id, "motifs": [], "accounts": 0, "transactions": 0,
                "note": "No financial accounts are linked to this case.",
                "data_source": "synthetic"}

    motifs = []
    motifs += _fan_in(accounts, txns, th)
    motifs += _layering(accounts, txns, th)
    motifs += _cycles(accounts, txns, th)
    motifs += _pass_through(accounts, txns, th)

    return {
        "fir_id": fir_id,
        "accounts": len(accounts),
        "transactions": len(txns),
        "motifs": motifs,
        "thresholds_used": {k: v for k, v in th.items()},
        "scope_note": (
            "Analysis is confined to accounts surfaced by this case plus one "
            "hop outward. There is no scan-all-accounts mode in this system."
        ),
        "caveat": (
            "A motif is a structural pattern in transaction topology, not a "
            "finding of guilt. Each detection lists the exact threshold that "
            "fired; thresholds are investigator-editable data."
        ),
        "data_source": "synthetic",
    }


def _handle(accounts: dict, aid: int) -> str:
    return accounts.get(aid, {}).get("handle", f"ACC-?{aid}")


def _fan_in(accounts, txns, th) -> list[dict]:
    min_sources = int(th.get("fan_in.min_sources", 4))
    window = timedelta(hours=th.get("fan_in.window_hours", 72))
    by_target = defaultdict(list)
    for t in txns:
        by_target[t["to_account"]].append(t)

    out = []
    for target, incoming in by_target.items():
        incoming.sort(key=lambda t: t["occurred_at"])
        for i in range(len(incoming)):
            window_txns, sources = [], set()
            t0 = datetime.fromisoformat(incoming[i]["occurred_at"])
            for t in incoming[i:]:
                if datetime.fromisoformat(t["occurred_at"]) - t0 <= window:
                    window_txns.append(t)
                    sources.add(t["from_account"])
            if len(sources) >= min_sources:
                out.append({
                    "motif": "fan_in",
                    "explanation": (
                        f"{len(sources)} distinct accounts credited "
                        f"{_handle(accounts, target)} within "
                        f"{int(window.total_seconds()//3600)} hours — the "
                        f"mule-collection signature."),
                    "accounts": sorted({_handle(accounts, s) for s in sources}
                                       | {_handle(accounts, target)}),
                    "transaction_ids": [t["id"] for t in window_txns],
                    "window": [window_txns[0]["occurred_at"],
                               window_txns[-1]["occurred_at"]],
                    "threshold_fired": f"fan_in.min_sources = {min_sources}",
                })
                break
    return out


def _layering(accounts, txns, th) -> list[dict]:
    min_hops = int(th.get("layering.min_hops", 3))
    tol = th.get("layering.value_tolerance_pct", 15) / 100.0
    outgoing = defaultdict(list)
    for t in txns:
        outgoing[t["from_account"]].append(t)

    out, reported = [], set()
    for start in list(outgoing):
        for first in outgoing[start]:
            chain = [first]
            while True:
                nxt = None
                last = chain[-1]
                for cand in outgoing.get(last["to_account"], []):
                    if cand["occurred_at"] <= last["occurred_at"]:
                        continue
                    if abs(cand["amount"] - last["amount"]) <= last["amount"] * tol:
                        nxt = cand
                        break
                if nxt is None or len(chain) > 8:
                    break
                chain.append(nxt)
            if len(chain) >= min_hops:
                key = tuple(t["id"] for t in chain)
                if key in reported:
                    continue
                reported.add(key)
                path = [_handle(accounts, chain[0]["from_account"])] + \
                       [_handle(accounts, t["to_account"]) for t in chain]
                out.append({
                    "motif": "layering",
                    "explanation": (
                        f"Value of ~₹{chain[0]['amount']:,.0f} moved through "
                        f"{len(chain)} consecutive hops "
                        f"({' → '.join(path)}), each within {int(tol*100)}% of "
                        f"the previous amount."),
                    "accounts": path,
                    "transaction_ids": [t["id"] for t in chain],
                    "window": [chain[0]["occurred_at"], chain[-1]["occurred_at"]],
                    "threshold_fired": f"layering.min_hops = {min_hops}",
                })
    return out


def _cycles(accounts, txns, th) -> list[dict]:
    max_len = int(th.get("cycle.max_length", 5))
    adj = defaultdict(list)
    for t in txns:
        adj[t["from_account"]].append(t)

    out, reported = [], set()

    def dfs(origin, node, path_txns, visited):
        if len(path_txns) >= max_len:
            return
        for t in adj.get(node, []):
            if path_txns and t["occurred_at"] <= path_txns[-1]["occurred_at"]:
                continue
            if t["to_account"] == origin and len(path_txns) >= 1:
                cycle = path_txns + [t]
                key = frozenset(x["id"] for x in cycle)
                if key not in reported and len(cycle) >= 2:
                    reported.add(key)
                    nodes = [_handle(accounts, origin)] + \
                            [_handle(accounts, x["to_account"]) for x in cycle]
                    out.append({
                        "motif": "cycle",
                        "explanation": (
                            f"Funds returned to origin through "
                            f"{len(cycle)} transfers: {' → '.join(nodes)}. "
                            f"Money returning to its origin has no innocent "
                            f"topology at this length."),
                        "accounts": nodes[:-1],
                        "transaction_ids": [x["id"] for x in cycle],
                        "window": [cycle[0]["occurred_at"], cycle[-1]["occurred_at"]],
                        "threshold_fired": f"cycle.max_length = {max_len}",
                    })
            elif t["to_account"] not in visited:
                dfs(origin, t["to_account"], path_txns + [t],
                    visited | {t["to_account"]})

    for origin in list(adj):
        dfs(origin, origin, [], {origin})
    return out


def _pass_through(accounts, txns, th) -> list[dict]:
    window = timedelta(hours=th.get("pass_through.window_hours", 24))
    retention = th.get("pass_through.retention_pct", 10) / 100.0
    credits = defaultdict(list)
    debits = defaultdict(list)
    for t in txns:
        credits[t["to_account"]].append(t)
        debits[t["from_account"]].append(t)

    out = []
    for acct in set(credits) & set(debits):
        for c in credits[acct]:
            ct = datetime.fromisoformat(c["occurred_at"])
            matched = [
                d for d in debits[acct]
                if 0 <= (datetime.fromisoformat(d["occurred_at"]) - ct).total_seconds()
                <= window.total_seconds()
            ]
            moved = sum(d["amount"] for d in matched)
            if matched and moved >= c["amount"] * (1 - retention):
                out.append({
                    "motif": "pass_through",
                    "explanation": (
                        f"{_handle(accounts, acct)} received "
                        f"₹{c['amount']:,.0f} and moved "
                        f"₹{moved:,.0f} onward within "
                        f"{int(window.total_seconds()//3600)} hours, retaining "
                        f"under {int(retention*100)}%."),
                    "accounts": [_handle(accounts, acct)],
                    "transaction_ids": [c["id"]] + [d["id"] for d in matched],
                    "window": [c["occurred_at"],
                               matched[-1]["occurred_at"]],
                    "threshold_fired":
                        f"pass_through.retention_pct = {int(retention*100)}",
                })
                break
    return out
