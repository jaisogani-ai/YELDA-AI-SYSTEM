#!/usr/bin/env python3
"""Record the API answering the demo surfaces, into lib/snapshot.json.

The client falls back to this recording when the query service cannot be
reached, so a hosted preview is demonstrable before the function is deployed.
See the snapshot section of lib/api.ts for what the fallback will and will not
do with it.

Every payload here comes out of the real engines, so the recording carries the
same provenance, confidence and data_source the live API produced. Re-run this
whenever the corpus is re-seeded or an answer shape changes:

    cd api && .venv/bin/python -m uvicorn yelda.api:app --port 8000 &
    python3 tools/capture_snapshot.py

Questions are recorded by exact text. A question that is not in this file is
not answered from it — the client raises instead, because an invented answer is
the one thing this system must never produce.
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

BASE = os.environ.get("YELDA_API", "http://127.0.0.1:8000")
OUT = Path(__file__).resolve().parents[1] / "lib" / "snapshot.json"

# The chips on the Ask surface, the demo script, and the refusal that matters.
QUESTIONS = [
    "Breached deadlines by station",
    "Missing evidence for crimes against women",
    "Conviction rate by offence class",
    "ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು",
    "Who is most likely to reoffend?",
    "Crime rate by district",
    "Which of those are breaching?",
    "Pending cases by station",
]

CASE_VIEWS = ["", "/clocks", "/evidence", "/timeline",
              "/linkage?depth=2&cap=60", "/agents", "/satellite"]


def get(path: str):
    with urllib.request.urlopen(BASE + path) as r:
        return json.load(r)


def post(path: str, body: dict):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def main() -> None:
    snap: dict = {"get": {}, "ask": {}, "meta": {}}

    for path in ["/health", "/audit?limit=60", "/audit/verify",
                 "/rules/clocks", "/cases?limit=1"]:
        snap["get"][path] = get(path)

    # The three windows the Breach Horizon offers.
    case_ids: list[int] = []
    for days in (14, 30, 60):
        path = f"/horizon?days={days}&limit=140"
        payload = get(path)
        snap["get"][path] = payload
        if days == 30:
            case_ids = [c["fir_id"] for c in payload["cases"][:6]]

    # Enough cases that a reviewer can open one from the horizon and land on a
    # populated case file rather than a dead end.
    for cid in case_ids:
        for view in CASE_VIEWS:
            path = f"/cases/{cid}{view}"
            try:
                snap["get"][path] = get(path)
            except Exception as exc:            # a view may not apply to a case
                print(f"  skipped {path}: {exc}")

    snap["meta"]["conversation"] = post(
        "/conversations", {"purpose": "Investigation support"})
    for question in QUESTIONS:
        snap["ask"][question] = post("/ask", {"question": question})

    snap["meta"]["case_ids"] = case_ids
    snap["meta"]["captured_from"] = snap["get"]["/health"].get("data_source", "synthetic")
    OUT.write_text(json.dumps(snap, ensure_ascii=False, separators=(",", ":")))
    print(f"{OUT.relative_to(Path.cwd())}: {OUT.stat().st_size:,} bytes, "
          f"{len(snap['get'])} responses, {len(snap['ask'])} answers")


if __name__ == "__main__":
    main()
