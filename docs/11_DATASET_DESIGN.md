# Historical dataset design

## Verified local inventory

`dataset/train.parquet` was opened read-only with PyArrow. The local file is 2,080,948 bytes, SHA-256 `246AAA4266E9EBBD027E2352254871C9FAD4143895A28BA351D3A14D2860F3C1`. It has one row group, **745 records**, and **745 distinct record IDs**. All 745 are `incident` records with source status `closed`. These labels establish source state and require an explicit mapping before retrieval. The dataset directory contains only this file. `dataset/processed/` and the proposed synthetic expansion are pending.

Published source is **Synthetic IT Support Tickets**, **Alexander Meau**, `ameau01/synthetic-it-support-tickets`, under **MIT**. Retain the source attribution and MIT notice with any redistributed copy or substantial portion. The published card describes additional redaction sidecars and a user directory. The local inventory contains only the Parquet file, and its exact upstream revision was not established in Phase 1. Preserve the local hash as provenance. [Hugging Face dataset card and attribution](https://huggingface.co/datasets/ameau01/synthetic-it-support-tickets) · [upstream file listing](https://huggingface.co/datasets/ameau01/synthetic-it-support-tickets/tree/main).

| Physical field | Inspected shape and population |
|---|---|
| `record_id`, `record_type`, `status` | Strings, each present on all 745 |
| `ticket` | Struct with string `submitted_at`, `submitted_title`, `submitted_description`, `priority`, `sla_plan`, all populated |
| `ticket.environment` | Struct with string `os` (564 populated), `platform`, `region`, `user_group` (745 each) |
| `ticket.applications` | List of strings, 727 nonempty |
| `correspondence` | List of structs `turn_id` int64, `role`, `event_type`, `message`, `timestamp` strings. 745 nonempty lists, 2,229 entries. |
| `diagnostics` | Struct with string `coverage` and `summary`, string list `observed_errors` (733 nonempty), list `steps` (745 nonempty, 2,235 entries) |
| `diagnostics.steps` | Step struct with strings `step_id, playbook_step_id, action, expected_result, observed_result, result_status, performed_by, evidence`. Evidence populated in 2,233 entries. |
| `root_cause` | String, 745 nonempty |
| `resolution.steps` | List of strings inside resolution struct, 745 nonempty |

Explicit source columns for taxonomy, impact, urgency, affected user count, assignment group, separate log streams and resolved timestamp are absent. A user group is not support ownership. Diagnostics and correspondence can contain sensitive-looking synthetic identifiers and post-intake facts. Redact and preserve temporal boundaries.

## Standardized historical dictionary

Types describe proposed storage. Source means an observed source value mapped through a documented normalizer. Derived covers review or deterministic transformation. Generated fields are allowed only within declared synthetic records. Runtime fields are generated at ingestion or inference. Unknowns become null, except required identity/status/provenance fields which must pass validation to enter the KB.

| Standardized field | Type | Mapping and provenance |
|---|---|---|
| ticket_id | text | Derived stable namespaced ID from source `record_id` or unique synthetic generator ID |
| ticket_type | text | Source `record_type` or generated incident type |
| title, description | text | Source `ticket.submitted_title`, `ticket.submitted_description` or generated intake |
| category, subcategory | text nullable | Derived reviewed taxonomy labels or generated labels independently reviewed for evaluation |
| priority | text nullable | Normalize source `ticket.priority` with explicit dictionary and provenance, or derive from available generated impact/urgency. Retain raw source priority in provenance. |
| impact, urgency | text nullable | Generated facts or independently evidenced labels, leave absent source values null |
| affected_users | integer nullable | Generated explicit data or documented source intake extraction |
| application | text nullable | Derived canonical application for filtering from `ticket.applications`. Keep original list in provenance and use documented handling for multiple apps. |
| environment | text nullable | Derived filter label from normalized source environment or generated environment. Retain redacted structured components in provenance. |
| assignment_group | text nullable | Generated or explicitly documented assignment, leave unavailable source null |
| symptoms | text[] nullable | Derived only from visible intake facts, or generated intake observations |
| correspondence, diagnostics | jsonb nullable | Source nested content with redaction or clearly generated content |
| network_logs, system_logs, application_logs, hardware_logs | jsonb nullable | Explicit logs only, if supplied by source or generator. Diagnostics alone do not imply raw logs. |
| root_cause | text nullable | Source `root_cause` or clearly generated |
| resolution_steps | text[] nullable | Source `resolution.steps` or clearly generated |
| status | text | Map source `closed` to historical `resolved` only after confirming usable resolution and source semantics. Retain raw state. |
| created_at, resolved_at | timestamptz nullable | Parse source submitted_at with timezone validation. For resolved_at require a source-confirmed resolution event and documented extraction, or explicit generated value. Leave unavailable values null. |
| resolution_time_minutes | numeric nullable | Derived difference from valid paired timestamps, unavailable otherwise |
| data_source, label_source | text | Source/revision and licence or generator manifest. Label origin indicates source, reviewed inference or generated, with field-level detail in provenance. |
| scenario_group_id | text | Derived for source or assigned from generator scenario family before splitting |
| is_synthetic | boolean | Source/card provenance, true for both the original synthetic dataset and generated additions |
| retrieval_text | text | Derived versioned redacted intake representation shared with runtime |
| embedding | vector(768) | Runtime ingestion output, dimension pending model verification. Keep null until real compatible embedding exists. |
| provenance | jsonb | File hash, source record ID, synthetic manifest, original label/field mappings and normalization version |

## Enhancement, leakage controls and outputs

Plan approximately 1,200 additional synthetic cases, balanced enough to cover the 12 categories in the [taxonomy](07_AI_DESIGN.md). Include mouse, keyboard, USB, printer, VPN authentication, DNS, Wi-Fi, application crash, Windows update, account lockout, database connection, server outage, storage failure and email delivery. Vary environment, severity and phrasing, and label scenario variants before generating. Include both clear and ambiguous cases, review coverage and label quality, and reject fabricated logs for existing source incidents. Generated fixtures can include explicitly synthetic diagnostics where needed.

Flatten with Pandas and PyArrow, validate field types, deduplicate by ID, normalized content and near-duplicate review, and redact before preparing any Gemini payload. Normalize taxonomy and priority with reviewer provenance. Keep post-intake correspondence, findings and resolutions separate from primary retrieval text. Split grouped records into proposed 80% KB and 20% held-out evaluation with seeded, stratified allocation where coverage permits. Persist group and split manifest and assert disjoint groups, content hashes and near-duplicates. Draft example selections during curation and materialize the prompt library only from vetted KB groups after splitting. Use a separate calibration protocol within KB allocation for threshold experiments.

Proposed Phase 2 outputs under `dataset/processed/` are normalized KB and held-out Parquet files, split/provenance manifest, taxonomy and few-shot ID manifest. Keep held-out files out of runtime ingest, deployed images and inference prompts. Verify real embedding dimensions, versioned representation and ingestion coverage before storing eligible historical vectors. Original dataset remains preserved.

```mermaid
flowchart LR
  A["Original dataset/train.parquet and planned synthetic records"] --> B["Pandas and PyArrow flatten and validate"]
  B --> C["Deduplicate, redact, normalize taxonomy and priority"]
  C --> D["Extract historical evidence and group scenarios"]
  D --> E["Versioned grouped 80 / 20 split"]
  E -->|KB only| F["Review few-shot examples and build intake-only text"]
  E -->|Held out| G["Evaluation records and independent judgments"]
  F --> H["Gemini Embedding API"]
  H --> I["Write KB rows and vectors to Supabase pgvector"]
```
