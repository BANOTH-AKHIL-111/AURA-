# AURA+ project instructions

Phase 1 consists of planning and documentation. Start implementation only upon the user's explicit Phase 2 instruction. At the start of future sessions, read [README](README.md), [solution design](SOLUTION_DESIGN.md) and all Phase 1 documents linked from the README before making implementation changes. Review the applicable contracts and user authorization before executing changes.

## Approved design

- React/JavaScript/Vite/Tailwind/Recharts UI, Python/FastAPI/Pydantic/Uvicorn backend, Supabase PostgreSQL with pgvector, one modular monolith and custom Python orchestration.
- Preserve `dataset/train.parquet` unchanged. Use Pandas and PyArrow for documented preprocessing. Keep held-out groups outside the KB and few-shot examples. Preserve schema, provenance and explicit nulls.
- Persist intake before AI. Classify with Gemini Flash structured output and vetted historical few-shot examples. Apply deterministic impact/urgency priority. Use the selected Gemini embedding configuration for intake-only text after model and dimensionality verification. Proposed size is 768.
- Retrieve exact Top-5 resolved KB matches directly by cosine similarity. Apply 0.85 inclusively to each score and separately validate evidence sufficient for grounded RAG. Weak, unsupported or conflicting cases require review. Analysts decide and confirm actual resolution. Do not train or fine-tune models, introduce traditional classifiers, use autonomous agents, or execute remediation. Ask before introducing LangChain/LangGraph or changing the approved architecture.
- Use the API, evidence modes, taxonomy, status and environment contracts in [docs](README.md#documentation). Coordinate changes with owners and update affected artifacts.

## Engineering and verification

Use readable modules and typed Pydantic models. Keep business rules deterministic, external calls bounded, writes atomic and retries idempotent. Preserve API behavior, version concurrency-sensitive updates and record auditable actor actions and timestamps. Add focused regression coverage for unsupported recommendations, reviewer authorization, persistence/replay, threshold equality and MTTR denominators. Use Pytest/HTTPX, test integration from intake to confirmed resolution, and record actual validation results. Review visual and accessibility states in the built UI.

Apply backend authorization, least privilege, RLS and redaction. Keep private credentials in ignored local environment files or Azure Container Apps Secrets. Keep protected information out of logs, prompts, browser code and images. Measure recommendation latency independently from actual resolution duration.

Use one shared GitHub repository, feature branches, meaningful commits and coordinated contract review. On authorized main pushes, GitHub Actions tests and smoke-checks a Docker image, publishes it to GHCR and deploys the immutable digest to Azure Container Apps through scoped OIDC/RBAC. Preserve runtime secrets, check HTTPS and readiness, and keep a verified rollback target.

**Definition of done.** All requested acceptance criteria are verified against the normal entry points. Data integrity, review, feedback, search, confirmed-resolution metrics, failure handling and security boundaries are verified. Deployment is verified if authorized, and observed results, limitations and outstanding gates are recorded.

**Approval boundaries.** Phase 1 ends after documentation verification. Obtain explicit authorization as needed for external resource creation, repository writes, migrations, uploads, deployment and irreversible changes. User instructions govern whether related Phase 2 actions are authorized.
