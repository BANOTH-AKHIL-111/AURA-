# Phase 2 test log

| Check | Evidence |
|---|---|
| Pytest and HTTPX with isolated pgvector | 28 passed locally, including the regression for the Gemini SDK's transport reset. GitHub Actions passed all 27 tests before that regression test was added. The integration suite exercised PostgreSQL queries, RLS and scoped access, idempotency, actor audit, threshold routing, feedback, status, confirmed resolution and MTTR. Gemini output and user authentication were doubled for deterministic tests. |
| Model connectivity | Structured response and 768-dimensional embedding calls succeeded against the verified Gemini models. |
| Real provider plus local pgvector | Known case produced a cited grounded recommendation. Weak and ambiguous inputs produced tentative guidance. Three unjudged held-out cases were measured separately. |
| Dataset preparation | 1,945 valid records and zero shared scenario groups across KB and held-out data. Original SHA-256 verified. |
| Vite | Production bundle built. Vite reported a JavaScript chunk size warning. |
| Browser | Headless Edge passed sign-in, intake, analysis, queue, feedback, resolution, reload persistence and mobile analytics navigation with test auth, test provider and local pgvector. |
| Container | The Linux amd64 image started as user `aura`. At `http://127.0.0.1:18000/`, the frontend loaded and liveness returned 200. Readiness returned the expected 503 without runtime DB configuration. |
| Supabase | Both migrations applied, pgvector 0.8.2 present, nine RLS-enabled application tables, anonymous SELECT denied, and no security-advisor findings at the core migration check. |
| Hosted runtime follow-up | Verified TLS logins using non-admin runtime and importer roles. A rolled-back test as the runtime role verified ticket insert, owner read, audit insert and cross-owner denial. The locally running frontend, health and hosted database readiness returned HTTP 200. The 28 automated tests passed again. |

Run the isolated test suite with the [README commands](../README.md#local-setup). Live hosted startup, public HTTPS and Azure automatic deployment require separate verification. No MTTR improvement figures have been measured.
