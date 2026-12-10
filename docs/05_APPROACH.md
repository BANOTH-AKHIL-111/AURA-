# Selected approach

AURA+ combines Gemini classification with historical few-shot examples, semantic retrieval, threshold-based RAG, analyst review and dashboard analytics in a modular monolith. Classification returns structured triage labels and reasons. Python applies business rules. Top-5 candidates supply transparent evidence, with individually qualifying cases at cosine similarity ≥ 0.85 eligible for grounded generation when sufficient and consistent. Weak, unsupported or conflicting evidence requires review. Analyst feedback and actual closure are recorded.

| Baseline | AURA+ design difference | Trade-off |
|---|---|---|
| Manual handling | Consistent triage suggestions and ranked case evidence | Analyst judgment and feedback remain necessary |
| Keyword lookup | Semantic matching handles varied phrasing | Exact codes may still benefit from optional keyword search |
| LLM-only chatbot | Recommendations cite validated records with excerpts, or carry a tentative label and review | Grounding depends on corpus quality |
| Traditional ML-only classifier | Gemini uses a taxonomy and curated examples for structured labels and reasons | Calls add latency and quota and cost dependencies. Self-reported confidence can be unreliable. |
| Autonomous remediation | Analyst-controlled decisions and resolution with audit history | Automation stops at suggestions |

This design combines established techniques. Curated examples and independent evaluation labels are required. Model training or fine-tuning would take time, require separate quality controls and leave recommendation grounding unsolved.

## Technical decision register

| ID | Status | Decision and rationale |
|---|---|---|
| D01 | Approved | One React/FastAPI modular monolith with custom Python orchestration for same-origin UI/API and straightforward demo |
| D02 | Approved | Gemini Flash with historical few-shot structured classification before embedding and retrieval |
| D03 | Approved | Supabase pgvector exact cosine search, Top-5 directly, individual threshold routing at ≥ 0.85 |
| D04 | Approved | Grounded or tentative output with deterministic gates, mandatory review where required, human closure |
| D05 | Approved | GitHub Actions → Docker → GHCR → Azure Container Apps automatic authorized main deployments |
| D06 | Proposed | 768-dimensional versioned embeddings, 80/20 grouped split and exact-search measurement before HNSW |
| D07 | Proposed | Synchronous analysis with durable attempts and idempotent retry, private PostgreSQL schema, Supabase Auth and backend authorization |
| D08 | Pending | Generation/embedding IDs and settings, taxonomy review, confidence handling, calibrated threshold evidence, role bootstrap, GHCR visibility and Azure eligibility |

See [AI design](07_AI_DESIGN.md), [API contracts](09_API_DESIGN.md), and [implementation gates](15_IMPLEMENTATION_PLAN.md).
