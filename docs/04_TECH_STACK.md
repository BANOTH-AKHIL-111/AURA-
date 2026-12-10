# Technology stack

The stack below is selected. Exact versions, capabilities and access are Phase 2 checks.

| Layer | Technology | Selection reason and trade-off |
|---|---|---|
| UI | React | Reusable intake, review and evidence components |
| UI language | JavaScript | Familiar and quick to coordinate. Document API contracts and validate runtime shapes to offset lack of static typing. |
| UI build | Vite | Fast iteration and a static production bundle |
| Styling | Tailwind CSS | Consistent layouts and states with low setup overhead |
| Charts | Recharts | React-native composition for distributions and MTTR with accessible text summaries |
| Backend | Python | Keeps data preparation, inference orchestration and rules in one language |
| HTTP | FastAPI | Typed contracts and OpenAPI with minimal scaffolding |
| Validation | Pydantic | Shared validation for HTTP payloads and structured Gemini results |
| ASGI server | Uvicorn | Runs FastAPI and serves the single-container entry point |
| Preprocessing | Pandas | Practical normalization and validation of a small corpus |
| Parquet | PyArrow | Reads nested structs and Parquet metadata directly |
| Generation provider and family | Google Gemini API, Gemini Flash | Hosted structured generation and fast iteration, with availability, latency, quota and cost dependencies |
| Python SDK | google-genai | One provider SDK for classification, embeddings and resolution generation |
| Classification | LLM with historical few-shot prompting | Contextual labels and reasons with no training corpus required. Examples still need independent curation. |
| Embedding | Gemini Embedding API, proposed 768 dimensions | Semantic text retrieval with a common provider. Model, dimensionality and compatible query/document configuration require verification. |
| Database and vectors | Supabase PostgreSQL and pgvector | Relational history, audit, filters and vector retrieval in one database |
| Metric and search | Cosine similarity, exact search, direct Top-5, threshold 0.85 | Transparent rank and evidence routing. Revisit HNSW if exact search misses a measured target. |
| Resolution | Gemini and RAG | Structured guidance linked to qualifying cases, with mandatory review where required |
| Orchestration and rules | Custom Python workflow and deterministic Python rules | Explicit ordering, priority, branching and validation. The team maintains the orchestration. |
| Tests and API docs | Pytest, HTTPX, Swagger/OpenAPI | Automated contract checks and inspectable planned interfaces |
| Logging and config | Python Logging, environment variables | Structured diagnostics and environment-specific configuration |
| Source | Git, GitHub | Shared repository, feature branches and review |
| CI/CD | GitHub Actions | One path from checks through verified deployment |
| Image and registry | Docker, GHCR | Build once, smoke test and publish an immutable image |
| Hosting | Azure Container Apps | Managed HTTPS ingress and revision-based deployment |
| Auth for deploy | GitHub OIDC and Azure RBAC | Short-lived Azure credentials and scoped deployment permissions |
| Runtime secrets and monitoring | Azure Container Apps Secrets, Azure Log Stream | Server-side secret injection and revision troubleshooting |
| Workstation | VS Code, Codex, Windows 11 | Team workspace and coding assistance within the approved architecture |

React/Vite fits a client-rendered desk with same-origin APIs. A server-rendered framework adds deployment complexity for limited demo benefit. FastAPI reduces contract scaffolding compared with a minimal Flask setup. An independent vector service adds provisioning and synchronization for a small corpus. Exact search avoids approximate recall trade-offs at this scale. Keyword search is useful for exact error codes and optional fallback. A managed orchestration framework adds abstraction for a short deterministic workflow. A conventional model would require labelled training data and would still need separate retrieval and recommendation logic.

Check the team's Gemini access before choosing exact IDs or recording quota or price. See [model discovery](https://ai.google.dev/api/models), [structured output](https://ai.google.dev/gemini-api/docs/structured-output), and [embedding configuration](https://ai.google.dev/gemini-api/docs/embeddings).
