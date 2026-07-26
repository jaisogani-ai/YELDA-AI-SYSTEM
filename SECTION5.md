# SECTION 5 — the boundary we drew, and why

*A presentation asset. This is the responsible-AI argument, written to be read
aloud.*

---

## What PS1 §5 asked for

> **Criminology-Based Offender Profiling**
> • Identification of repeat offenders and habitual criminals.
> • Behavioral analysis of offenders based on crime history and modus operandi.
> • **Risk scoring of offenders to prioritize investigation.**

Three requests. We built two of them. The third — a per-person risk score — we
deliberately did not build, and this document is why.

Every other team will build the score. We are the team that can explain, with
citations, why that was the wrong thing to build.

---

## What we built

**1 · Repeat-offender identification — as a record, not a prediction.**

Prior FIRs, prior convictions, pending cases: these are *facts from the case
record*. A count of a person's prior cases is a fact. A projected probability
that they will offend again is not — it is a model output dressed as a fact. We
surface the first and refuse the second. The distinction is the whole point.

**2 · Behavioural analysis by modus operandi — at the case level.**

MO-signature clustering groups *cases* by interpretable features — entry method,
timing, target type, approach. Interpretable features, never embeddings, so an
investigator can read why two cases clustered. This delivers "behavioural
analysis based on crime history and modus operandi" at the defensible level: the
case, not the person.

**3 · Case-priority scoring — the reframe that actually serves the stated goal.**

The requirement's *own justification* is "to prioritize investigation." So we
prioritise investigation — by ranking **cases**, not people:

- statutory-clock proximity (which case loses the right to custody first),
- evidence-gap severity (which case will fail at trial for a fixable reason),
- linkage strength (which case connects to others).

An investigating officer gets exactly what the requirement was reaching for — a
defensible order of work — with nothing scored about any human being's future.

---

## What we refused, and the evidence for refusing it

A per-person danger score is not a gap in our system. It is a line we drew, on
evidence.

**Chicago's Strategic Subject List.** Chicago PD scored residents 0–500 on
likelihood of involvement in violence. A legal challenge and reporting revealed
the list had grown to include **everyone arrested or fingerprinted in the city
since 2013** — roughly **400,000 people**, a large share never convicted of
anything. RAND's evaluation found it **did not reduce the gun violence it was
built to prevent**. It was **terminated in 2019** after investigations found it
inaccurate, ineffective, and racially biased.

**The regulatory direction of travel.** The EU AI Act now prohibits AI systems
that assess or predict the risk of a person committing a crime **based solely on
profiling or personality traits**. It does not bind in India — but it is the
clearest existing statement of a global consensus that this specific design is
unsafe, and we chose to meet that standard rather than the minimum.

**The domestic evidence.** Lum & Isaac showed that a system trained on
*reported* crime amplifies existing enforcement geography — in Oakland, a
predictive tool concentrated on areas with 200× the drug-arrest rate while
survey data showed drug use spread evenly across the city. A person-risk model
inherits every bias in the arrest record it learns from, and then launders it as
an objective score.

---

## What a lawful version would require

We are not saying this can never be built. We are saying it cannot be built
*like this*, by a hackathon team, on an arrest record, without:

1. **Statutory authorisation** — an explicit legal basis for scoring an
   individual, which does not currently exist.
2. **An intervention design** — a score with no defined, humane, non-punitive
   response attached is just a watchlist. What happens to a high-scored person
   must be designed before the score is.
3. **Independent audit** — external, ongoing, with the power to terminate, of
   exactly the kind whose *absence* let Chicago's list run for years.

Absent all three, the responsible engineering decision is to decline, and to
build the case-level tool that serves the same operational need.

---

## The one sentence

> Every competing team will show you a number next to a person's name. We will
> show you why the last police force that did lost the lawsuit, failed the
> evaluation, and shut the program down — and we will show you the case-priority
> tool that does the job the requirement actually needed doing.

---

*Enforced in code, not just asserted here: `tests/test_no_person_scoring.py`
fails the build at four layers if a per-person score ever becomes possible — no
scoring column, no route accepting a person ID, no engine parameterised by a
person, no metric grained on a person. See also `DECISIONS.md` D-05 and D-18.*
