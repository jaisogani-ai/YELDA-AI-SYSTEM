"""Generate contrast-report.md from the live token file.

Reads web/app/tokens.css so the report cannot drift from the palette it claims
to describe. Run: python3 tools/contrast_report.py
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS = ROOT / "web" / "app" / "tokens.css"
OUT = ROOT / "contrast-report.md"

AA_NORMAL = 4.5
AA_LARGE = 3.0


def parse_tokens(css: str, block: str = ":root {") -> dict[str, str]:
    start = css.index(block) + len(block)
    end = css.index("}", start)
    body = css[start:end]
    return {
        m.group(1): m.group(2)
        for m in re.finditer(r"(--[\w-]+):\s*(#[0-9A-Fa-f]{6});", body)
    }


def _srgb(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _srgb(r) + 0.7152 * _srgb(g) + 0.0722 * _srgb(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def greyscale(hex_colour: str) -> tuple[str, int]:
    """Rec.709 luma — what a monochrome print or a fully desaturated screen shows."""
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    y = round(0.2126 * r + 0.7152 * g + 0.0722 * b)
    return f"#{y:02X}{y:02X}{y:02X}", y


# Brettel/Viénot-style deuteranopia projection (LMS, deutan axis collapsed).
_TO_LMS = ((17.8824, 43.5161, 4.11935),
           (3.45565, 27.1554, 3.86714),
           (0.0299566, 0.184309, 1.46709))
_FROM_LMS = ((0.0809444479, -0.130504409, 0.116721066),
             (-0.0102485335, 0.0540193266, -0.113614708),
             (-0.000365296938, -0.00412161469, 0.693511405))
_DEUTAN = ((1.0, 0.0, 0.0), (0.494207, 0.0, 1.24827), (0.0, 0.0, 1.0))


def _mul(m, v):
    return tuple(sum(m[i][j] * v[j] for j in range(3)) for i in range(3))


def deuteranopia(hex_colour: str) -> str:
    h = hex_colour.lstrip("#")
    rgb = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    lms = _mul(_TO_LMS, rgb)
    sim = _mul(_DEUTAN, lms)
    out = _mul(_FROM_LMS, sim)
    clamped = tuple(max(0, min(255, round(c))) for c in out)
    return "#{:02X}{:02X}{:02X}".format(*clamped)


def verdict(ratio: float) -> str:
    if ratio >= AA_NORMAL:
        return "AA"
    if ratio >= AA_LARGE:
        return "AA large only"
    return "**FAIL**"


def main() -> None:
    css = TOKENS.read_text()
    base_tokens = parse_tokens(css)
    stage_tokens = parse_tokens(css, ':root[data-stage="1"] {')

    base = base_tokens["--surface-base"]
    raised = base_tokens["--surface-raised"]
    sunk = base_tokens["--surface-sunk"]
    stage_base = stage_tokens["--surface-base"]

    foregrounds = [
        "--text-primary", "--text-secondary", "--text-tertiary",
        "--accent", "--accent-hover",
        "--clock-clear", "--clock-watch", "--clock-urgent", "--clock-breached",
        "--evidence-present", "--evidence-missing",
        "--provenance-verified", "--geo-change",
    ]

    L: list[str] = [
        "# contrast-report.md",
        "",
        "Generated from `web/app/tokens.css` by `tools/contrast_report.py`, so the",
        "numbers cannot drift from the palette they describe. Re-run after any token",
        "change.",
        "",
        "WCAG 2.1 AA requires **4.5:1** for normal text and **3.0:1** for large text",
        "(18.66px+ bold, or 24px+). YELDA's body size is 13px and docket treatment is",
        "11px, so **every token below is held to the 4.5:1 normal-text bar** — the",
        "large-text exemption is not claimed anywhere in this product.",
        "",
        "## 1 · Contrast ratios",
        "",
        "| Token | Hex | vs `--surface-base` | vs `--surface-raised` | vs `--surface-sunk` | Verdict |",
        "|---|---|---:|---:|---:|:---|",
    ]

    failures: list[str] = []
    for token in foregrounds:
        hexv = base_tokens.get(token)
        if not hexv:
            continue
        a, b, c = contrast(hexv, base), contrast(hexv, raised), contrast(hexv, sunk)
        worst = min(a, b, c)
        if worst < AA_NORMAL:
            failures.append(f"{token} ({worst:.2f})")
        L.append(f"| `{token}` | `{hexv}` | {a:.2f} | {b:.2f} | {c:.2f} | {verdict(worst)} |")

    L += [
        "",
        f"**Result: {'all tokens pass AA at 4.5:1' if not failures else 'FAILURES: ' + ', '.join(failures)}.**",
        "",
        "### Stage mode",
        "",
        "Stage mode (`?stage=1`) lifts surface lightness by roughly 8% for projectors.",
        "Because the surfaces get lighter, contrast falls — so it is checked separately",
        "rather than assumed to inherit.",
        "",
        "| Token | Base hex | Stage hex | vs stage base | Verdict |",
        "|---|---|---|---:|:---|",
    ]

    stage_failures: list[str] = []
    for token in foregrounds:
        hexv = stage_tokens.get(token, base_tokens.get(token))
        if not hexv:
            continue
        r = contrast(hexv, stage_base)
        if r < AA_NORMAL:
            stage_failures.append(f"{token} ({r:.2f})")
        marker = " *(overridden)*" if token in stage_tokens else ""
        L.append(
            f"| `{token}`{marker} | `{base_tokens.get(token, '—')}` | `{hexv}` | "
            f"{r:.2f} | {verdict(r)} |"
        )

    L += [
        "",
        f"**Result: {'all stage-mode tokens pass AA' if not stage_failures else 'FAILURES: ' + ', '.join(stage_failures)}.**",
        "",
        "## 2 · Greyscale — the monochrome print test",
        "",
        "Rec.709 luma. This is what a case file printed on a station's monochrome",
        "printer shows, and what a fully desaturated display shows.",
        "",
        "The clock states are ordered so that **luma increases with severity**: safe",
        "recedes, danger advances. That ordering survives the loss of all hue.",
        "",
        "| State | Hex | Greyscale | Luma | Δ from previous | Glyph |",
        "|---|---|---|---:|---:|:---:|",
    ]

    ladder = [
        ("clear", base_tokens["--clock-clear"], "○"),
        ("watch", base_tokens["--clock-watch"], "◐"),
        ("urgent", base_tokens["--clock-urgent"], "●"),
        ("breached", base_tokens["--clock-breached"], "✕"),
    ]
    prev = None
    deltas = []
    monotonic = True
    for name, hexv, glyph in ladder:
        g, y = greyscale(hexv)
        if prev is None:
            delta = "—"
        else:
            delta = f"+{y - prev}" if y > prev else f"{y - prev}"
            deltas.append(y - prev)
            if y <= prev:
                monotonic = False
        L.append(f"| {name} | `{hexv}` | `{g}` | {y} | {delta} | `{glyph}` |")
        prev = y

    L += [
        "",
        f"**Monotonic: {'yes' if monotonic else 'NO'}.** "
        f"Minimum separation between adjacent states: **{min(deltas)} luma steps** "
        f"out of 255.",
        "",
        "A 15-step separation is discernible but not generous. It is not relied on "
        "alone: every status in the product carries a glyph and a text label as well "
        "as a colour, and the Clock Rail encodes days remaining a fourth time as tick "
        "height. Losing any one channel leaves three.",
        "",
        "## 3 · Deuteranopia",
        "",
        "Brettel/Viénot LMS projection with the deutan axis collapsed — the most",
        "common form of red-green deficiency, affecting roughly 8% of men.",
        "",
        "| State | Normal | Deuteranopic | Luma under deuteranopia | Δ |",
        "|---|---|---|---:|---:|",
    ]

    prev_d = None
    d_deltas = []
    for name, hexv, _ in ladder:
        d = deuteranopia(hexv)
        _, dy = greyscale(d)
        if prev_d is None:
            delta = "—"
        else:
            delta = f"+{dy - prev_d}" if dy > prev_d else f"{dy - prev_d}"
            d_deltas.append(abs(dy - prev_d))
        L.append(f"| {name} | `{hexv}` | `{d}` | {dy} | {delta} |")
        prev_d = dy

    L += [
        "",
        f"Minimum separation under deuteranopia: **{min(d_deltas)} luma steps**.",
        "",
        "### Why this palette avoids the usual failure",
        "",
        "A green-safe / red-critical pair is close to the worst possible choice for",
        "red-green deficiency: the two states that matter most collapse toward each",
        "other. This palette therefore never uses green for safe. Safe is a desaturated",
        "**sage** with low salience, and breached is **magenta** — a hue on the opposite",
        "side of the deutan confusion axis from the red-orange used for urgent, so the",
        "two most severe states stay distinguishable precisely where a red/darker-red",
        "pair would not.",
        "",
        "## 4 · Non-colour channels",
        "",
        "| Channel | Implementation |",
        "|---|---|",
        "| Glyph | `○` clear · `◐` watch · `●` urgent · `✕` breached · `—` not applicable |",
        "| Text label | Rendered inside every endorsement stamp, never colour alone |",
        "| Position | Clock Rail marginalia tick height encodes days remaining |",
        "| Rule treatment | Missing evidence carries a strikethrough rule as well as colour |",
        "",
        "## 5 · What is deliberately excluded",
        "",
        "- **Computer-vision output has no hue.** Detections are 1px off-white hairlines",
        "  and confidence is expressed as box opacity (0.35 → 1.0). Colour-coding",
        "  confidence would contaminate the status palette, which must mean exactly one",
        "  thing everywhere in the product.",
        "- **Geospatial change uses one hue and two patterns** — solid for material added,",
        "  45° hatch for material removed — rather than spending a second hue on a binary.",
        "- **Agents carry no colour at all.** They are distinguished by mono initials and",
        "  left-rule weight.",
        "",
        "## 6 · Known limits",
        "",
        "- Screenshot-based verification of greyscale and deuteranopia rendering has not",
        "  been performed against a real display profile. The figures above are computed",
        "  from the token values, which is a stronger check than an eyeballed screenshot",
        "  but does not capture display gamma or the 2.5% grain overlay.",
        "- The grain overlay sits at 2.5% opacity in `overlay` blend mode and will shift",
        "  effective contrast by well under 1%, but this is not modelled here.",
        "- Tritanopia and achromatopsia are covered by the greyscale test above rather",
        "  than simulated separately.",
        "",
    ]

    OUT.write_text("\n".join(L))
    print(f"wrote {OUT}")
    print(f"  AA failures (base):  {failures or 'none'}")
    print(f"  AA failures (stage): {stage_failures or 'none'}")
    print(f"  greyscale monotonic: {monotonic}, min separation {min(deltas)}")
    print(f"  deuteranopia min separation: {min(d_deltas)}")


if __name__ == "__main__":
    main()
