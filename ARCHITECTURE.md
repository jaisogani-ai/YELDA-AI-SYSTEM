# ARCHITECTURE.md

## The question you will be asked in the first ninety seconds

> *"Which LLM are you using?"*

**None.** There is no large language model anywhere in the query path, no
neural network, no external API, and no API key. The audit:

```
hardcoded secrets            none
outbound network calls       none
LLM SDKs installed           none
environment variables        4 — all deployment config, none secret
runtime dependencies         fastapi · uvicorn · pydantic · pyyaml · reportlab
```

The system runs air-gapped, on a laptop, with no internet, for zero marginal
cost per query, at a p95 of ~80ms.

**This is a design decision, not a gap.** Here is the reasoning, and here is
exactly where an LLM *would* go if you wanted one.

---

## Why not

### 1. FIR data cannot leave the jurisdiction

Sending case text to an external inference API means transmitting complainant
narratives, section codes and case status to a third-party processor, usually
outside India. Under the DPDP Act 2023 that is a data-fiduciary transfer
requiring a lawful basis this system does not have and should not assume.

A police platform that phones home on every query is not deployable, however
good the answers are. This one has no home to phone.

### 2. The failure mode is wrong for the domain

An LLM asked to resolve "which of those are breaching?" will *always* resolve
it. It cannot return "I cannot tell what 'those' refers to." Confident wrong
answers are the specific failure this system is built to prevent, because a
wrong FIR count in a chargesheet is not a bad user experience — it is a case.

Deterministic resolution can decline. That is why `CLARIFICATION` exists as a
first-class response type alongside `VALUE` and `REFUSAL`.

### 3. Determinism is what makes an answer citable

`POST /replay/{chain_id}` reproduces an agent chain **byte-identically**, and a
test asserts it. Every answer carries a `response_hash` over its value,
compiled query and provenance. An officer can be asked in court why the system
said 47, and the answer is a rule table and a parameterised query — not a
sampled distribution.

You cannot replay a temperature-0 API call from six months ago against a model
version that has since been deprecated.

### 4. Text-to-SQL does not work at this scale anyway

Spider 2.0 reports **~21% execution accuracy** for frontier models on
enterprise-scale schemas. Karnataka Police IT is a 12-module ERP on MS SQL.
A system that guesses SQL there is wrong four times in five, and wrong
*confidently*.

---

## What the "AI" actually is

Not nothing, and worth being precise about:

| Component | Method |
|---|---|
| Intent resolution | Deterministic multi-candidate NLU over a governed synonym index, English + Kannada, with **execution-feedback reranking** — candidates are compiled and executed, and one returning rows outranks one that merely scored higher |
| Anaphora / ellipsis | Deterministic resolution against an explicit `ResolutionContext`, with every inheritance decision recorded and rendered |
| Case linkage | Graph traversal + **label propagation** community detection, chosen over modularity optimisation because its output is a membership list a human can check |
| Statutory clocks | Rule engine over a versioned table with a closed predicate grammar |
| Rates | Poisson + denominator-error interval propagation |
| Multi-agent | Six agents under a supervisor with typed contracts and enforced budgets, including **VER**, which independently re-derives every figure by a second route and reports `agree / disagree / cannot-verify` |

Measured on a **frozen holdout**: 98.2% across seven tiers, language parity
1.00, over-refusal 0%, 4/4 mutations detected.

---

## Where an LLM *would* go — exactly one place

The architecture has a designated socket for one, and it is deliberately not
where most systems put it.

```
                     ┌─────────────────────────────────┐
   officer's words → │  ①  PARAPHRASE NORMALISER       │ ← the only safe socket
                     │      (optional LLM)             │
                     └──────────────┬──────────────────┘
                                    ↓ canonical phrasing
                     ┌─────────────────────────────────┐
                     │  ②  SEMANTIC RESOLVER           │  deterministic
                     │      governed metrics only      │
                     └──────────────┬──────────────────┘
                                    ↓ resolved metric + filters
                     ┌─────────────────────────────────┐
                     │  ③  DSL COMPILER                │  parameterised, RLS,
                     │      whitelist + row caps       │  read-only
                     └──────────────┬──────────────────┘
                                    ↓
                              typed answer object
```

**An LLM at ① is safe** because everything downstream still enforces
correctness: it can only *rephrase*, and if its rephrasing does not resolve to a
governed metric the system refuses exactly as it does today. The blast radius of
a hallucination is a refusal, not a wrong number.

**An LLM at ② or ③ is not safe** and is not supported. That is where every
text-to-SQL product puts it, and it is why they score 21%.

### ① is built, and it is off

`api/yelda/semantic/normaliser.py`, selected by `YELDA_NORMALISER=claude`.
Unset — the default, and what ships — it resolves to `NullNormaliser`: no key,
no import, no outbound call, and the numbers at the top of this file hold
exactly.

Five constraints make it safe enough to ship at all, each with a test:

| | |
|---|---|
| **Off by default** | A typo in config fails *closed* to the air-gapped path, never open |
| **Second chance only** | It runs *after* an `UNRESOLVED_METRIC` refusal, never before. A question the deterministic path already answers is never sent anywhere — so enabling it is arithmetically incapable of turning a right answer wrong. The worst case is a refusal that stays a refusal |
| **Policy refusals are never retried** | Person-level scoring and protected-attribute questions are ineligible. Rephrasing a banned question until it resolves is the attack the refusal layer exists to stop |
| **It never sees case data** | It is handed the question and the metric *labels* from `layer.yaml`. `build_prompt(question, vocabulary)` has no `conn`, no `rows`, no `principal` — there is no parameter through which case data could arrive, and a test asserts the signature stays that way |
| **Egress guard** | Even the question is withheld if it carries an FIR number, phone number, Aadhaar-shaped digit run, or email. Under DPDP the defensible transfer is a vocabulary lookup, never a person |

Its output is not trusted: it goes back through the same `resolve()` as any
typed question. It resolves to a governed metric or the refusal stands. It
cannot name a table, write a predicate, or reach the compiler. `provenance.
paraphrase` records both texts *inside the hashed body*, so an answer reached
this way cannot later be described as deterministic.

**Why it stays off by default:** the holdout sits at 98.2% without it. The
failures that remain are missing Kannada synonyms and vowel-sign ASR
substitutions — both fixed by editing `layer.yaml`, a data change an SME can
make and a reviewer can inspect. Adding a model to solve a problem a YAML edit
solves is the wrong trade.

**When to turn it on:** when KSP-officer-authored questions arrive and the
holdout falls. Officers use station slang and abbreviations no outsider would
invent. The socket is there, tested, and bounded — so that decision is a config
change and not a rebuild.

---

## What this costs

Stated plainly, because the trade is real:

- **Coverage is bounded by `layer.yaml`.** 21 governed metrics. A question
  outside them is refused, not answered. That ceiling is visible and editable
  rather than emergent and mysterious — but it is a ceiling.
- **Novel phrasing needs a synonym.** The voice evaluation found this exactly:
  Kannada vowel-sign substitutions defeat exact matching, and the honest fix is
  more synonyms, not fuzzy matching that would create matches the layer's author
  never declared.
- **No open-ended summarisation.** The system will not write you a paragraph
  about a case. It will show you the case diary, the deadlines, and the missing
  artefacts.

---

## What this means operationally

| | |
|---|---|
| API keys required | **none** (socket ① is opt-in and ships off) |
| Internet required | **none** |
| Per-query cost | **zero** |
| Data leaving the deployment | **none** |
| p95 latency | **~80ms** |
| Vendor lock-in | **none** |
| Reproducible in court | **yes** — byte-identical replay, hash-chained audit |
| Runs air-gapped | **yes** |

For a state police deployment, that last column is not a nice-to-have. It is
the difference between a system that can be procured and one that cannot.
