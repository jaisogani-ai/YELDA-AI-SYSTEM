# contrast-report.md

Generated from `web/app/tokens.css` by `tools/contrast_report.py`, so the
numbers cannot drift from the palette they describe. Re-run after any token
change.

WCAG 2.1 AA requires **4.5:1** for normal text and **3.0:1** for large text
(18.66px+ bold, or 24px+). YELDA's body size is 13px and docket treatment is
11px, so **every token below is held to the 4.5:1 normal-text bar** — the
large-text exemption is not claimed anywhere in this product.

## 1 · Contrast ratios

| Token | Hex | vs `--surface-base` | vs `--surface-raised` | vs `--surface-sunk` | Verdict |
|---|---|---:|---:|---:|:---|
| `--text-primary` | `#EDE9E3` | 16.26 | 15.45 | 16.57 | AA |
| `--text-secondary` | `#A39B90` | 7.16 | 6.81 | 7.30 | AA |
| `--text-tertiary` | `#878079` | 5.05 | 4.80 | 5.15 | AA |
| `--accent` | `#C8A250` | 8.18 | 7.78 | 8.34 | AA |
| `--accent-hover` | `#DDB765` | 10.33 | 9.82 | 10.53 | AA |
| `--clock-clear` | `#77857C` | 5.09 | 4.83 | 5.18 | AA |
| `--clock-watch` | `#C98A2E` | 6.70 | 6.37 | 6.83 | AA |
| `--clock-urgent` | `#FF8A6B` | 8.52 | 8.10 | 8.68 | AA |
| `--clock-breached` | `#E29BEF` | 9.52 | 9.05 | 9.70 | AA |
| `--evidence-present` | `#77857C` | 5.09 | 4.83 | 5.18 | AA |
| `--evidence-missing` | `#FF8A6B` | 8.52 | 8.10 | 8.68 | AA |
| `--provenance-verified` | `#5AA9C9` | 7.45 | 7.08 | 7.59 | AA |
| `--geo-change` | `#6C8EF5` | 6.39 | 6.07 | 6.51 | AA |

**Result: all tokens pass AA at 4.5:1.**

### Stage mode

Stage mode (`?stage=1`) lifts surface lightness by roughly 8% for projectors.
Because the surfaces get lighter, contrast falls — so it is checked separately
rather than assumed to inherit.

| Token | Base hex | Stage hex | vs stage base | Verdict |
|---|---|---|---:|:---|
| `--text-primary` *(overridden)* | `#EDE9E3` | `#F6F3EE` | 15.99 | AA |
| `--text-secondary` *(overridden)* | `#A39B90` | `#BCB3A6` | 8.54 | AA |
| `--text-tertiary` *(overridden)* | `#878079` | `#9C9489` | 5.91 | AA |
| `--accent` *(overridden)* | `#C8A250` | `#E0B75F` | 9.36 | AA |
| `--accent-hover` | `#DDB765` | `#DDB765` | 9.30 | AA |
| `--clock-clear` *(overridden)* | `#77857C` | `#909C93` | 6.20 | AA |
| `--clock-watch` *(overridden)* | `#C98A2E` | `#DDA044` | 7.74 | AA |
| `--clock-urgent` *(overridden)* | `#FF8A6B` | `#FF9E80` | 8.81 | AA |
| `--clock-breached` *(overridden)* | `#E29BEF` | `#ECB0F5` | 10.19 | AA |
| `--evidence-present` | `#77857C` | `#77857C` | 4.58 | AA |
| `--evidence-missing` | `#FF8A6B` | `#FF8A6B` | 7.67 | AA |
| `--provenance-verified` | `#5AA9C9` | `#5AA9C9` | 6.70 | AA |
| `--geo-change` | `#6C8EF5` | `#6C8EF5` | 5.75 | AA |

**Result: all stage-mode tokens pass AA.**

## 2 · Greyscale — the monochrome print test

Rec.709 luma. This is what a case file printed on a station's monochrome
printer shows, and what a fully desaturated display shows.

The clock states are ordered so that **luma increases with severity**: safe
recedes, danger advances. That ordering survives the loss of all hue.

| State | Hex | Greyscale | Luma | Δ from previous | Glyph |
|---|---|---|---:|---:|:---:|
| clear | `#77857C` | `#818181` | 129 | — | `○` |
| watch | `#C98A2E` | `#919191` | 145 | +16 | `◐` |
| urgent | `#FF8A6B` | `#A1A1A1` | 161 | +16 | `●` |
| breached | `#E29BEF` | `#B0B0B0` | 176 | +15 | `✕` |

**Monotonic: yes.** Minimum separation between adjacent states: **15 luma steps** out of 255.

A 15-step separation is discernible but not generous. It is not relied on alone: every status in the product carries a glyph and a text label as well as a colour, and the Clock Rail encodes days remaining a fourth time as tick height. Losing any one channel leaves three.

## 3 · Deuteranopia

Brettel/Viénot LMS projection with the deutan axis collapsed — the most
common form of red-green deficiency, affecting roughly 8% of men.

| State | Normal | Deuteranopic | Luma under deuteranopia | Δ |
|---|---|---|---:|---:|
| clear | `#77857C` | `#81817C` | 129 | — |
| watch | `#C98A2E` | `#9C9C2D` | 148 | +19 |
| urgent | `#FF8A6B` | `#ACAC68` | 167 | +19 |
| breached | `#E29BEF` | `#B0B0ED` | 180 | +13 |

Minimum separation under deuteranopia: **13 luma steps**.

### Why this palette avoids the usual failure

A green-safe / red-critical pair is close to the worst possible choice for
red-green deficiency: the two states that matter most collapse toward each
other. This palette therefore never uses green for safe. Safe is a desaturated
**sage** with low salience, and breached is **magenta** — a hue on the opposite
side of the deutan confusion axis from the red-orange used for urgent, so the
two most severe states stay distinguishable precisely where a red/darker-red
pair would not.

## 4 · Non-colour channels

| Channel | Implementation |
|---|---|
| Glyph | `○` clear · `◐` watch · `●` urgent · `✕` breached · `—` not applicable |
| Text label | Rendered inside every endorsement stamp, never colour alone |
| Position | Clock Rail marginalia tick height encodes days remaining |
| Rule treatment | Missing evidence carries a strikethrough rule as well as colour |

## 5 · What is deliberately excluded

- **Computer-vision output has no hue.** Detections are 1px off-white hairlines
  and confidence is expressed as box opacity (0.35 → 1.0). Colour-coding
  confidence would contaminate the status palette, which must mean exactly one
  thing everywhere in the product.
- **Geospatial change uses one hue and two patterns** — solid for material added,
  45° hatch for material removed — rather than spending a second hue on a binary.
- **Agents carry no colour at all.** They are distinguished by mono initials and
  left-rule weight.

## 6 · Known limits

- Screenshot-based verification of greyscale and deuteranopia rendering has not
  been performed against a real display profile. The figures above are computed
  from the token values, which is a stronger check than an eyeballed screenshot
  but does not capture display gamma or the 2.5% grain overlay.
- The grain overlay sits at 2.5% opacity in `overlay` blend mode and will shift
  effective contrast by well under 1%, but this is not modelled here.
- Tritanopia and achromatopsia are covered by the greyscale test above rather
  than simulated separately.
