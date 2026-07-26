# YELDA — Design System

Karnataka State Police · Investigation Intelligence OS
Two passes: token plan, then self-critique against known machine-made defaults, then code.

---

## PASS 1 — THE SELF-CRITIQUE

The brief demands I write down where my first instinct was a generic default. Here it is, honestly, before the token table.

### 1. My first instinct was a blue-accent dark dashboard. I killed it.

Left to my own devices on "dark, dense, police software," I produce `#0A0A0B` background, `#3B82F6` accent, `rgba(255,255,255,0.08)` borders, `rounded-lg` cards, a sidebar with lucide icons, and status chips in emerald/amber/red. That is the single most reproduced interface silhouette of the last four years. It is what every AI-generated dashboard looks like because it is what every dashboard in the training distribution looks like.

**Changed to:** warm near-black derived from paper in bad light (`#0C0B0A`, a hair of red and yellow in it) and **brass** (`#C8A250`) as the only interactive accent. Brass because it is the subject's own metal — insignia, seal housings, stamp rims, the fittings on a station's furniture. It is also, usefully, *not* the acid green, vermilion, or terracotta that currently read as "designer trying not to use blue," which is its own recognisable tell.

### 2. My second instinct was to give the AI its own chrome. I killed that too.

Default move: agents get avatars, a gradient border, a shimmer while thinking, streaming text. Every one of those says "look, AI!" to a judge who has seen forty of them that morning.

**Changed to:** agents are diary entrants. Mono initials, a ruled row, what they read, what they concluded, a citation, elapsed ms. Differentiated by **left-rule weight and initials only**. The machine writes in the same diary as the officer, in the same hand, and signs it. This is the whole design position and everything else follows from it.

### 3. I was going to colour-code the computer vision output. That was wrong twice.

First instinct: green boxes for high confidence, amber for medium. This contaminates a status palette that has to mean something specific, and it is also what every CV demo looks like.

**Changed to:** detections get **no hue at all** — 1px off-white hairlines, and **confidence is box opacity**. This keeps `--clock-urgent` meaning exactly one thing everywhere in the product, and it reads as instrument output rather than as a demo.

### 4. I was going to make "safe" green. That is a defect, not a style choice.

Green-safe/red-critical fails for roughly 8% of men. In a product used by a police force, that is not an edge case.

**Changed to:** safe is desaturated **sage** (`#77857C`), deliberately low-salience because *safe should recede*; breached is **magenta** (`#E29BEF`), a different hue rather than "more red," so it survives both greyscale and deuteranopia. Every status carries colour **and** glyph **and** text label, with marginalia tick height as a fourth channel. See `contrast-report.md`.

### 5. I was going to blur redactions. That is a security failure.

Blur and pixelation are computationally reversible. Shipping either in a police export is not a taste question.

**Changed to:** opaque `#4A443C` fill, applied server-side before the asset is ever serialised.

### 6. I was going to build a chart library. The brief says no chart board, and the brief is right.

Instinct on "crime analytics" is a grid of donut charts and a rainbow choropleth. That is a dashboard, and a dashboard is what every other team is building.

**Changed to:** the only dense visual is the **Breach Horizon**, which is not a chart — it is a ledger with time on the x-axis. No pie charts, no donuts, no rainbow scales. Where a ramp is genuinely needed it is single-hue brass, five steps, spaced in OKLCH.

### 7. What I kept, because it was right the first time

The **case diary spine** — rows on hairline rules, deadlines as marginalia ticks in the left date column, state as an endorsement stamp rotated 1.5°. This came from the subject's own artefacts rather than from software convention, and everything downstream got better once it was fixed.

---

## PASS 2 — THE TOKENS

Semantic names only. **A raw hex inside a component is a bug** and there is a lint rule for it.

### Surfaces — warm near-black, paper-derived

| Token | Value | Why |
|---|---|---|
| `--surface-sunk` | `#080807` | Wells, inputs, code, video letterbox. Recedes below the page. |
| `--surface-base` | `#0C0B0A` | App background. Warm — measurable red/yellow bias, not neutral grey. Pure neutral reads as machine-default. |
| `--surface-raised` | `#141210` | Panels. |
| `--surface-overlay` | `#1C1917` | Modals, drawers, popovers. |
| `--surface-hover` | `rgba(255,252,245,0.035)` | Warm white overlay, not grey — keeps the paper cast at every elevation. |
| `--surface-active` | `rgba(255,252,245,0.06)` | |
| `--surface-selected` | `rgba(200,162,80,0.10)` | Brass wash. Selection is an interactive state, so it earns the accent. |

### Rules — the ledger vernacular

The case diary is a ruled book. Rules are the primary structural device; borders on boxes are secondary.

| Token | Value | Why |
|---|---|---|
| `--rule-hairline` | `#1A1816` | The ruled line. Default row separator. Must land on the 4px baseline. |
| `--rule-subtle` | `#24211E` | Docket underline, secondary division. |
| `--rule-strong` | `#34302B` | Section breaks, scrollbar thumb, map roads. |
| `--rule-margin` | `#2A2621` | The vertical marginalia divider — the left date column's right edge. |

### Text

| Token | Value | Why |
|---|---|---|
| `--text-primary` | `#EDE9E3` | Warm off-white. **Never `#FFF`** — pure white on near-black causes halation and reads as unconsidered. |
| `--text-secondary` | `#A39B90` | |
| `--text-tertiary` | `#878079` | Docket treatment, axis labels, metadata. |
| `--text-inverse` | `#0C0B0A` | On brass and on the printed PDF. |

### Accent — brass, interactive only

| Token | Value |
|---|---|
| `--accent` | `#C8A250` |
| `--accent-hover` | `#DDB765` |
| `--accent-press` | `#A8863C` |
| `--accent-wash` | `rgba(200,162,80,0.12)` |

Brass appears **only** on things you can act on, plus the "today" rule on the Breach Horizon and the statutory-deadline rules in the timeline. It never decorates.

### Status — semantic only

| Token | Value | Glyph | Meaning |
|---|---|---|---|
| `--clock-clear` | `#77857C` | `○` | >14 days. Sage, low salience — **safe must recede.** |
| `--clock-watch` | `#C98A2E` | `◐` | 4–14 days. |
| `--clock-urgent` | `#FF8A6B` | `●` | <4 days. |
| `--clock-breached` | `#E29BEF` | `✕` | Breached. **Different hue, not "more red"** — survives greyscale and deuteranopia. |
| `--evidence-present` | `#77857C` | `○` | |
| `--evidence-missing` | `#FF8A6B` | `✕` | Plus strikethrough ledger rule. |
| `--evidence-na` | `--text-tertiary` | `—` | Not applicable to this offence class. |
| `--provenance-verified` | `#5AA9C9` | | Cool teal, deliberately distinct from brass so provenance never reads as interactive. |

Four channels on every status: **colour + glyph + text label + position** (marginalia tick height).

### Machine annotation — deliberately colourless

| Token | Value |
|---|---|
| `--instrument-line` | `rgba(237,233,227,0.62)` |
| `--instrument-fill` | `rgba(237,233,227,0.06)` |

Confidence is opacity `0.35 → 1.0`. No hue, ever.

### Geospatial change — one reserved hue, two patterns

| Token | Value |
|---|---|
| `--geo-change` | `#6C8EF5` |

Solid fill = material **added** (construction, dumping). 45° diagonal hatch = material **removed** (excavation, clearing). One hue, direction by pattern — so the palette does not spend a second colour on a binary.

### Redaction

| Token | Value |
|---|---|
| `--redact` | `#4A443C` — **opaque.** Never blur, never pixelate. Applied server-side. |

### The hard rule

If a colour is not conveying **clock state, evidence state, provenance, geospatial change, or interactivity** — it does not appear. No brand gradients, no decorative tints, no chart rainbows, no agent colour-coding.

---

## DEPTH, TEXTURE, GEOMETRY

**Elevation from light, not shadow.** Drop shadows are invisible on near-black and read as cheap.
- Raised: `1px solid var(--rule-subtle)` + `inset 0 1px 0 rgba(255,252,245,0.04)`
- Sunk: `inset 0 1px 2px rgba(0,0,0,0.5)`, no highlight

**Grain.** Tiled SVG noise, **2.5% opacity**, `mix-blend-mode: overlay`, viewport-fixed, `pointer-events: none`. This kills banding across large dark fields and is the actual difference between "dark theme" and "premium dark." Behind `[data-grain="off"]` for perf.

**Radius: 2 / 4 / 6 only.** Chips 2, buttons 4, panels 6. Ledger geometry is near-square. Nothing rounder.

**Spacing.** 8pt scale (4·8·12·16·24·32·48·64) on a **4px baseline grid**. Every ledger hairline lands on a baseline — misaligned rules are the fastest tell of amateur work.

---

## TYPOGRAPHY

- **UI/body:** Inter Variable. `-0.011em` at 20px+, `0` at body. `font-optical-sizing: auto`.
- **Data:** JetBrains Mono for every FIR number, section code, timestamp, hash, count, duration, coordinate, plate, confidence. Always `font-variant-numeric: tabular-nums; font-feature-settings: 'zero' 1;` — numbers must never shift width between renders.
- **Docket treatment** — the FIR-form voice and the system's real identity mark: mono · 11px · uppercase · `0.08em` tracking · `--text-tertiary` · 1px `--rule-subtle` underline. Used for FIR numbers, section citations, officer IDs, agent signatures, sensor IDs, hashes. **This does more identity work than a logo would.**
- **Scale:** 11 / 12 / 13 / 14 / 16 / 20 / 28 / 40. **Body 13px** — console, not page.
- **Kannada:** Noto Sans Kannada at ~+6% optical size against Inter. Never clip mid-cluster — word boundaries only.
- **Line-height:** 1.45 body · 1.2 display · **1.0 ledger rows**.

---

## MOTION

- 120ms micro · 200ms panel · 320ms route. Nothing slower.
- `cubic-bezier(0.2, 0, 0, 1)` entrance/exit; `linear` for progress.
- **Direct manipulation is never eased.** Satellite swipe, map pan, video scrub, graph drag: 1:1 with pointer, zero transition.
- **One orchestrated moment in the entire product:** Breach Horizon marks stagger left-to-right, 18ms per column, 320ms total. That is the complete motion budget.
- Agent Ledger rows append with 200ms height+opacity. **No text streaming.**
- No parallax, no gradient drift, no particles, no ambient pulse, no hover lift, no glow. If a motion does not tell the officer something changed, it is deleted.
- `prefers-reduced-motion: reduce` → all transitions 0ms, opacity swaps only.

---

## THE CHANEL PASS

Applied to every screen: remove one thing.

| Screen | Removed |
|---|---|
| Breach Horizon | The y-axis label column header. Rows are FIR numbers in docket treatment; a header saying "FIR" is redundant. |
| Clock Rail | The legend. Glyphs plus hover disclosure carry it; a persistent legend is training wheels. |
| Evidence Ledger | The card wrapper. It is a ruled list; a panel around it added a border that competed with the rules. |
| Agent Ledger | The elapsed-time column header. The `ms` suffix on each value says it. |
| Provenance Drawer | The close button. Escape and click-outside are enough, and the drawer is the argument — it should not invite dismissal. |
| Case Detail | The breadcrumb. The FIR number flies in from the list as the shared element; it *is* the breadcrumb. |

---

## WHAT THIS IS NOT

Banned, automatic rejection. Safety-critical: face or person bounding boxes · identity labels on video · blur/pixelation as redaction · individual crowd tracking · any person-level score anywhere. Aesthetic: glassmorphism over data · drop shadows on dark surfaces · gradient text · sparkle iconography · agent avatars or emoji · typewriter streaming · pulsing dots · `rounded-2xl` · hover lift · rainbow palettes · pure `#000`/`#FFF` · spinners · toast stacks · decorative hero imagery · lorem ipsum.

---

# THE CONVERSATIONAL SURFACE — Static Generative UI

## PASS 1 — THE SELF-CRITIQUE

### My first instinct was a chat column. It is a category error in policing.

Left to default, I build: user bubble right, assistant bubble left, text
streaming in with a blinking cursor, a "thinking…" state, and a scroll of
history. That is what every competing team will build, because it is what every
LLM product in the training distribution looks like.

**It is wrong here for a reason that has nothing to do with taste.** Prose about
data is unauditable. A sentence saying "there were 47 dacoity cases in Hubballi
this quarter" cannot be checked, cited, sorted, exported, or challenged. It
cannot be put in a chargesheet. An officer cannot click it to see which 47.

**Changed to: Static Generative UI.** The frontend owns every pixel. The agent's
only power is to *select a governed component from a fixed registry and fill it
with typed data*. It cannot emit HTML, cannot emit a markdown table, cannot emit
free prose containing a number. If no component fits the answer shape, the
correct behaviour is refusal — `Unrenderable` — not improvisation.

`api/tests/test_answer_components.py` enforces this: a digit-bearing string
literal in an answer component fails the build.

### Second instinct: stream the text. Deleted.

Streaming is the single most recognisable "this is an LLM" tell of the era, and
it is worse than decorative here — it implies the system is *composing* an
answer, when what it is actually doing is resolving a governed metric and
executing a parameterised query. The animation would misrepresent the
architecture.

**Changed to:** the component mounts once, on a 220ms rise. **Numbers do not
count up.** A counting animation makes a police figure read like a game score.

### Third instinct: a progress bar. Deleted, and replaced with something better.

A progress bar during agent work would need an invented percentage, and an
invented percentage is a small lie repeated every query.

**Changed to the resolution strip** — a single line showing *what the system
understood*: `metric · jurisdiction · window · language`, tokens appearing 80ms
apart. This is not a loading state. It is the parse, shown before the query
runs, so an officer can hit Escape on a misread. It converts dead time into the
most useful two seconds in the interaction.

It is also the only place `--accent` appears as text, so brass reads as the
system's own voice and nothing competes with it.

### What I kept

The ruled-row vernacular. The thread rail is a **case-diary turn ledger**, the
same primitive as the Breach Horizon and the Evidence Ledger. There is one
design system in this product, and the conversation reads as diary entries
rather than messages.

## PASS 2 — THE ARCHITECTURE, AND WHY IT IS THE ARGUMENT

**Three zones, fixed.** Thread rail 280px · answer stage · provenance rail 340px.
One answer visible at full fidelity with its evidence beside it.

An investigator does not want a transcript. They want the current answer and
what backs it. A scroll of bubbles buries the answer under the conversation
*about* the answer.

**The registry is the accountability layer**, not decoration on a working model:

| Component | Selected when |
|---|---|
| `ScalarAnswer` | one number + unit + denominator + interval |
| `LedgerTable` | rows of cases; ruled, mono, sortable |
| `Refusal` | what cannot be answered + nearest answerable |
| `Clarification` | 2–4 selectable chips, each a valid next turn |
| `Disagreement` | VER conflict: both derivations, neither chosen |
| `Unrenderable` | no component fits — decline rather than improvise |

**`ScalarAnswer` renders exactly five things and refuses a sixth:** the number
at 40px JetBrains Mono (the largest type anywhere in YELDA — the hierarchy of
the whole system points at the answer), what it measures in docket treatment,
the denominator when the metric is a rate, the interval as a **hairline bracket**
rather than a `±` because the propagated interval is asymmetric, and one brass
affordance opening provenance.

**Motion budget, total:** resolution-strip stagger, agent-row appends,
component rise, verification glyph. Nothing else moves.

**Shimmer is reserved for AI computation.** Plain data loading uses a static
placeholder, so a reader can tell a working model from a query in flight.

## THE CHANEL PASS

| Screen | Removed |
|---|---|
| Answer stage | The question, repeated above the answer. It is already the selected row in the thread rail; repeating it is a chat-column habit with no purpose here. |
| Thread rail | Timestamps per turn. The turn number is the ordering; a clock time adds noise an officer never reads. |
| Provenance rail | The close button. `⌘\` and the collapsed edge tab are enough, and the rail is the argument — it should not invite dismissal. |
| Refusal | The word "Sorry". Refusal is a designed state, not an apology. |
| Input bar | The character counter. Nobody has ever been helped by one. |
