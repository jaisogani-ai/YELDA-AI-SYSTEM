# DEPLOY.md — Zoho Catalyst

Catalyst is the Datathon's tech partner, so this deploys there. Everything below
has been executed, not sketched.

---

## Read this first: what works on Catalyst and what does not

**Reads: everything.** The semantic layer, DSL compiler, clock engine, evidence
engine, linkage, rates, refusals, the Breach Horizon — all fully functional. The
seeded corpus is bundled read-only with the function and is identical on every
cold start.

**Writes: NOT DURABLE without Catalyst Data Store.** Catalyst Functions run on
an ephemeral filesystem. A write to the bundled SQLite is lost when the
container recycles and is invisible to concurrent invocations. This affects four
paths:

| Path | Consequence if left as-is |
|---|---|
| `audit_log` | The tamper-evident hash chain silently loses links |
| `conversation` / `turn` | Multi-turn context resets between requests |
| `agent_chain` | `POST /replay/{id}` cannot find its own chain |
| `fir` (CSV ingestion) | An uploaded case vanishes on recycle |

**The system says so rather than pretending.** `yelda.storage` detects the
serverless environment and every write response carries a `durability` block
stating that it is not persistent. `GET /governance/storage` returns the
table-by-table Data Store migration, with the audit log flagged as the hardest
piece — Data Store has no triggers, so the append-only guarantee has to be
re-established with Security Rules plus the existing `prev_hash` chain.

A write that silently disappears is worse than one that is refused, and far
worse than one that is labelled.

---

## Structure

```
catalyst.json                       project config
package.json                        the Next.js client, AT THE REPOSITORY ROOT
app/ components/ lib/               its source
functions/
  yelda_api/
    catalyst-config.json            advancedio · python3.9 · 512MB · 30s
    main.py                         Flask Request -> ASGI bridge -> FastAPI
    requirements.txt                exact pins
    yelda.db                        seeded corpus, read-only (~20 MB)
    vendor/yelda/                   the application package, vendored
client/                             Next.js static export (build artefact)
```

**Why the client lives at the root and not in `web/`.** A git-based deploy —
Catalyst Slate, and every service shaped like it — clones the repository and
runs `npm install` in the clone root. With the app one directory down, that
install fails before the build stage is ever reached:

```
npm error enoent Could not read package.json:
  ENOENT: no such file or directory, open '/catalyst/YELDA-AI-SYSTEM/package.json'
```

The root is where the tooling looks, so that is where the manifest is. Nothing
about the app changed — only its depth.

**Why the package is vendored.** Catalyst installs `requirements.txt` in its
build container but knows nothing about this repo's layout. `tools/build_catalyst.sh`
copies `api/yelda/` into the function so it is self-contained.

**Why the database is seeded at build time, not deploy time.** Seeding is
deterministic and takes ~20 seconds. Doing it in the build container would slow
every deploy and could produce a different corpus if the seed script changed
between build and deploy.

---

## Build and deploy

```bash
./tools/build_catalyst.sh
```

That seeds the corpus, vendors the package, `VACUUM`s and copies the database,
**verifies every vendored file parses as Python 3.9**, and exports the client.

```bash
catalyst deploy
```

---

## The Python 3.9 constraint

Catalyst's Advanced I/O runtime is **Python 3.9**. This codebase is written
against 3.11, which matters in two places:

1. **Syntax.** Every module carries `from __future__ import annotations`, so
   `str | None` in an annotation is a lazily-evaluated string and parses on 3.9.
   The build script asserts this with `ast.parse(..., feature_version=(3, 9))`
   over the vendored tree and **fails the build** if any file breaks.

2. **Runtime-evaluated annotations.** FastAPI and Pydantic evaluate route
   signatures and model fields at import. `str | None` is a *runtime* expression
   there and raises on 3.9 even with the future import. Every such annotation
   has been converted to `Optional[str]`. This is the failure mode that would
   have passed local tests and broken on first deploy.

---

## The ASGI bridge

Catalyst hands an Advanced I/O function a Flask `Request` (WSGI). YELDA is
FastAPI (ASGI). `a2wsgi.ASGIMiddleware` bridges them, so the entire application
runs unmodified — **there is no Catalyst-specific fork of the API, and nothing
in `yelda/` knows it is deployed here.**

Verified through the real contract (a Flask `Request` in, a Flask `Response`
out — not a FastAPI test client):

```
200  /health                       10,000 FIRs visible
200  /horizon?days=14&limit=3
200  /governance/storage
200  /rates/by/district
/ask   -> VALUE, clocks.breached, 16 rows
/ask   -> REFUSAL, PERSON_LEVEL_SCORING_REQUEST
/conversations -> durability warning attached
/ingest/template.csv -> 200, 623 bytes, text/csv   (binary passthrough works)
```

---

## The client, and the route change it forced

Catalyst Client hosting serves static files. `npm run export`
(`CATALYST_EXPORT=1 next build`) produces a static export.

A static export cannot pre-render `/case/[id]`, because case ids are created by
officers at runtime and there is no correct finite set to bake in. Rather than
keep two routes that behave differently in dev and production, **the dynamic
route was removed and there is now one route: `/case?id=275`.** It behaves
identically in both modes, so what a reviewer sees deployed is what was tested.

Set `NEXT_PUBLIC_API` to the deployed function URL; it defaults to
`/server/yelda_api`.

---

## The other route: Catalyst Slate (git-based)

Slate clones the repository and builds it as a Node application rather than
serving a pre-built export. Three things make that work, and all three are in
the repo rather than in console settings:

| Requirement | Where it is satisfied |
|---|---|
| `package.json` in the clone root | it is at the root — see *Structure* above |
| bind the port Catalyst assigns | `npm start` → `next start -p ${X_ZOHO_CATALYST_LISTEN_PORT:-${PORT:-3000}}` |
| a build that type-checks | `next build` runs a full `tsc` pass; the response types in `lib/api.ts` match what `api/yelda/answer/builder.py` actually returns |

The one setting that cannot live in the repo is the API base URL. `NEXT_PUBLIC_API`
is inlined at build time, so it has to be set as a **Slate deployment
environment variable** before the build — pointing at the deployed
`yelda_api` function's absolute URL. Slate serves the UI on its own domain, so
the relative `/server/yelda_api` default does not resolve there.

Slate runs the client only. The Python function still deploys through
`catalyst deploy`, and the two are independent.

---

## Services used, and one that is deliberately not

**Stratus** for object storage — generated brief PDFs, satellite tile fixtures,
evidence media.

**NOT File Store, Event Listeners or Cron.** All three reached end of life on
**30 April 2026**. That date has passed, so a new Catalyst project cannot see
them at all and there is nothing to migrate from. See `DECISIONS.md` D-14.

---

## Known limits

- **~20 MB function bundle**, mostly the seeded database. Fine for a demo;
  a production deploy moves the corpus to Data Store and the bundle shrinks to
  the ~500 KB package.
- **Cold start** pays SQLite open plus FastAPI import. Not measured on Catalyst.
- **`catalyst deploy` has not been run against a live project.** The bundle
  builds, the handler has been exercised through the real Flask contract, and
  the config matches Catalyst's documented schema — but no deployment has been
  observed end to end, and that is a different claim from "it deploys".
