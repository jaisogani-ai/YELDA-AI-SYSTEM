"""Gold set with a frozen holdout.

WHY THIS EXISTS

The previous eval scored 100% across every tier. That number was a liability,
not an achievement: the gold set and the semantic layer were written by the same
author, and three of four fix rounds were edits to `layer.yaml` made *after*
reading the failures. That is teaching to the test, and a reviewer is right to
discount it entirely.

The split below fixes the methodology rather than the number:

    DEV      may be read while editing layer.yaml. Tune against it freely.
    HOLDOUT  must not be consulted while editing layer.yaml. Reported separately.
             The holdout figure is the only one that belongs on a slide.

The partition is deterministic (SHA-256 of item_id) and stratified by tier, so
both halves contain every tier in roughly the original proportion, and the split
is reproducible on any machine without storing a manifest.

Loading the holdout writes a timestamp to `.holdout-accessed`. The pre-commit
hook in `tools/hooks/pre-commit` fails a commit that stages `layer.yaml` when
that marker is newer than HEAD. It is a guard rail, not a cage — it can be
bypassed with `--no-verify`, and doing so honestly is better than a guard that
cannot be bypassed and therefore gets deleted.
"""

from __future__ import annotations

import hashlib

from .items import (  # noqa: F401
    OVER_REFUSAL_CEILING,
    TIER_TARGETS,
    GoldItem,
    build,
)
from .holdout_guard import mark_holdout_access

# Fraction of items assigned to the frozen holdout.
HOLDOUT_FRACTION = 0.35


def _bucket(item_id: str) -> float:
    """Stable 0..1 position for an item, independent of ordering or platform."""
    digest = hashlib.sha256(item_id.encode()).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def split() -> tuple[list[GoldItem], list[GoldItem]]:
    """Deterministic, tier-stratified (dev, holdout) partition."""
    dev: list[GoldItem] = []
    holdout: list[GoldItem] = []
    by_tier: dict[str, list[GoldItem]] = {}
    for item in build():
        by_tier.setdefault(item.tier, []).append(item)

    for tier_items in by_tier.values():
        ranked = sorted(tier_items, key=lambda i: _bucket(i.item_id))
        cut = round(len(ranked) * HOLDOUT_FRACTION)
        holdout.extend(ranked[:cut])
        dev.extend(ranked[cut:])

    dev.sort(key=lambda i: i.item_id)
    holdout.sort(key=lambda i: i.item_id)
    return dev, holdout


def load_dev() -> list[GoldItem]:
    """Tunable set. Safe to read while editing the semantic layer."""
    return split()[0]


def load_holdout() -> list[GoldItem]:
    """Frozen set. Reading this marks the session as holdout-contaminated."""
    mark_holdout_access()
    return split()[1]
