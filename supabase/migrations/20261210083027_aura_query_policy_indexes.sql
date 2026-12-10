CREATE INDEX feedback_ticket_analysis ON aura.analyst_feedback(ticket_id,analysis_id);
CREATE INDEX evidence_historical_ticket ON aura.retrieved_evidence(historical_ticket_id);
CREATE INDEX tickets_used_attempt ON aura.tickets(id,used_analysis_id) WHERE used_analysis_id IS NOT NULL;

ALTER POLICY ticket_select ON aura.tickets USING (
  owner_id = (SELECT aura.actor()) OR
  ((SELECT aura.analyst()) AND assignment_group = (SELECT current_setting('aura.group', true)))
);
ALTER POLICY ticket_update ON aura.tickets USING (
  owner_id = (SELECT aura.actor()) OR
  ((SELECT aura.analyst()) AND assignment_group = (SELECT current_setting('aura.group', true)))
) WITH CHECK (
  owner_id = (SELECT aura.actor()) OR
  ((SELECT aura.analyst()) AND assignment_group = (SELECT current_setting('aura.group', true)))
);
