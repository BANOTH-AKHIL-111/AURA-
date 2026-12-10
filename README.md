# AURA+

**Intelligent IT Ticket Analysis and Resolution Assistant** · HCLTech AI Engineer campus placement hackathon

Enterprise IT support analysts spend time classifying tickets, prioritizing incidents and looking for known resolutions. AURA+ persists intake, classifies with Gemini, retrieves the Top-5 comparable resolved incidents, offers evidence-backed diagnostic guidance and routes cases for analyst review. Analysts record corrections and feedback, confirm actual restoration and compare observed resolution durations across handling methods.

**Status:** GitHub `main` has a verified public GHCR release. Azure provisioning is pending after a management connection reset, and the deployment identity has no subscription visibility. See the [deployment guide](docs/DEPLOYMENT.md) for the immutable release, Cloud Shell bootstrap and health checks.

React, JavaScript, Vite, Tailwind CSS and Recharts form the frontend. FastAPI, Pydantic, Uvicorn, Gemini and custom Python orchestration form the backend. Pandas and PyArrow handle data preparation. Supabase Auth and PostgreSQL with pgvector provide identity and storage. Pytest and HTTPX validate the application. GitHub Actions builds a Docker image for GHCR and the Azure Container Apps release target.

```mermaid
flowchart LR
  UI["React and Recharts"] -->|Same-origin REST| API["FastAPI, Pydantic and Uvicorn"]
  API -->|Authenticate| Auth["Supabase Auth"]
  API -->|Persist intake and decisions| DB[("Supabase PostgreSQL + pgvector")]
  API -->|Classify, embed and recommend| G["Gemini API"]
  API -->|Read exact Top-5| DB
  Analyst["Analyst"] -->|Review and confirm restoration| UI
```

The Python workflow classifies saved intake with KB few-shot examples, computes priority from the impact/urgency matrix and embeds intake-only text. Exact Top-5 uses cosine similarity. Each candidate at or above 0.85 qualifies for evidence checks. Grounded steps require verified citations and compatible observations. Tentative guidance or evidence-only outcomes remain available for review. No external remediation is executed.

## Local setup

Run from the repository root on PowerShell with Python 3.14 and Node.js 22.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
npm.cmd ci --prefix frontend
npm.cmd run build --prefix frontend
Copy-Item .env.example .env
```

Copy the template only if `.env` does not already exist. Set `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` from the dedicated project. Set the restricted role's `DATABASE_URL` and your `GEMINI_API_KEY` there. Verify available models with `python -m scripts.verify_gemini --save`, using the virtual environment interpreter. Gemini model IDs, embedding dimensions, search limits and logging are in [.env.example](.env.example). The optional `SUPABASE_ADMIN_DATABASE_URL` and `SUPABASE_SECRET_KEY` are operator settings for provisioning and stay outside the runtime.

Apply the [migrations](supabase/migrations) using the documented migration process. On the dedicated project, the operator can set an admin Session pooler DSN and run `python -m scripts.provision_runtime` to configure the restricted runtime role. Admit only intended Auth user IDs by setting their trusted `app_metadata.aura_access` to true. Supply `role=analyst` and `assignment_group=Service Desk` for analysts. Requester accounts do not need an analyst role. Users without the access flag cannot call protected APIs.

If the dedicated `aura_ingest` operator is configured, the importer uses `SUPABASE_INGEST_DATABASE_URL` for the KB and leaves application data inaccessible to that role. `python -m scripts.ingest_knowledge --cached-only` copies available cached embeddings without calling Gemini. Resume the normal import when Gemini accepts new requests. The manifest activates retrieval only after the complete profile is present. Both operator DSNs are local configuration and belong outside the Azure runtime.

For an approved test account, set `SUPABASE_SECRET_KEY` from the dedicated project's API Keys settings in the ignored local file and run `python -m scripts.create_demo_account <approved-email> --analyst`. Enter the password only at the hidden prompt. Omit `--analyst` for a requester. The script creates a confirmed test account without sending email.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
.\.venv\Scripts\python.exe -m pytest -q
```

Use `http://127.0.0.1:8000/` for the built UI, `/docs` for development OpenAPI, and `/health` and `/ready` for checks. The pgvector integration tests run when `AURA_TEST_ADMIN_DSN` and `AURA_TEST_RUNTIME_DSN` point to an isolated loopback PostgreSQL fixture. CI configures that fixture automatically.

For a local workspace without sign-in, set `LOCAL_DASHBOARD=true` and `APP_ENV=development`. Use Dashboard for metrics, Create Ticket for intake, Tickets for search, and Human Review for pending decisions. This mode uses a shared local analyst identity and accepts only direct loopback requests. Keep the server bound to loopback, and use an isolated database for demos. Production disables this mode.

Create Ticket asks only for a description. AURA+ saves the ticket and opens its detail view while Gemini assigns the category and proposes a priority from the described impact and urgency. When those inputs can be inferred, the approved matrix determines the saved priority. If the description supports only a provisional priority, the detail view labels it and flags it for review.

## Dataset and API

The unchanged source Parquet contains 745 synthetic incidents attributed to Alexander Meau under MIT. Place it at `dataset/train.parquet`, then run `python -m scripts.prepare_dataset` using the virtual environment. The latest run produced 1,945 valid records, split into 1,556 KB and 389 held-out records plus taxonomy and four few-shot selections. `python -m scripts.ingest_knowledge` validates the split, caches real embedding calls and activates retrieval only after all expected rows are stored. [Dataset quality](docs/DATASET_QUALITY_REPORT.md) · [Public source](https://huggingface.co/datasets/ameau01/synthetic-it-support-tickets).

The schema contains tickets, historical tickets, analyses, evidence, feedback, audit logs, replay identifiers, import manifests, and evaluation runs. The [API contracts](docs/09_API_DESIGN.md) list the 15 core endpoints. Auth, session and taxonomy helper routes support the UI. See [AI evaluation](docs/AI_EVALUATION.md) for actual smoke evidence and conditions for scored evaluation.

## Docker and release

```powershell
docker build --platform linux/amd64 -t aura-plus:local .
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env.runtime aura-plus:local
```

For container runtime use, pass an environment file containing runtime settings only. Keep operator credentials in the workspace's ignored local environment and out of Docker configuration. Use a DB address reachable from the container.

GitHub repository is [BANOTH-AKHIL-111/AURA-](https://github.com/BANOTH-AKHIL-111/AURA-). The image target is `ghcr.io/banoth-akhil-111/aura-plus`. Azure production deployment and stable website status are tracked in [deployment](docs/DEPLOYMENT.md) and [CI/CD verification](docs/CI_CD_VERIFICATION.md). See [known limitations](docs/KNOWN_LIMITATIONS.md) and the [code walkthrough](docs/CODE_WALKTHROUGH.md).

## Documentation

Start with the [consolidated system design](SOLUTION_DESIGN.md), [presentation notes](docs/16_DESIGN_PRESENTATION.md), or [Phase 2 project instructions](AGENTS.md).

| Design area | Documents |
|---|---|
| Problem and scope | [Problem analysis](docs/01_PROBLEM_ANALYSIS.md), [requirements](docs/02_REQUIREMENTS.md), [assumptions](docs/03_ASSUMPTIONS.md) |
| Design decisions | [Technology stack](docs/04_TECH_STACK.md), [approach](docs/05_APPROACH.md), [architecture](docs/06_ARCHITECTURE.md) |
| Technical contracts | [AI](docs/07_AI_DESIGN.md), [database](docs/08_DATABASE_DESIGN.md), [API](docs/09_API_DESIGN.md), [frontend](docs/10_FRONTEND_DESIGN.md) |
| Data and delivery | [Dataset findings](docs/11_DATASET_DESIGN.md), [testing and evaluation](docs/12_TEST_AND_EVALUATION_PLAN.md), [security](docs/13_SECURITY_AND_PRIVACY.md), [deployment](docs/14_DEPLOYMENT_DESIGN.md), [implementation plan](docs/15_IMPLEMENTATION_PLAN.md) |
