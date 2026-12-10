# Supabase PostgreSQL design

Proposed design. Use a private `aura` schema and direct SQL over TLS from FastAPI through a bounded pool. Test Azure connectivity and choose a supported direct or Supavisor connection mode. Use separate runtime and migration roles. See the [dataset dictionary](11_DATASET_DESIGN.md) for all historical columns and sources.

| Table | Columns and types | Integrity and access |
|---|---|---|
| historical_tickets | `ticket_id text PK`, normalized intake, labels, diagnostics and resolution, `vector(768)` embedding, `kb_version text`, `embedding_config_id text`, provenance and UTC source timestamps | Version 1 uses one active snapshot and stable IDs. Restrict deletion when cited. Embedding/search eligibility requires matching active representation, resolved status, and usable intake. Few-shot examples use vetted KB IDs only. |
| tickets | `id uuid PK`, `owner_id uuid`, original validated intake `jsonb`, typed `title,description,application,environment,assignment_group text`, `impact,urgency text`, `affected_users int`, `status,handling_method text`, current effective `category,subcategory,priority text`, `version bigint`, optional `comparison_group_id text`, `created_at,updated_at,recommendation_at,resolved_at timestamptz`, `resolution_summary text`, `resolved_by uuid` | Owners and actors reference identity. Original snapshot immutable to runtime operations. Creation idempotency key and payload digest unique per actor and action. Status and impact/urgency/priority enums or checks. Resolution fields set together only for resolved status. Enforce resolved time ≥ creation and completed handling method. |
| ticket_analyses | `id uuid PK`, `ticket_id uuid FK`, `attempt_no int`, `request_key,request_digest text`, `input_ticket_version bigint`, `state text`, `lease_until timestamptz`, model/prompt/embedding/KB versions, `classification jsonb`, `effective_priority text`, `confidence double precision`, `threshold double precision`, `retrieval_status text`, `source_type text`, `recommendation jsonb`, `review_required boolean`, `review_status text`, `reason_codes text[]`, `started_at,finished_at,recommended_at timestamptz`, `stage_durations_ms jsonb` | Unique attempt number and request key per ticket. Partial unique index for one running attempt per ticket. Confidence [0,1]. Completed source + recommendation + time agree. Preserve attempt history. |
| retrieved_evidence | `analysis_id uuid FK`, `historical_ticket_id text FK`, `rank smallint`, `cosine_similarity double precision`, `qualifies boolean`, `cited boolean`, `excerpt, supporting_reason text`, `evidence_snapshot jsonb` | PK (analysis_id,rank), unique (analysis_id,historical_ticket_id), rank 1–5, cosine [-1,1]. Qualifying flag derived from the attempt's stored threshold. Snapshot captures redacted source text/diagnostics, source identity and resolution for reproducibility. Cited evidence must qualify. |
| analyst_feedback | `id uuid PK`, `ticket_id uuid FK`, `analysis_id uuid nullable`, `analyst_id uuid`, `rating text nullable`, `comment text`, `corrected_category,corrected_subcategory,corrected_impact,corrected_urgency,corrected_priority text`, `review_outcome text`, `created_at timestamptz` | Optional analysis FK includes ticket ID or equivalent consistency constraint. Rating enum useful/incorrect/unresolved. At least one meaningful action. Retain original prediction. |
| audit_logs | `id bigint identity PK`, `ticket_id uuid FK`, optional `analysis_id uuid`, `actor_id uuid nullable`, `actor_type,event_type,request_id text`, `details jsonb`, `created_at timestamptz` | Append only under runtime grants. Record state transitions, review, corrections, resolutions and AI attempt outcomes. Include changed fields and bounded reason codes. |
| analyst_profiles | Conditional `user_id uuid PK`, `role,assignment_group text`, `active boolean` | Add only if managed auth claims are insufficient for group scope or revocation. MVP proposal uses verified, server-managed role/group claims. |
| evaluation_runs | `id uuid PK`, `evaluated_at timestamptz`, `protocol_version,kb_version,config_id text`, `summary jsonb`, `status text` | Proposed read-only aggregate result store for recorded evaluation runs with no raw held-out payloads. Evaluation utility writes only vetted aggregate results under its own role. |

Actors can reference Supabase Auth user IDs while preserving durable audit identifiers under a documented identity-retention policy. Store all operational timestamps with timezone and display UTC or localized time in the UI. Shared enum values are in [API design](09_API_DESIGN.md).

```mermaid
erDiagram
  TICKETS ||--o{ TICKET_ANALYSES : has
  TICKET_ANALYSES ||--o{ RETRIEVED_EVIDENCE : returns
  HISTORICAL_TICKETS ||--o{ RETRIEVED_EVIDENCE : supplies
  TICKETS ||--o{ ANALYST_FEEDBACK : receives
  TICKET_ANALYSES o|--o{ ANALYST_FEEDBACK : concerns
  TICKETS ||--o{ AUDIT_LOGS : records
  TICKET_ANALYSES o|--o{ AUDIT_LOGS : relates_to
```

`evaluation_runs` is independent. A conditional `analyst_profiles` table links to Supabase Auth identity. Audit or feedback actor resolution remains policy-controlled.

## Search and indexes

Use exact pgvector cosine ordering with `ORDER BY embedding <=> query_vector, ticket_id` and limit five on eligible resolved rows with the active representation. Similarity is `1 - (embedding <=> query_vector)`. Compare full precision with 0.85. If using a nondefault extension schema, qualify operators through a fixed safe search path. Validate dimensions, finiteness and nonzero norm. Initially benchmark exact search and add HNSW with cosine operator class only after testing recall against exact results and meeting a documented performance need. [pgvector](https://github.com/pgvector/pgvector) · [Supabase vector indexes](https://supabase.com/docs/guides/ai/vector-indexes).

Start with indexes on ticket owner/created time, group/status/created time, status/resolved time and analysis ticket/attempt number. Index foreign keys used for joins and audit ticket/time. Use searchable normalized text and add GIN full-text indexes if measured filters warrant them. Apply typed filters, pagination and stable tie-breaks. Measure query plans before adding indexes.

## RLS, access and concurrency

Remove Data API exposure for `aura` and revoke public/browser table and function grants. Enable RLS as defense in depth. Use a non-owner, no-BYPASSRLS runtime role and distinct migration/evaluation privileges. Set validated actor ID and scope transaction-locally through the trusted backend for policies on tickets and dependent rows. Use owner/group predicates and both USING and WITH CHECK on writes, including SELECT coverage for UPDATE. Grant KB reads only to authenticated backend contexts authorized for the requested operation. Grant audit insertion only to the runtime write path and no runtime update/delete on audit rows. Keep privileged functions out of exposed schemas. Integration tests must prove isolation and reset of transaction-local identity under pooling. [Supabase data security](https://supabase.com/docs/guides/database/secure-data).

Create and audit atomically. Claim an analysis in a short transaction using the ticket version, one active lease and a request key, then release the transaction for inference. Finalize analysis, evidence and audit together with compare-and-set against the captured version and lease. After expiry, mark the attempt failed before allowing another key to start. Stale results can never overwrite current ticket state. Feedback stores an append-only action and any approved ticket correction in one transaction. Status, review and resolution writes lock or version-check the ticket and commit with audit. Apply a shared backend idempotency record keyed by actor/route/key, or equivalent per-operation constraints, for every write replay. Read timestamps and aggregates under one explicit reporting scope.
