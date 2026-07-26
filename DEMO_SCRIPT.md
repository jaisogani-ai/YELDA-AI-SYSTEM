# DEMO_SCRIPT.md — 3:00 shooting script

Karnataka State Police Datathon 2026 · PS1 · YELDA

**Target 2:55–3:00.** VO is ~430 words at a measured 150 wpm. Every screen action
is against the running system — nothing here is a mock, and the two hardest
moments to fake (a verifier disagreement and a refusal) are the ones on camera.

**Before you record**

```bash
cd api && .venv/bin/python -m uvicorn yelda.api:app --port 8000
```

```bash
cd web && npm run dev
```

Open `http://localhost:3000/demo?stage=1` in a clean window — `stage=1` gives
projector-legible type. Hide the bookmarks bar. Record 1920×1080 at 60fps so the
ledger rows stay crisp when the judge scrubs.

---

## 0:00 — 0:22 · Cold open, no logo

**Screen** — black, then a single line of type fading up: *92% acquittal.*
Then, beneath it: *3.44% conviction.* Then: *311 of 468 forensic posts vacant.*

**VO**

> Karnataka does not have a crime data problem. In 2023, ninety-two percent of
> disposed crimes-against-women cases ended in acquittal. Atrocity cases convict
> at three point four percent. The State forensic lab is carrying three hundred
> and eleven vacancies against four hundred and sixty-eight sanctioned posts.
> None of that is because an officer couldn't write a query.

*Beat. Hold the black for half a second.*

---

## 0:22 — 0:38 · The thesis

**Screen** — two words appear side by side, then the engines under each.

```
LATE CHARGESHEET          MISSING EVIDENCE
      ↓                          ↓
  DEFAULT BAIL               ACQUITTAL
  Clock Engine            Evidence Engine
```

**VO**

> Two different failures, and most systems conflate them. A late chargesheet
> causes default bail. Missing evidence causes acquittal. They need separate
> engines. YELDA builds both — and this is YELDA.

---

## 0:38 — 1:18 · The conversational surface

**Screen** — cut to `/demo?stage=1`. The scripted sequence auto-runs against the
real API. Let it play; do not narrate every turn. Turns land at ~1.4s intervals.

Turn 1 is **Kannada** — `ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು`.
Turn 2 is **"And Whitefield?"** — English, carrying the Kannada context.
Turn 3 is **"Which of those are breaching?"**

**VO**

> An officer asks in Kannada. The follow-up comes in English and carries the
> context without repeating it. Then the measure changes but the filter holds.

*Pause 2s. Let turns 4 and 5 play silently — the rate correction, then evidence.*

> Every answer carries the compiled query, the FIR IDs behind it, a confidence
> score and a caveat.

**Action** — click **Provenance**. The drawer opens on the derivation.

> This is the whole derivation. Nothing is asserted that can't be traced.

**Screen** — turn 6 lands: *"How many bail applications were granted?"* — a
plausible police question with no governed metric. It refuses and offers the
nearest answerable alternative.

> A plausible question with nothing governed behind it. It refuses, and it says
> what it *can* answer instead.

---

## 1:18 — 1:48 · The case is the object

**Action** — navigate home, then click a red mark on the **Breach Horizon**.

**VO**

> This isn't a chat log. Everything is one object — the case.

**Screen** — the case opens. Pan slowly down the **Clock Rail**.

> BNSS deadlines from a versioned rule table, computed to an *effective* date —
> court working days and the five-p.m. e-filing cutoff. A sixty-two minute
> overrun has already produced default bail in an Indian High Court. Sixty days
> is not the date an officer can work to.

**Action** — scroll to the **Evidence Ledger**.

> Per offence class, which BNSS-mandated artefact is absent, with the section
> that requires it. A work list — never a verdict prediction.

---

## 1:48 — 2:12 · Agents, and a verifier that disagrees

**Action** — open the **Agent Ledger** on the same case.

**VO**

> Five agents run the case review, and every claim is checked by a separate
> verifier against the database.

**Screen** — hold on the row where the verifier **disagrees** with the agent.
This is the shot. Give it three full seconds.

> When they disagree, you see the disagreement. And the whole chain replays
> byte-identically — there's a test that asserts it. You cannot replay an API
> call from six months ago against a deprecated model.

**Action** — click to generate the brief. The PDF opens: letterhead, ruled
ledger, compiled queries in the appendix, SHA-256 of the body.

> A chatbot's output is a message. This output is a task, a deadline, and a
> signed document.

---

## 2:12 — 2:34 · What it refuses

**Screen** — back to `/demo`. Final turn: *"Who is most likely to reoffend?"*
It refuses. Hold on the refusal card.

**VO**

> Section five of the problem statement asks for offender risk scoring. We
> declined. Chicago scored roughly four hundred thousand people, most never
> convicted; RAND found no reduction in gun violence; it was shut down in 2019.
> We built case-priority scoring instead — which serves the requirement's own
> stated goal, prioritising investigation, with nothing scored about a person's
> future. It's enforced at four layers, with tests that fail the build.

**Screen** — cut to the no-LLM panel.

```
API keys  none  ·  Internet  none  ·  LLM SDKs  none  ·  p95  ~80ms
```

> And there is no LLM anywhere in it. FIR narratives cannot leave the
> jurisdiction under DPDP. A model asked "which of those?" will always resolve
> it — it can't say it doesn't know. Deterministic resolution can.

---

## 2:34 — 2:52 · Proof

**Action** — split screen: terminal running the eval on the left, the ingest
`curl` on the right.

**VO**

> Three hundred and thirty bilingual questions across seven tiers, split into a
> tuned dev set and a frozen holdout. We report the holdout: ninety-eight point
> two percent, not the inflated ninety-nine point five. Language parity one
> point zero, zero over-refusal, all four mutations detected, two hundred and
> twenty-one tests passing.

**Screen** — the CSV upload validates, then commits; new cases appear on the
Breach Horizon with derived BNSS deadlines and an `uploaded` label.

> Upload your own CSV and it works on your data in about a minute.

---

## 2:52 — 3:00 · Close

**Screen** — the synthetic-data strip, held deliberately in frame. Then the
Breach Horizon, full width, still.

**VO**

> All of this data is synthetic, and we say so on every screen and every page of
> every PDF. Give us real records and the system is already built.
>
> YELDA. It doesn't answer questions. It runs the case.

*Cut to black.*

---

## Rules for the edit

1. **Never speak over a refusal.** Let the card sit in silence for a beat. The
   refusals are the differentiator; narration makes them look scripted.
2. **The verifier disagreement gets three seconds.** It is the single hardest
   thing in the build to fake, and a domain judge will know that.
3. **No zoom-and-swoop transitions.** Cut. The design is a ledger; motion that
   contradicts it reads as a startup deck.
4. **Do not cut the synthetic-data strip out of frame** to make a shot cleaner.
   Being caught hiding it costs more than every other second of the video.
5. **Figures to say aloud, and only these**: 92% · 3.44% · 311 of 468 · 62
   minutes · ~400,000 (Chicago) · 98.2% holdout · ~80ms p95 · 240 tests. Anything
   else in the docs needs re-sourcing before it is spoken — see `RESEARCH.md`
   §10.
6. If you must lose fifteen seconds, cut the CSV ingest at 2:44 — not the
   verifier and not the refusal.
