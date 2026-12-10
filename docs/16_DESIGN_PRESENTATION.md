# Design presentation

## Opening

AURA+ helps IT support analysts classify incidents, find relevant historical cases and choose a next diagnostic step. It shows the evidence behind grounded recommendations and flags weak or conflicting cases for review. Analysts confirm any actual resolution. We chose this use case because repeated triage and lookup are visible sources of delay, and the design can be demonstrated with synthetic records, a small corpus and hosted AI.

## Demo narrative

1. Submit a USB mouse incident. Show that FastAPI validates and persists the original before inference.
2. Show Gemini Flash returning a structured category and confidence using reviewed KB examples. Explain the impact/urgency priority matrix and treatment of missing information.
3. Show the Gemini embedding and direct pgvector Top-5. Explain why 0.85 is inclusive, why confidence and similarity are separate, and why qualifying cases still need consistent supporting evidence.
4. Walk a grounded evidence card from source ID to excerpt, historical resolution and proposed diagnostic observation. Walk a weak case and a contradictory case using the [worked fixtures](12_TEST_AND_EVALUATION_PLAN.md).
5. Record an analyst decision, demonstrate the review queue and confirm a resolution only after verification. Show the separate recommendation and closure timestamps when explaining MTTR.
6. End with the React/Recharts dashboard, requirements coverage, planned evaluation, and the deploy pipeline from authorized main to a verified Azure revision.

## Why these technologies

React, Vite and Tailwind support fast iteration on a shared UI. FastAPI and Pydantic make HTTP and model contracts explicit. Gemini Flash plus historical few-shot examples provides contextual classification with a small labelled example set. A custom Python flow keeps business decisions inspectable. Supabase PostgreSQL and pgvector keep transactions, historical evidence, Top-5 search and audit in one store. One tested Docker image in GHCR lends itself to repeatable Azure Container Apps releases.

| Evaluator question | Suggested answer |
|---|---|
| How is this different from a chat assistant? | It retrieves historical evidence and persists a trace from candidate scores through recommendation and analyst decision. Weak evidence produces cautious assistance or clarification with review. |
| Why not train a classifier? | The single-day build benefits from structured prompting and curated examples. Independent labels are still necessary for evaluation. |
| What happens at exactly 0.85? | The case qualifies for evidence checks. Grounded generation also requires usable and consistent evidence. |
| How do you detect duplicates? | Rank resolved cases semantically by intake text and show relevant candidates. An analyst can assess whether two incidents are duplicates. |
| Can you guarantee correctness? | We validate source IDs, excerpts and supported steps and send conflicts to review. Analysts verify technical applicability and authorize actions. |
| How do you protect data? | Validate input, redact before external AI, enforce backend scope and RLS, use Azure secrets, and omit raw prompts from logs. |
| What if services fail? | Keep saved tickets available for manual work when Supabase is reachable. Record an evidence-only or review outcome for provider failures and report failed persistence explicitly. |
| How do you know it reduces MTTR? | Compare controlled matching manual and assisted scenarios using confirmed restoration and disclose counts, exclusions and uncertainty. Phase 1 contains a protocol. |
| How do you manage model and threshold risk? | Verify model IDs and compatibility with the team’s access, then calibrate thresholds on grouped data and evaluate on the held-out set. |
| What trade-offs remain? | Hosted calls add latency, quota, cost and availability dependencies. Synthetic data can be easier than real traffic, and a small team must prioritize reviewable coverage. |

## Positioning for judges

Show the requirements-to-tests trail for design thinking, a verified end-to-end flow for code quality when implemented, named workstream responsibilities for ownership, explicit grounding and evaluation for AI fluency, and measured failures and adaptations for learning agility. Explain assumptions about English, synthetic data, human closure and cloud access. Review the [full design](../SOLUTION_DESIGN.md) and [milestones](15_IMPLEMENTATION_PLAN.md) before presenting.
