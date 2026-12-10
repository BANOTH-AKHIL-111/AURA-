# Problem analysis

Enterprise support teams receive tickets for access, application, endpoint, and infrastructure faults. Analysts spend time interpreting inconsistent descriptions, assigning priority and ownership, looking for known incidents, and deciding whether previous fixes apply. Repeated triage and inconsistent handoffs delay restoration and make decisions difficult to explain.

**AURA+** is the Intelligent IT Ticket Analysis and Resolution Assistant for the HCLTech AI Engineer campus placement hackathon. Requesters describe incidents in natural language. Support analysts triage, inspect evidence, correct decisions, and confirm resolutions. Team leads review backlog, review rates, and time to resolution.

| Business objective | Expected benefit | How to evaluate |
|---|---|---|
| Standardize triage | More consistent labels and priority | Compare with independently reviewed labels |
| Reuse historical troubleshooting | Less time searching and clearer next steps | Assess Top-5 relevance and analyst usefulness |
| Expose uncertain cases | Earlier clarification or escalation | Test mandatory review triggers and false strong matches |
| Preserve decision history | Analysts can reconstruct what informed a recommendation | Follow a ticket through evidence, feedback, and audit |
| Measure handling outcomes | Compare actual time to resolution across methods | Controlled matched scenarios and confirmed resolution timestamps |

The use case gives judges a visible end-to-end outcome, exercises classification and retrieval together, and fits a single-day modular build with synthetic data and hosted models. Benefits are hypotheses for [evaluation](12_TEST_AND_EVALUATION_PLAN.md).

**Scope.** English ticket intake, classification, priority, duplicate candidates, recommendations, human review, feedback, search, and analytics. Analysts own restoration and closure. Live ITSM integration, autonomous remediation, and model training are outside scope. Follow [functional requirements](02_REQUIREMENTS.md) and the [implementation plan](15_IMPLEMENTATION_PLAN.md).
