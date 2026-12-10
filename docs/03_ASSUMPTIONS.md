# Assumptions

These are planning assumptions, subject to team validation.

| ID | Assumption | Reason | Risk if incorrect | Alternative | Validation |
|---|---|---|---|---|---|
| A01 | Analysts are primary operators | They control triage and closure | Wrong workflow emphasis | Adapt to service-desk lead workflow | Walk intake-to-close with an analyst or proxy |
| A02 | Requesters can describe issues in free text | Fits common incident intake | Sparse or inconsistent inputs | Guided incident templates | Review representative submissions |
| A03 | English is the initial supported language | Keeps taxonomy and review manageable | Other-language queries perform poorly | Route multilingual cases to analysts | Evaluate sample language coverage |
| A04 | Historical resolved incidents offer reusable knowledge | Enables evidence-backed assistance | Weak or outdated advice | Curate a smaller quality-checked knowledge base | Sample resolved records across categories |
| A05 | Consistent category taxonomy is feasible | Supports grouping and metrics | Label disagreement | Tighten definitions or merge overlapping labels | Compare independent reviewer labels |
| A06 | Synthetic or de-identified data is permitted | Enables a safe demo | Organizer or policy disallows use | Use approved fixture data or governed review | Confirm rules, source license and data policy |
| A07 | Semantic similarity surfaces useful evidence | Captures varied incident wording | Strong-looking irrelevant hits | Improve intake representation or curation | Reviewer relevance judgments |
| A08 | Similarity can span different root causes | Symptoms often overlap | Overconfident advice | Require context checks and route conflicts | Test symptom-matched conflicts |
| A09 | Gemini and Supabase are reachable | Required hosted services | AI or persistence unavailable | Manual review if DB works, clearly labelled rehearsed examples for presentation | Verify permissions, models and dependencies in Phase 2 |
| A10 | Concurrency starts low | Initial hackathon workload | Timeouts and duplicate attempts | Admission limits and durable worker if needed | Load and concurrent-write smoke tests |
| A11 | Analysts own final decisions | Accountability for incident changes | Unclear closure authority | Restrict closure to named reviewers | Role and lifecycle walkthrough |
| A12 | Weak matches need mandatory review | Weak evidence raises uncertainty | Review backlog | Prioritize queue by priority and age | Exercise both threshold paths |
| A13 | Feedback can be retained | Enables quality assessment | Retention constraints | Keep aggregate and redacted feedback | Confirm policy and test access/retention |
| A14 | Automatic model retraining is outside scope | Hosted inference meets the demo design | Drift remains unaddressed | Review prompts, labels and curated evidence | Confirm scope and document drift signals |
| A15 | Production ITSM integration is outside scope | Avoids credentials and integration overhead | Demo omits live routing | Design an adapter in a future phase | Confirm scope with team |
| A16 | Controlled MTTR comparison is feasible | Useful business outcome | Sample too small or incomparable | Display observed counts and leave improvement unavailable | Pilot matched scenarios |
| A17 | 0.85 may need calibration | Similarity depends on data and model | High false matches or poor coverage | Evaluate candidates on calibration groups | Report threshold sensitivity before any change |
| A18 | Public deployment depends on permissions and rules | Azure, GitHub and organizer constraints vary | No approved public demo URL | Present controlled local demo and deployment design | Verify policy, quota, Malaysia West and identities in Phase 2 |
