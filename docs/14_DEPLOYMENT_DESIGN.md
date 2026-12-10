# Deployment and operations

Approved path is VS Code → Git → GitHub → GitHub Actions → tests → Docker build → container smoke test → GHCR → automatic Azure Container Apps revision → stable HTTPS. Candidate infrastructure is **Azure for Students**, resource group **hcl-fde-rg**, environment **hcl-fde-env**, region **Malaysia West**. Verify registration, offer eligibility, quotas, regional resource support and organizer approval in Phase 2.

```mermaid
flowchart LR
  A["VS Code and Git"] --> B["GitHub PR and authorized main merge"]
  B --> C["GitHub Actions · build and Pytest / HTTPX"]
  C --> D["Docker · build image and smoke test"]
  D -->|Authorized main only| E["GHCR · publish commit tag and record digest"]
  E --> F["GitHub Actions authenticates to Azure with OIDC"]
  F --> G["Azure Container Apps · deploy same digest"]
  G --> H["Verify revision, HTTPS health, readiness and smoke flow"]
  H -->|Healthy| I["Stable HTTPS site"]
  H -->|Failed| J["Preserve or restore healthy revision and inspect logs"]
```

## Image and workflow

Use a Node build stage with locked dependencies to compile the Vite frontend and a Python runtime stage with pinned backend libraries. Copy only compiled UI and runtime files. FastAPI serves assets and SPA fallback for UI routes, with API, health and readiness taking precedence. Run as non-root where practical. Bind Uvicorn to the configured ingress target port, proposed 8000. Keep datasets, local secret files, caches and development artifacts out of the image and build context.

PR checks run frontend build, deterministic backend tests and image smoke using mocks or isolated test configuration. On authorized pushes to main, repeat required checks, publish the same tested image with a commit tag and digest, and deploy the digest. Grant job-scoped `contents: read` and `packages: write` only where needed. Scope `id-token: write` to deploy job. Pin third-party actions to reviewed commit SHAs. Gate on protected main and deployment environment restrictions. Serialize deployments and prevent stale runs from overwriting newer revisions.

An authorized maintainer bootstraps Azure, federated credentials and registry access. Match the exact GitHub OIDC subject for the selected branch or protected environment, including immutable repository IDs where applicable. Azure RBAC should cover only the container app and resources needed for the release. No standing Azure client secret is part of the selected path. CI uses repository package permissions for publishing. For private GHCR configure Azure's independent pull identity/credential with package read access in the approved secret store. Public GHCR is possible with team approval after image content review. Preserve existing Azure app secrets and update only intended image/revision settings on deployment. [GitHub OIDC for Azure](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-azure) · [GHCR](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) · [Azure Container Apps deployment](https://learn.microsoft.com/en-us/azure/container-apps/github-actions).

## Environment variables

| Variable | Requirement and safe design value | Production source |
|---|---|---|
| SUPABASE_URL | Required for selected Supabase Auth, `https://example.invalid` | App configuration |
| SUPABASE_PUBLISHABLE_KEY | Conditional for Auth browser sign-in or backend API use, placeholder `<publishable-key>` | Public config for sign-in only |
| SUPABASE_SECRET_KEY | Optional only for approved server-side management operations. Normal DB operations use restricted SQL credentials. | Azure Secret reference if needed |
| DATABASE_URL | Proposed required TLS PostgreSQL connection for restricted runtime role, placeholder `<database-url>` | Azure Secret reference |
| GEMINI_API_KEY | Required for AI, placeholder `<gemini-api-key>` | Azure Secret reference |
| GEMINI_MODEL | Required before AI enablement, `<verified-flash-model-id>` | App configuration |
| EMBEDDING_MODEL | Required before AI enablement, `<verified-embedding-model-id>` | App configuration |
| EMBEDDING_DIMENSIONS | Proposed `768`, verify configuration | App configuration |
| RETRIEVAL_TOP_K | `5` | App configuration |
| SIMILARITY_THRESHOLD | `0.85` | App configuration |
| APP_ENV | `development`, `test` or `production` | App configuration |
| LOG_LEVEL | `INFO` proposed default | App configuration |
| PORT | `8000` proposed | App configuration and matching ingress |
| AUTH_AUDIENCE | Verified JWT audience for selected Auth integration | App configuration |

Local usage reads ignored `.env` files and a documented placeholder template in Phase 2. Production injects private values from secrets via runtime environment references. Keep private values out of GitHub, Docker build arguments and `VITE_` variables. [Azure secret management](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets).

## Health, monitoring and rollback

Configure startup/liveness with `/health` and readiness with `/ready`; verify HTTPS, HTML assets and authenticated synthetic smoke when credentials and policy allow. Inspect revision provisioning and verify digest before promoting. Keep known-good digest and revision. Prefer revision traffic controls if supported by chosen revision mode. Otherwise redeploy the last verified digest when needed. Keep database changes backward-compatible for rollback and document recovery of schema changes separately. Start with bounded replicas and connection pools, consider one warm replica for the demo subject to budget, and increase only after measuring concurrency and provider capacity. [Azure revision management](https://learn.microsoft.com/en-us/azure/container-apps/revisions-manage).

| Signal location | What to look for |
|---|---|
| Azure Console Log Stream | Python startup/shutdown and structured request ID, ticket ID, route, response status, duration, classification/embedding status, hit count, decision, source, review status, DB and provider outcomes |
| Azure System Log Stream | Image pull, ingress mismatch, startup/readiness failures and revision state |
| GitHub Actions | Failed tests, build digest, publish permission, OIDC exchange, Azure RBAC and verification |
| Supabase database/API logs | DB connectivity, grants, RLS and slow queries; correlate via timestamps and application request IDs |
| Gemini usage and quota dashboard | Throttling, request patterns and account quota; compare stage timings in safe application logs |

For a failed release, inspect CI outcome and revision events, distinguish image pull and port/health problems from runtime config and provider errors, keep or restore the healthy revision, then rerun checks after fixing the identified cause.
