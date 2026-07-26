"""Holdout contamination marker.

Reading the frozen holdout writes a timestamp to `.holdout-accessed` at the repo
root. The pre-commit hook refuses a commit that stages `semantic/layer.yaml`
while that marker is newer than HEAD — i.e. the layer was edited in a session
that had already seen the holdout answers.

This is deliberately a *marker*, not a lock. It cannot prevent a determined
author from tuning against the holdout; it can only make doing so a visible,
deliberate act rather than an accident. The honest failure mode of research
integrity tooling is that it gets bypassed; the dishonest one is that it gets
deleted because it was too rigid to work with.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
MARKER = REPO_ROOT / ".holdout-accessed"


def mark_holdout_access() -> None:
    """Record that the holdout was read in this session."""
    if os.environ.get("YELDA_SUPPRESS_HOLDOUT_MARKER") == "1":
        return
    try:
        MARKER.write_text(
            f"{datetime.now().isoformat()}\n"
            "The frozen holdout was read at this time. Do not edit "
            "semantic/layer.yaml before committing without stating so.\n"
        )
    except OSError:
        # Never fail an eval run because the marker could not be written.
        pass


def marker_timestamp() -> datetime | None:
    if not MARKER.exists():
        return None
    try:
        return datetime.fromisoformat(MARKER.read_text().splitlines()[0].strip())
    except (OSError, ValueError, IndexError):
        return None


def clear_marker() -> None:
    """Called by the hook after an acknowledged commit."""
    MARKER.unlink(missing_ok=True)
