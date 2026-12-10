# System architecture

React and FastAPI ship as one Docker image on Azure Container Apps. FastAPI serves the static Vite build and same-origin REST APIs. Modules include request authorization, ticket lifecycle, classification, embeddings and retrieval, recommendation and validation, feedback, audit, and analytics. Data access goes through parameterized PostgreSQL repositories. Gemini adapters receive only bounded redacted content. Browser, Azure runtime, Supabase and Gemini are separate trust domains. The runtime workflow and ingestion have separate entry points and data scopes.

## 1. High-level architecture

```mermaid
flowchart LR
  Person["Requester or analyst"] --> UI["React · Vite · Tailwind · Recharts"]
  subgraph Azure["Azure Container Apps · one Docker image"]
    UI -->|Same-origin HTTPS API| API["FastAPI · Pydantic · Uvicorn"]
    API --> Work["Custom Python orchestration and rules"]
  end
  API -->|Read and write tickets, feedback, audit and analytics| DB[("Supabase PostgreSQL · pgvector")]
  Work -->|Read exact Top-5| DB
  Work -->|Redacted inference requests| G["Google Gemini Flash and Embedding API"]
  API -->|Verify identity and server-side roles| Auth["Supabase Auth · proposed"]
```

## 2. Runtime ticket processing

```mermaid
flowchart TD
  A["React intake"] --> B["FastAPI validates and writes original ticket to Supabase"]
  B --> C["Claim analysis attempt in PostgreSQL"]
  C --> D["Gemini Flash classification with KB few-shot examples"]
  D --> E["Pydantic validation and Python priority rules"]
  E --> F["Gemini query embedding"]
  F --> G["Read exact Top-5 resolved cases from pgvector"]
  G --> H{"Any individual score ≥ 0.85 and sufficient consistent evidence?"}
  H -->|Yes| I["Gemini grounded RAG"]
  H -->|No| J["Tentative Gemini diagnostics or clarification / escalation"]
  I --> K["Python and Pydantic validate evidence and review flags"]
  J --> K
  E -->|Classification unusable| L["Flag review and continue if retrieval is available"]
  L --> F
  F -->|Embedding failed| J
  K -->|Unsupported output| M["Evidence-only or clarification with mandatory review"]
  K -->|Valid| N["Write analysis, evidence and audit to Supabase"]
  M --> N
  N --> O["React reads results and review queue"]
  O --> P["Analyst decisions via FastAPI"]
  P --> Q["Write feedback, audit and confirmed resolution to PostgreSQL"]
  Q --> R["Read aggregates into Recharts"]
```

## 7. Frontend, backend and database interactions

```mermaid
flowchart LR
  Intake["React intake and search"] -->|POST ticket or GET lists| REST["FastAPI ticket and search modules"]
  Review["React analysis and review"] -->|Analyze, feedback, status or resolve| Workflow["FastAPI analysis and review modules"]
  Charts["React and Recharts"] -->|GET analytics and evidence| Reports["FastAPI read modules"]
  REST -->|Insert or read authorized rows| PG[("Supabase PostgreSQL")]
  Workflow -->|Read KB and commit analysis or analyst decisions| PG
  Reports -->|Read filtered rows and aggregates| PG
```

## 9. End-to-end request sequence

```mermaid
sequenceDiagram
  actor Analyst
  participant UI as React
  participant API as FastAPI and Python
  participant DB as Supabase PostgreSQL and pgvector
  participant G as Google Gemini API
  Analyst->>UI: Enter or review ticket
  UI->>API: POST /api/tickets
  API->>DB: Insert original ticket and audit event
  API-->>UI: 201 with ticket ID
  UI->>API: POST /api/tickets/{id}/analyze
  API->>DB: Read ticket and KB-only examples, claim attempt
  API->>G: Classify redacted intake
  G-->>API: Structured classification
  Note over API: Validate taxonomy and enforce priority
  API->>G: Embed versioned intake text
  G-->>API: Query vector
  API->>DB: Read resolved KB Top-5 by cosine distance
  DB-->>API: Ranked candidates
  alt Qualifying sufficient consistent evidence
    API->>G: Generate grounded steps and citations
    G-->>API: Structured grounded draft
  else Weak evidence and safe assistance is appropriate
    API->>G: Generate tentative guidance
    G-->>API: Structured tentative draft
  else Human decision needed
    Note over API: Record clarification or escalation
  end
  API->>DB: Finalize attempt and write evidence and audit atomically
  API-->>UI: Analysis with provenance and review state
  Analyst->>UI: Save feedback and later confirm resolution
  UI->>API: POST feedback and POST resolve as separate actions
  API->>DB: Write analyst actions and confirmed resolution time
  UI->>API: GET /api/analytics/mttr
  API->>DB: Read comparable confirmed-resolution aggregates
  API-->>UI: Counts and cohort MTTR for Recharts
```

Intake save and analysis are separate transactions. External calls occur outside database transactions. A request that loses its response can recover the current attempt from the API; analysts can still work on saved tickets after provider failure. See [API](09_API_DESIGN.md) for replay behavior and [database](08_DATABASE_DESIGN.md) for consistency constraints. Remaining diagrams are in [dataset](11_DATASET_DESIGN.md), [AI](07_AI_DESIGN.md), [database](08_DATABASE_DESIGN.md) and [deployment](14_DEPLOYMENT_DESIGN.md).
