# Requirements and traceability

The first table captures Phase 1 acceptance criteria. The Phase 2 table records implementation and verification scope.

| ID | Functional requirement and acceptance criteria | Components | Planned verification |
|---|---|---|---|
| FR-01 | Return taxonomy category and subcategory, effective priority, confidence, reason and missing information using Gemini structured classification and historical few-shot examples. Validate label pair and enforce the impact/urgency matrix. | Classifier, taxonomy, priority rules | T01, T02 |
| FR-02 | Return up to five resolved historical candidates ranked by cosine similarity using intake text with title, description, symptoms and application when available. Preserve scores and rank. A candidate is a possible duplicate, subject to review. | Embedding adapter, pgvector | T03 |
| FR-03 | Recommend one or more resolution paths from sufficient consistent qualifying evidence. Otherwise provide labelled tentative diagnostics, clarification or escalation with mandatory review. | Recommendation service, review routing | T04, T05 |
| FR-04 | Show historical IDs, source excerpts, resolutions, scores, relevance reasons and provenance labels. Reject unsupported citations and preserve source evidence. | Evidence validator, analysis view | T04 |
| FR-05 | Detect weak similarity, uncertain labels, missing information, conflicts, unsupported output and provider failure. Preserve intake and safely route to review where possible. | Workflow, retry and review rules | T02, T05 |
| FR-06 | Persist useful, incorrect and unresolved feedback, classification corrections, review actions and analyst-confirmed actual resolutions. | Feedback, status and resolution endpoints | T06 |
| FR-07 | Support text search and filters for category, subcategory, priority, application, status, date, assignment group and environment where available. | List endpoints, indexes, UI | T07 |
| FR-08 | Preserve original ticket, prediction and confidence, retrieved IDs and scores, recommendation and source, review state, analyst actions and timestamps. | Tables, audit events, analysis UI | T06, T08 |
| FR-09 | Compare separately computed manual and AI-assisted MTTR from comparable tickets with confirmed resolution timestamps. Store recommendation time separately. | Resolution, analytics, Recharts | T09 |

| Non-functional requirement | Proposed acceptance criterion |
|---|---|
| Reliability | Persist intake before calling Gemini. Bound provider calls and retries. Idempotent creation, analysis and analyst writes. Failed persistence returns a service error. |
| Security and privacy | Enforce role and ticket access server-side, secure private schema, redact external payloads, keep credentials server-side, gate privileged actions on a human decision. |
| Performance | Exact Top-5 initially. Measure stage and endpoint latency and choose a demo latency budget after observing the real services. |
| Auditability and accessibility | UTC records with request and actor identifiers. Keyboard-operable workflows and textual score, source, and review labels. |
| Deployability | Build one reproducible image, smoke test it, deploy an immutable digest and verify HTTPS health with a rollback target. |

Verification IDs and expected behavior are defined in the [test plan](12_TEST_AND_EVALUATION_PLAN.md).

## Phase 2 traceability

| ID | Status | Implementation and endpoint | Test evidence |
|---|---|---|---|
| FR-01 | Verified | `services/analysis.py` and `core/rules.py`, POST ticket analysis | Schema, taxonomy and priority matrix tests passed. Model connectivity and structured output were tested independently. |
| FR-02 | Verified | `repositories/postgres.py`, analysis endpoints | Exact pgvector query returned five ordered candidates in real local PostgreSQL. Cosine conversion and threshold boundaries passed. |
| FR-03 | Verified | `services/analysis.py`, POST ticket analysis | Grounded and tentative branches passed with a provider double and real local retrieval. |
| FR-04 | Verified | `services/analysis.py`, evidence snapshots and historical APIs | Valid ID/excerpt stored, invented citation rejected, requester evidence visibility restricted. |
| FR-05 | Verified | `services/analysis.py`, review filter | Weak similarity, conflicting evidence and unavailable provider tests routed to review. |
| FR-06 | Verified | `repositories/postgres.py`, feedback/status/resolve APIs | Analyst feedback persisted, pending review prevented resolution, and manual and assisted closure passed. |
| FR-07 | Verified | `repositories/postgres.py`, ticket and historical list APIs | Real scoped ticket keyword and category/status filtering passed. Pagination cursor validation is unit-tested. |
| FR-08 | Verified | SQL migrations and repository writes | Local PostgreSQL audit query confirmed creation, AI attempt, feedback and actual closure events. |
| FR-09 | Verified | `services/analytics.py`, GET analytics MTTR | Local manual and assisted resolution events populated aggregates. Unit checks covered missing cohorts and zero baseline. Controlled improvement remains unmeasured. |

Verification scope is local Pytest/HTTPX against pgvector with mocked identity and provider. Hosted runtime and full knowledge-base checks are tracked in the [test log](TEST_LOG.md).
