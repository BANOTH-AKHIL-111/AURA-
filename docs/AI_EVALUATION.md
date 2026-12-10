# AI evaluation

## Verified model access

The configured generation model is `gemini-3.5-flash-lite` for classification and resolution. Live metadata and structured JSON requests verified both schemas. The existing embedding profile remains `gemini-embedding-001` at 768 dimensions. The runtime uses a 12-second call timeout and a 55-second workflow budget.

The Flash Lite branch check used a synthetic mouse incident, real hosted vectors and a cached real query vector. In a scoped candidate set with a known match it returned a grounded recommendation with one validated citation. With five candidates below 0.85 it returned tentative guidance with no citations. Both required human review. The active application still excludes the partial hosted KB.

## Branch tests

| Worked scenario | Isolated test evidence |
|---|---|
| Strong match · mouse stops moving | Exact PostgreSQL cosine retrieval returned five sorted candidates. The mocked model cited a qualifying historical excerpt and canonical diagnostic step. Analyst review preceded assisted resolution. |
| Weak match · simulated orthogonal query | No score qualified; tentative diagnostic suggestions carried no citations and appeared in the mandatory review queue. |
| Conflicting incident · mock identifies conflict | Available matches remained inspectable, source type was evidence-only and review remained required. |
| Invented evidence and quota | An invented source ID produced evidence-only review; the quota scenario preserved the original and returned provider/review reason codes. |

Unit tests cover 0.8499, 0.8500, and 0.8501. These results verify policy and persistence with test vectors and mocks. They do not estimate live model quality.

## Held-out protocol

Run `python -m evals.run --limit 3` against a completed KB. Use `--reviewer-labels` for independent taxonomy and priority labels, relevant historical IDs and rated recommendation criteria, and `--record` to save aggregate results with the dedicated admin configuration. Group disjointness is enforced at preparation and ingestion. Review expected labels and relevant IDs independently before reporting accuracy, precision, recall, macro F1, MRR or recommendation quality. No independent adjudication was supplied. An absent denominator is represented as null. Controlled MTTR requires analyst-confirmed closures and an explicitly approved comparison group.

## Real-provider local smoke

Gemini and local pgvector ran against a six-vector synthetic fixture. Results are single-run observations.

| Case | Top cosine | Outcome | End-to-end |
|---|---:|---|---:|
| Known-case USB mouse | 1.0000 | Hardware/P4, historically grounded, one validated citation, pending review | 18.79 s |
| Weak-match calendar locale | 0.5300 | Software, tentative guidance, mandatory review | 17.90 s |
| Ambiguous database export | 0.6499 | Database, tentative guidance with mandatory review | 15.94 s |

The known case deliberately reuses fixture intake to exercise the grounded branch. The separate three-case held-out sample shared no scenario groups with the six-vector fixture. At thresholds 0.80, 0.85 and 0.90, respectively 1/3, 0/3 and 0/3 queries qualified. All three received tentative guidance with a mean end-to-end time of 13.95 seconds. No reviewed labels or relevance judgments were available. Classification accuracy, ranking quality, recommendation quality and MTTR improvement remain unmeasured. Tests used a provider double to exercise an explicit evidence conflict and invented citations. See [test log](TEST_LOG.md).
