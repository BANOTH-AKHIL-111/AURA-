# Phase 2 implementation plan

Planning is complete once the documentation checks pass. The following milestones are proposed for a single-day hackathon. No official time blocks or team identities were provided.

| Order | Milestone and dependencies | Owners and evidence of completion |
|---|---|---|
| 1 | Freeze API/DB payloads, errors, taxonomy, recommendation modes, lifecycle states and env configuration. Verify account access, model support and assigned roles. | All owners review contracts. Data/deploy checks Azure, GitHub and Supabase. AI verifies model compatibility when Phase 2 opens. |
| 2 | Establish dataset normalization, scenario grouping and minimal reviewed KB/evaluation slice. Approve a reproducible manifest and evidence panels. | Data/deploy and AI. Prove accepted schema, split integrity, dimensions and real retrieval fixtures. |
| 3 | Implement private persistence, audit, validation, ticket lifecycle and API endpoints. Mock AI stages while delivery proceeds in parallel. | Backend and data. Prove create, replay, review, resolve and scope isolation. |
| 4 | Add structured classification, impact/urgency rules, embedding, direct Top-5, evidence validation and review fallbacks. Integrate UI intake, analysis/evidence and review. | AI, backend and frontend. Demonstrate strong, weak and conflicting paths without using held-out records as evidence. |
| 5 | Integrate search, analyst feedback and analytics/MTTR. Execute the deterministic test suite and record actual quality observations. | Frontend and backend build views. Data/AI record test execution and metric denominators. |
| 6 | Containerize, test image, publish to GHCR, bootstrap authorized OIDC/Azure deployment and verify stable HTTPS and rollback. Rehearse complete flow and each person's explanation. | Data/deploy with team review. Use immutable artifact, verified auth and protected runtime secrets. |

Core delivery is persisted intake, auditable AI analysis and mandatory review, evidence, feedback, filters and actual resolution analytics. Start with a reviewed KB slice if full corpus preparation competes with integration. The approximately 1,200-ticket extension, richer regex or keyword fallback, and HNSW are staged work. HNSW requires performance evidence. The application can show unavailable evaluation or comparison values until measured.

## Collaboration

Use one shared GitHub repository in Phase 2. Name four workstreams by actual ownership: UI and charts, backend and rules, AI and retrieval, data/database/evaluation/deployment. Assign owners early and combine roles if the team is smaller. Before independent implementation, record agreed contracts in the design docs and share reviewed fixtures without sensitive data. Use feature branches, meaningful commits and review PRs against shared contracts. Merge in thin vertical slices, pair on DB/API/AI seams, and review direct scope changes with the team.

## Readiness gates and judging coverage

Pending items are dataset preparation and reviewed labels, account-specific Gemini compatibility/limits, authorization and connection setup, approved Azure region/offer, GHCR visibility, OIDC permissions, measured quality and comparable MTTR. Resolve upstream access at the start of Phase 2. If public deployment is blocked, rehearse the authorized local demo and report the deployment status.

| Judging area | Planned evidence |
|---|---|
| Problem-solving and design thinking | Trace stakeholder pain to requirements and human review gates |
| Working solution and code quality | Reproducible smoke test, API contract tests, integration walkthrough |
| Individual ownership | Each contributor explains their slice and its interface |
| AI fluency | Explain classification confidence, cosine score, RAG evidence and fallback using cases |
| Learning agility and communication | Show measured failure analysis, decisions, limitations and adaptation |

No official evaluation weightings are assumed.
