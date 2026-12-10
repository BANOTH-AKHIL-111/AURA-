# Frontend design

## Current workspace

The sidebar has four destinations: Dashboard, Create Ticket, Tickets, and Human Review. The dashboard shows four live counts, distributions, MTTR, historical coverage, and recent tickets. Creation uses a description-only form and opens the dedicated ticket detail while analysis runs.

The ticket detail shows classification, ordered recommendations, traceable evidence, and analyst actions. Evidence and technical information expand on demand. Accepting a recommendation records feedback and, when required, a review rationale. Resolution requires a separate confirmation and an explicit handling method. The review queue uses the latest completed pending analysis and shows its predicted category, highest match, and first tentative step when available.

Ticket list and dashboard responses include a bounded `issue_excerpt`. The analyst review list also includes an optional `review_summary` with the category, reason codes, highest similarity, and tentative step. Existing list filters, pagination, authorization, and writes are retained.

## Phase 1 proposal

The original layout proposal is retained below for reference. The current workflow is described above. The existing contracts are in [REST API design](09_API_DESIGN.md).

| Page | Main view and actions | Data and states |
|---|---|---|
| Overview · `/` | Total, open, resolved, pending review and critical counts. Category and priority distributions, recent tickets, strong historical match coverage, and manual/AI-assisted MTTR. Open ticket links and scoped search filters. | Overview GET and analyst-only MTTR GET. Load panels independently. Show zero counts, unavailable denominators as “No measured data,” and partial fetch errors with retry. |
| Create ticket · `/tickets/new` | Title, description, application, environment, impact, urgency, affected users and optional diagnostic logs. “Submit and analyze” persists first. A manual path can save a ticket without requesting AI. | Inline validation and size limits. Disable duplicate submits, retain draft on validation failure, show saved ticket ID if analysis fails, offer retry where allowed. |
| Ticket analysis · `/tickets/:id` | Original problem and ID, effective vs predicted triage, confidence estimate and reason, missing info, recommendation paths, source type and review state. Evidence cards show rank, historical ID, score against 0.85, excerpt, root cause, resolution and relevance reason. Analysts rate, correct, request clarification, escalate and confirm resolution. | Ticket and analysis GETs. Pending, degraded, empty, grounded, tentative and evidence-only states have distinct text. Candidate relevance and citation use receive separate labels. |
| Knowledge base · `/knowledge` | Search and filter by category, subcategory, priority, application, status, dates, assignment group and environment where populated. Expand authorized redacted logs, root cause and resolution. | Historical list/detail. Preserve filters in URL, support pagination, use an explicit unknown value display, show empty results or retry. |
| Human review · `/review` | Work queue for weak similarity, uncertain classification, conflicts, missing facts, provider failure and pending decisions. Show reasons, severity and age. Open detail, record corrections/rating, request clarification or escalate, acknowledge review before resolution. | Ticket list with `review_required=true` and ticket/analysis detail. Clarification and escalation lists also use the corresponding status filters. Refresh on 409, preserve unsent rationale, require resolution confirmation and handling method. |
| Analytics and evaluation · `/analytics` | Category/subcategory/priority evaluation, Top-5 quality, groundedness and citation validity, usefulness, review rate, feedback distribution, and MTTR with counts and limitations. | Analytics and evaluation GETs. Present recorded run version and actual measurements, show “Not Executed” or unavailable for empty data. |

Reusable components include navigation, form field with errors, filter controls, status badges, ticket rows, evidence cards, analyst action form, metric cards, chart with text summary, and error/empty/skeleton states. Use semantic controls and landmark regions, focus error summaries, announce loading and save outcomes, and show score/branch text alongside color. On mobile stack intake and evidence cards vertically and keep row actions reachable via keyboard. Render user and historical content as text. Requesters can track their own tickets and see status and permitted recommendation summaries. Restricted historical evidence, feedback and lifecycle actions belong to authorized analysts.
