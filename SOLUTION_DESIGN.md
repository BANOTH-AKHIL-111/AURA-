# AURA+ solution design

AURA+ is the Intelligent IT Ticket Analysis and Resolution Assistant for the HCLTech AI Engineer hackathon. It reduces repeated triage and history lookup by presenting explainable AI analysis, source evidence and review actions in one workspace. Analysts retain responsibility for decisions and actual resolution.

| ID | Planned capability |
|---|---|
| FR-01 | Structured Gemini classification, confidence and reason, with current-ticket priority |
| FR-02 | Semantic duplicate candidates and direct Top-5 resolved history retrieval |
| FR-03 | Evidence-backed recommendations or labelled tentative assistance |
| FR-04 | Historical IDs, excerpts, resolution, scores and reasons |
| FR-05 | Confidence, conflict and failure routing for human review |
| FR-06 | Ratings, corrections and actual resolution confirmation |
| FR-07 | Ticket and knowledge-base search and filters |
| FR-08 | Audit history for inputs, evidence, recommendations and decisions |
| FR-09 | Manual and AI-assisted MTTR based on confirmed timestamps |

## Architecture and decisions

The modular monolith combines React/JavaScript/Vite/Tailwind/Recharts with FastAPI/Pydantic/Uvicorn in one Docker image. Pandas/PyArrow prepare historical data. Python orchestrates Gemini Flash few-shot classification, deterministic impact/urgency priority rules, a verified Gemini embedding representation, and exact Supabase pgvector cosine retrieval. Swagger/OpenAPI exposes planned contracts, Pytest/HTTPX cover implementation and Python Logging captures timing and outcomes. GitHub Actions publishes the tested image to GHCR and deploys to Azure Container Apps through scoped GitHub OIDC and Azure RBAC. See the [full stack](docs/04_TECH_STACK.md) and [architecture diagrams](docs/06_ARCHITECTURE.md).

FastAPI validates and stores original tickets before AI. It classifies before retrieval, retrieves up to five eligible historical cases directly, then applies inclusive 0.85 to each individual cosine score. Qualifying evidence must be sufficient and consistent for grounded generation. Weak, contradictory or unsupported cases yield tentative diagnostics, clarification or escalation and mandatory review. Pydantic and Python validate output, priority, evidence and review flags. Supabase stores analyses and retrieved evidence alongside ticket, feedback and audit records. Backend scope, RLS, redaction and runtime secrets protect data and access.

The [database design](docs/08_DATABASE_DESIGN.md) defines relational tables, exact search and audit constraints. The [15 proposed API endpoints](docs/09_API_DESIGN.md) cover health, intake, analysis, search, analyst updates and analytics. [Six designed frontend views](docs/10_FRONTEND_DESIGN.md) cover overview, intake, analysis, knowledge, review and evaluation. Use immutable release digests, HTTPS verification and revision rollback. [Deployment design](docs/14_DEPLOYMENT_DESIGN.md).

## Verified findings and implementation gates

- The unchanged [local dataset](docs/11_DATASET_DESIGN.md) contains 745 unique closed synthetic incidents under MIT attribution to Alexander Meau. Nested records include historical root causes and resolution steps. The enhanced corpus is pending.
- Planning assumes English, analyst-led resolution, modest concurrency and permitted use of synthetic data and hosted services. The proposed enhancement adds approximately 1,200 synthetic records and uses a grouped 80/20 KB and held-out evaluation split. [Assumptions](docs/03_ASSUMPTIONS.md).
- Use held-out metrics for classification, retrieval and recommendations, and compare confirmed resolution times under controlled manual and assisted handling. Model availability, quotas, performance, groundedness and comparative MTTR are unevaluated. [Evaluation plan](docs/12_TEST_AND_EVALUATION_PLAN.md).
- Resolve exact Gemini model IDs and embedding compatibility, data curation and label review, authorization/pooling, Azure Malaysia West eligibility, OIDC permissions and GHCR visibility in Phase 2. Evaluate the 0.85 starting threshold and any classification confidence cutoff. [Implementation milestones](docs/15_IMPLEMENTATION_PLAN.md).
