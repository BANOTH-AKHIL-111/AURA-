# Test and evaluation plan

All scenarios and application tests are **Not Executed**. Worked cases use illustrative fixture inputs and hypothetical scores. Measured results remain pending.

## Protocol and metrics

Freeze the corpus, grouped splits, taxonomy, few-shot IDs, prompt and embedding configuration, thresholds, and evaluation suite. Use independent reviewers and adjudicate label and relevance disagreements. Hold out all near-duplicate and scenario variants from KB and few-shot examples. For retrieval, reviewers can identify genuinely related KB incidents from other groups, or mark a query as having no relevant KB match. Keep labels and expected answers outside inference input. For threshold tuning, use grouped calibration data from the KB allocation with each calibration query group excluded from its corresponding retrieval index and examples. Lock configuration and report held-out performance separately.

| Evaluation | Method and calculations |
|---|---|
| Classification | Category, subcategory and priority accuracy = correct / eligible labelled cases, counting abstention as incorrect for independently assigned targets and reporting the abstention rate. Report subcategory accuracy with category match required. Report per-label precision/recall, macro F1 across supported labels, and confusion matrix with unknown/abstained. Missing business input cases additionally test correct abstention. |
| Retrieval | Precision@5 = relevant hits / 5 under the standard fixed-k convention, Recall@5 = relevant hits / expected relevant KB IDs, MRR = mean reciprocal first relevant rank, zero when none retrieved. Report metric denominators and separate no-answer queries for recall. Strong-match coverage = queries with any score ≥ threshold / successful cosine queries. Incorrect-match rate = incorrect qualifying hits / all qualifying hits. Also report a query-level false-strong rate for no-answer queries. |
| Threshold sensitivity | Compare candidate operating points, e.g. 0.80, 0.85, 0.90, on calibration groups. Report coverage, incorrect strong-match rate, mandatory review rate and grounded precision. Separately unit-test 0.8499, 0.8500 and 0.8501 using full precision. Any threshold change requires team agreement. |
| Recommendations | Two reviewers score relevance, technical correctness, actionability, and groundedness using 0 = fails, 1 = partial, 2 = meets. Score escalation separately. Count unsupported material claims and invalid citations. Citation validity = valid citations / citations emitted. Report feedback rating distribution and usefulness denominator (rated results). |
| Confidence and fallback | Review false reassurance, uncertain labels, missing inputs, conflicts and failures. Report mandatory review rate among completed analyses and correct-routing rate against expectations. Stratify by evidence condition and document reviewer disagreement. |

## MTTR protocol

Use `resolved_at - created_at` for actual resolution duration, and sum that duration divided by the number of eligible resolved tickets for each handling method. Start the clock at persisted intake and end at analyst-confirmed resolution. Record classification, embedding, retrieval, generation and full recommendation latency independently. Measure analyst active handling time with observation or explicit timers and report it separately from elapsed resolution time. The recommendation timestamp marks a persisted usable recommendation.

Use matched scenario variants balanced by category, severity, difficulty, tools and analyst experience. Rotate analyst/order or randomize assignments where feasible to reduce practice effects. Manual participants can use the same standard reference information but cannot view AI advice for the scenario. AI-assisted participants record actual recommendation use. Record exclusions, incomplete cases, median, sample sizes, assignment method and outliers. Keep synthetic historical durations out of the comparison. Calculate `(manual MTTR - AI-assisted MTTR) / manual MTTR × 100` only for comparable valid cohorts with positive manual mean. Report small-sample uncertainty and demo conditions, and avoid causal claims from observational runs. Dashboard aggregates should retain counts and show unavailable values as null.

## Worked examples

| Fixture | Intake and classification | Retrieval and routing | Analyst and audit outcome |
|---|---|---|---|
| E01 · common fault | USB wired mouse has no pointer movement on one Windows endpoint. Low impact and medium urgency → P4. Hardware / Mouse, high self-reported confidence. | Top-5 fixture scores 0.90, 0.85, 0.82, 0.71, 0.65. Fixtures KB-101 and KB-102 qualify. KB-101 excerpt “Pointer recovered after testing a known-good USB port” supports a non-disruptive port/isolation check. KB-102 independently supports the same context. Return grounded path with cited IDs and prerequisites. | Analyst confirms known-good port test, rates useful, and records actual recovery time via resolve if appropriate. Audit records intake, scores, recommendation, feedback and closure. |
| E02 · weak match | Collaboration app intermittently loses screen sharing on one client with unknown urgency. Collaboration / Meetings, priority null, ask client version and urgency. | Scores 0.76, 0.70, 0.66, 0.64, 0.59. Tentative diagnostic guidance can request app version and compare browser vs desktop behavior. Empty citations, mandatory review. | Analyst requests clarification and marks unresolved if appropriate. Record review pending, feedback and clarification audit. No resolved timestamp yet. |
| E03 · conflicting evidence | Database clients fail intermittently in two environments. Reported high impact and medium urgency → P2. Database / Connectivity, uncertainty due to unclear scope. | Scores 0.91, 0.87, 0.80, 0.72, 0.66. Two qualifying fixtures attribute comparable symptoms to incompatible configurations, and the incoming service context can't distinguish them. Present conflict and no recommendation, mandatory review. | Analyst escalates to database support and asks which environment is affected. Audit scores, conflict and escalation. No resolved timestamp yet. |

## Application verification

| ID | Planned test and expected result | Requirements | State |
|---|---|---|---|
| T01 | Pytest/HTTPX create and replay. Pydantic rejects missing/oversize values, audit commits with valid intake, failure returns 503 without false persistence confirmation. | FR-01, FR-08 | Not Executed |
| T02 | Mock Gemini structured/invalid/unknown outputs, test all nine priority cells and missing fields. Audit effective and proposed values. | FR-01, FR-05 | Not Executed |
| T03 | pgvector fixtures verify cosine conversion, stable Top-5, empty/short lists, approved version, held-out exclusion and threshold boundaries. | FR-02, FR-05 | Not Executed |
| T04 | Grounded fixtures verify rank, source snapshots, matching excerpts, step support, valid IDs and rejection of unsupported citations. | FR-03, FR-04 | Not Executed |
| T05 | Weak, high-but-irrelevant, contradictory, ambiguous, injected prompt, missing context, throttling, timeouts and failed services. Correct mandatory review and bounded fallbacks. | FR-03, FR-05 | Not Executed |
| T06 | Feedback ratings, corrections, review and resolve transitions with persisted actor and timestamps, stale write and replay tests. | FR-06, FR-08 | Not Executed |
| T07 | Filter and text search, date ranges, unknown values, stable pagination and access scope. | FR-07 | Not Executed |
| T08 | Authorization and RLS isolation, read-only audit trail, redaction, no secrets in errors/logs, concurrent analysis claims, expired lease and stale finalize. | FR-04, FR-08 | Not Executed |
| T09 | UTC duration, empty cohorts, zero baseline, exclusions, rate and rounding. Recommendation timestamp must not close a ticket. | FR-09 | Not Executed |
| T10 | Execute E01–E03 through browser, verify responsive review controls, run Docker smoke and Azure HTTPS /health and /ready after deployment. | FR-01–FR-09 | Not Executed |
