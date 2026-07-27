"""Static Generative UI — the agent's vocabulary is a fixed registry.

The claim these tests defend: the agent cannot emit prose containing a number.
A sentence saying "there were 47 dacoity cases" cannot be checked, cited,
sorted, exported or challenged. A component carrying 47 plus its unit,
denominator, interval, compiled query and FIR ids can be.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

# The Next.js client lives at the repository root (its package.json has to be
# there for a git-based deploy to find it), so its source is app/, components/
# and lib/ rather than a single web/ tree.
WEB = Path(__file__).resolve().parents[2]
ANSWERS = WEB / "components" / "answers"


def _answer_files() -> list[Path]:
    if not ANSWERS.exists():
        return []
    return list(ANSWERS.rglob("*.tsx"))


def test_the_registry_exists_and_is_closed():
    """The agent may select only from a declared set."""
    reg = (WEB / "lib" / "registry.ts").read_text()
    assert "RegistryKey" in reg
    assert "Unrenderable" in reg, (
        "the registry must have a terminal state for answer shapes it cannot "
        "render; without one the fallback is improvisation"
    )


def test_select_is_total_over_response_types():
    reg = (WEB / "lib" / "registry.ts").read_text()
    for branch in ("REFUSAL", "CLARIFICATION", "scalar", "table"):
        assert branch in reg, f"registry does not handle {branch}"


DIGIT_IN_PROSE = re.compile(
    r'[`"\']([^`"\'{}\n]*\b\d[\d,.]*\b[^`"\'{}\n]*)[`"\']'
)

# Strings that legitimately carry digits and are not answer prose.
ALLOWED = re.compile(
    r"(px|ms|rem|%\)|var\(|--|rgba?\(|0\.\d|translateY|scale|rotate|"
    r"grid|column|row|width|height|inset|top|left|right|bottom|flex|"
    r"cubic-bezier|100vh|95% interval|1,000|sha256|utf|xmlns|http|"
    r"maximumFractionDigits|en-IN|toLocaleString)",
    re.IGNORECASE,
)


@pytest.mark.parametrize("path", _answer_files(), ids=lambda p: p.name)
def test_no_number_baked_into_answer_prose(path):
    """A digit-bearing literal in an answer component is a build failure.

    Numbers reach the screen as typed data bound to a component, never as text
    the agent composed. This lint is the enforcement.
    """
    text = path.read_text()
    offenders = []
    for m in DIGIT_IN_PROSE.finditer(text):
        s = m.group(1)
        line_no = text[: m.start()].count("\n") + 1
        line = text.splitlines()[line_no - 1]
        if ALLOWED.search(s) or ALLOWED.search(line):
            continue
        if line.strip().startswith(("*", "//", "/*")):
            continue          # comments may cite figures
        offenders.append(f"line {line_no}: {s.strip()[:70]}")
    assert not offenders, (
        f"{path.name} bakes a number into a string:\n  " + "\n  ".join(offenders)
    )


def test_scalar_answer_does_not_animate_the_number():
    """Counting animations make a police figure read like a game score."""
    src = (ANSWERS / "ScalarAnswer.tsx").read_text()
    # Word-boundary matched: "tween" as a bare identifier is an animation
    # helper, but it is also a substring of "space-between". Substring matching
    # here produced a false positive on the first run.
    banned = re.compile(
        r"\b(countUp|CountUp|useSpring|animateValue|tween|useCountUp|"
        r"rollingNumber|odometer)\b")
    hit = banned.search(src)
    assert hit is None, f"ScalarAnswer animates its value ({hit.group(0) if hit else ''})"


def test_scalar_answer_renders_the_mandatory_five():
    src = (ANSWERS / "ScalarAnswer.tsx").read_text()
    assert "var(--text-40)" in src, "the number must be the largest type"
    assert "tabular" in src or "mono" in src, "figures must be tabular"
    assert "Provenance" in src, "one brass affordance opening provenance"
    assert "caveat" in src, "every answer carries its caveat"
    assert "Interval" in src, "quantified uncertainty must render"


def test_banned_chat_affordances_are_absent():
    """No bubbles, no avatars, no typewriter, no thinking copy."""
    banned = re.compile(
        r"(typewriter|streamText|blinkingCursor|ChatBubble|MessageBubble|"
        r"avatar|thinking\.\.\.|thinking…|animated-dots)", re.IGNORECASE)
    for path in _answer_files() + [WEB / "components" / "AskSurface.tsx"]:
        if not path.exists():
            continue
        hit = banned.search(path.read_text())
        assert hit is None, f"{path.name} uses a banned chat affordance: {hit.group(0)}"


def test_shimmer_is_reserved_for_ai_computation():
    """A reader must be able to tell a working model from a query in flight."""
    css = (WEB / "app" / "tokens.css").read_text()
    assert ".shimmer" in css and ".skeleton" in css, (
        "both treatments must exist so they can differ"
    )
    assert "RESERVED for AI computation" in css
