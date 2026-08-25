# Movie Finder — Implementation Backlog

## 1. Delivery strategy

Build a thin, deployable vertical slice before ingesting 10,000 films or adding
Gemini. It proves the password gate, cloud bindings, catalogue shape, filters,
and cinematic UI together on a small fixture catalogue. Each subsequent
milestone extends a working private site rather than creating an isolated
component.

### Technology boundary

- **Cloud runtime and UI:** TypeScript, React, Cloudflare Workers/Pages, D1,
  Vectorize, and R2.
- **Offline catalogue build:** Python, because downloading, cleaning, joining
  data, and generating local text embeddings are better supported there. It is
  never part of the hosted request path.
- **Repository:** one workspace with separate application and offline-tooling
  boundaries, shared versioned schemas, fixtures, and release manifests.

## 2. Global definition of done

A task is complete only when it has:

- typed inputs and validated outputs;
- automated tests at the appropriate boundary;
- no secret or raw private input in source, fixture, snapshot, or log;
- accessible error and loading behaviour when it affects the UI;
- relevant documentation updated; and
- a clear rollback or safe failure path if it changes cloud data.

## 3. Milestones and ordered work items

### M0 — Repository and local foundation

| ID | Work item | Depends on | Evidence of completion |
| --- | --- | --- | --- |
| M0.1 | Establish TypeScript app, Worker configuration, React entry point, Python tooling area, formatting, linting, and test runners. | — | Local app and tests run from documented commands. |
| M0.2 | Add safe ignore rules, `.dev.vars.example`, secret-name validation, and configuration schemas. | M0.1 | No local secret file can be committed; missing required secret names fail clearly. |
| M0.3 | Define shared API, catalogue, filter, and Gemini-parse TypeScript contracts. | M0.1 | Valid and invalid fixtures validate predictably. |
| M0.4 | Create small hand-curated film fixtures and benchmark-query fixtures. | M0.3 | Tests do not need network calls or real credentials. |

### M1 — Thin vertical slice

| ID | Work item | Depends on | Evidence of completion |
| --- | --- | --- | --- |
| M1.1 | Provision development D1 and create initial migration for films, relations, sessions, and feedback. | M0.3 | Migration applies locally and on a development database. |
| M1.2 | Load the small fixture catalogue and implement read-only Explore, film details, and basic filters. | M1.1, M0.4 | Filtered results contain only eligible fixture films. |
| M1.3 | Implement shared-password access, secure session, logout, expiry, and protected API middleware. | M1.1, M0.2 | Unauthenticated catalogue/API requests fail; session tests pass. |
| M1.4 | Build the dark cinematic Home, Results, Details, empty, loading, and error states. | M1.2, M1.3 | Desktop and mobile acceptance walkthrough passes. |
| M1.5 | Deploy a private development preview with synthetic data only. | M1.4 | A trusted tester can complete the main flow without production credentials. |

### M2 — Data pipeline and catalogue release

| ID | Work item | Depends on | Evidence of completion |
| --- | --- | --- | --- |
| M2.1 | Implement TMDB extraction with pagination, retry/backoff, source snapshots, and API-rate safeguards. | M0.2 | Re-runnable extract report records counts and failures. |
| M2.2 | Import MovieLens locally and generate only permitted aggregate quality/tag signals. | M0.4 | No user IDs or raw ratings appear in output. |
| M2.3 | Normalize, deduplicate, join IDs, select diverse catalogue candidates, and emit validation report. | M2.1, M2.2 | Every rejected record has a reason; selected count and coverage are reported. |
| M2.4 | Construct versioned search documents and generate changed-only embeddings locally. | M2.3 | Repeating unchanged build creates no vector work. |
| M2.5 | Publish a versioned release to D1, Vectorize, and R2; add controlled recovery command. | M2.4, M1.1 | Cloud smoke test and recovery rehearsal succeed. |
| M2.6 | Replace fixture data with first approved catalogue release. | M2.5 | Filter coverage and data-contract gates pass in cloud. |

### M3 — Hybrid retrieval and ranking

| ID | Work item | Depends on | Evidence of completion |
| --- | --- | --- | --- |
| M3.1 | Implement D1 FTS retrieval and indexed hard-filter queries. | M2.6 | Query-plan checks avoid interactive full scans. |
| M3.2 | Implement Vectorize candidate retrieval and candidate merging. | M2.6 | Vector result IDs resolve to valid active-catalogue films. |
| M3.3 | Implement normalized component scoring, unavailable-signal handling, seed-film mode, and diversity pass. | M3.1, M3.2 | Fixed fixtures reproduce exact expected order. |
| M3.4 | Implement factual explanation templates and no-result relaxation suggestions. | M3.3 | Every explanation is traceable to stored data or score signal. |
| M3.5 | Run the benchmark suite; record baseline metrics and tune only via versioned changes. | M3.4 | Phase-2 quality gates are measured and documented. |

### M4 — Natural language and temporary feedback

| ID | Work item | Depends on | Evidence of completion |
| --- | --- | --- | --- |
| M4.1 | Implement Gemini request adapter, strict response schema, server-side secret use, cache, and rate limits. | M1.3, M3.1 | Invalid/quota/error responses fall back without breaking search. |
| M4.2 | Surface editable interpreted-filter chips and an explicit Google-processing notice. | M4.1, M1.4 | Visitors can inspect, edit, or remove every parsed hard filter. |
| M4.3 | Implement session feedback, undo, expiry cleanup, watched visibility, and bounded re-ranking. | M1.3, M3.3 | Feedback never crosses anonymous sessions. |
| M4.4 | Add `More like this` from results and details. | M3.3 | Seed title is excluded and active filters still apply. |

### M5 — Release quality and operations

| ID | Work item | Depends on | Evidence of completion |
| --- | --- | --- | --- |
| M5.1 | Add security headers, CSP, CSRF/origin checks, privacy-safe structured logs, and quota/error monitoring. | M1.5, M4.1 | Security and failure-path tests pass. |
| M5.2 | Audit keyboard flow, contrast, screen-reader labels, reduced motion, touch targets, and mobile performance. | M4.4 | Accessibility checklist has no blocking failures. |
| M5.3 | Run production smoke tests and deploy the password-protected site. | M5.1, M5.2 | Release manifest, tested URL, and recovery artifact exist. |
| M5.4 | Write owner runbook: password rotation, data refresh, quota review, rollback, and incident response. | M5.3 | A future refresh can be performed without reading implementation code. |

## 4. Test plan by layer

| Layer | Tests |
| --- | --- |
| Offline pipeline | schema validation, deduplication, ID matching, selection diversity, document hash, no-raw-user-data check |
| D1 / Vectorize | migrations, indexed query plans, provider/region semantics, candidate-ID integrity, release version isolation |
| Ranking | hard-filter property tests, deterministic score fixtures, diversity fixtures, explanation provenance, benchmark metrics |
| Worker API | authentication, session expiry, rate limits, malformed input, Gemini/vector/database failure fallbacks |
| React UI | component states, filter chip editing, accessibility, responsive layouts, external-link safety |
| End-to-end | password → search → filters → detail → feedback → logout; natural-language fallback; no-result state |
| Release | deployment smoke test, secret-name validation, catalogue manifest check, rollback rehearsal |

## 5. Dependencies and critical path

```text
M0 foundation
   ↓
M1 private vertical slice ────────────┐
   ↓                                  │
M2 catalogue release → M3 retrieval ─┼→ M4 Gemini + feedback → M5 release
                                      │
                     UI refinement ──┘
```

The critical path is M0 → M1 → M2 → M3 → M4 → M5. Visual refinements can run
alongside data and ranking work once M1 establishes the screen structure.

## 6. Explicit non-goals during implementation

- Do not add user accounts, permanent lists, collaborative filtering, series,
  a graph database, or a second cloud provider while the MVP milestones remain
  incomplete.
- Do not train models or use an LLM to generate catalogue data or final ranks.
- Do not automate source refreshes in the cloud; keep them controlled and
  manual until free-tier usage is understood.
- Do not expose a raw TMDB/MovieLens proxy endpoint to the browser.

## 7. First implementation checkpoint

Before advancing beyond M1, review a deployed vertical slice with a tiny
synthetic catalogue. It must answer these questions positively:

1. Does the private shared access feel frictionless but adequately protected?
2. Is the dark cinematic interface readable and useful on a phone?
3. Are filters understandable without a natural-language model?
4. Does the project structure support safe local data work and cloud runtime
   work without mixing secrets?

If not, revise the plan at M1. Do not spend effort ingesting or embedding the
full catalogue first.
