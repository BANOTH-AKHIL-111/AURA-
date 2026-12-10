CREATE SCHEMA IF NOT EXISTS extensions;
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;
CREATE SCHEMA aura;
REVOKE ALL ON SCHEMA aura FROM PUBLIC;

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'aura_runtime') THEN
    CREATE ROLE aura_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
  END IF;
END $$;
GRANT USAGE ON SCHEMA aura, extensions TO aura_runtime;

CREATE TABLE aura.kb_imports (
  kb_version text NOT NULL,
  embedding_config text NOT NULL,
  manifest_hash text NOT NULL,
  expected_count integer NOT NULL CHECK (expected_count > 0),
  completed_at timestamptz,
  PRIMARY KEY (kb_version, embedding_config)
);

CREATE TABLE aura.historical_tickets (
  ticket_id text PRIMARY KEY,
  kb_version text NOT NULL,
  embedding_config text NOT NULL,
  title text NOT NULL,
  description text NOT NULL,
  category text,
  subcategory text,
  priority text CHECK (priority IN ('P1','P2','P3','P4')),
  application text,
  environment text,
  assignment_group text,
  status text NOT NULL CHECK (status IN ('resolved','unconfirmed')),
  created_at timestamptz,
  root_cause text,
  diagnostics jsonb,
  resolution_steps text[],
  retrieval_text text NOT NULL,
  provenance jsonb NOT NULL,
  details jsonb NOT NULL DEFAULT '{}',
  few_shot boolean NOT NULL DEFAULT false,
  embedding extensions.vector(768) NOT NULL,
  FOREIGN KEY (kb_version,embedding_config) REFERENCES aura.kb_imports(kb_version,embedding_config)
);
CREATE INDEX historical_version_status ON aura.historical_tickets(kb_version,embedding_config,status);

CREATE TABLE aura.tickets (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id uuid NOT NULL,
  original_intake jsonb NOT NULL,
  title text NOT NULL,
  description text NOT NULL,
  application text,
  environment text,
  assignment_group text NOT NULL DEFAULT 'Service Desk',
  diagnostic_logs text,
  impact text CHECK (impact IN ('low','medium','high')),
  urgency text CHECK (urgency IN ('low','medium','high')),
  affected_users integer CHECK (affected_users >= 0),
  category text,
  subcategory text,
  priority text CHECK (priority IN ('P1','P2','P3','P4')),
  status text NOT NULL DEFAULT 'open'
    CHECK (status IN ('open','in_progress','awaiting_clarification','escalated','resolved')),
  handling_method text CHECK (handling_method IN ('manual','ai_assisted')),
  version bigint NOT NULL DEFAULT 1 CHECK (version >= 1),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  recommendation_at timestamptz,
  resolved_at timestamptz CHECK (resolved_at >= created_at),
  resolved_by uuid,
  resolution_summary text,
  comparison_group_id text,
  CHECK ((status = 'resolved') = (resolved_at IS NOT NULL AND resolved_by IS NOT NULL
                                  AND resolution_summary IS NOT NULL AND handling_method IS NOT NULL))
);
CREATE INDEX tickets_owner_created ON aura.tickets(owner_id,created_at DESC,id);
CREATE INDEX tickets_group_created ON aura.tickets(assignment_group,created_at DESC,id);
CREATE INDEX tickets_group_resolution ON aura.tickets(assignment_group,resolved_at) WHERE status='resolved';

CREATE TABLE aura.ticket_analyses (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  ticket_id uuid NOT NULL REFERENCES aura.tickets(id),
  attempt_no integer NOT NULL CHECK (attempt_no >= 1),
  input_ticket_version bigint NOT NULL,
  state text NOT NULL DEFAULT 'running' CHECK (state IN ('running','completed','failed')),
  lease_until timestamptz NOT NULL DEFAULT (now() + interval '75 seconds'),
  model_id text,
  embedding_config text NOT NULL,
  kb_version text NOT NULL,
  classification jsonb,
  effective_priority text CHECK (effective_priority IN ('P1','P2','P3','P4')),
  threshold double precision NOT NULL DEFAULT 0.85 CHECK (threshold = 0.85),
  retrieval_status text,
  source_type text NOT NULL DEFAULT 'none' CHECK (source_type IN ('none','historical_grounded','tentative_ai')),
  recommendation jsonb,
  review_required boolean NOT NULL DEFAULT false,
  review_status text NOT NULL DEFAULT 'not_required' CHECK (review_status IN ('not_required','pending','reviewed')),
  reason_codes text[] NOT NULL DEFAULT '{}',
  stage_durations_ms jsonb NOT NULL DEFAULT '{}',
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  recommended_at timestamptz,
  CHECK ((source_type = 'none') = (recommendation IS NULL AND recommended_at IS NULL)),
  CHECK (source_type <> 'tentative_ai' OR review_required),
  UNIQUE(ticket_id,attempt_no),
  UNIQUE(ticket_id,id)
);
CREATE UNIQUE INDEX one_running_analysis ON aura.ticket_analyses(ticket_id) WHERE state='running';
ALTER TABLE aura.tickets ADD COLUMN used_analysis_id uuid;
ALTER TABLE aura.tickets ADD CONSTRAINT ticket_used_analysis_fk
  FOREIGN KEY(id,used_analysis_id) REFERENCES aura.ticket_analyses(ticket_id,id);

CREATE TABLE aura.retrieved_evidence (
  analysis_id uuid NOT NULL REFERENCES aura.ticket_analyses(id),
  historical_ticket_id text NOT NULL REFERENCES aura.historical_tickets(ticket_id),
  rank smallint NOT NULL CHECK (rank BETWEEN 1 AND 5),
  cosine_similarity double precision NOT NULL CHECK (cosine_similarity BETWEEN -1 AND 1),
  qualifies boolean GENERATED ALWAYS AS (cosine_similarity >= 0.85) STORED,
  cited boolean NOT NULL DEFAULT false,
  evidence_snapshot jsonb NOT NULL,
  CHECK (NOT cited OR qualifies),
  PRIMARY KEY(analysis_id,rank),
  UNIQUE(analysis_id,historical_ticket_id)
);

CREATE TABLE aura.analyst_feedback (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  ticket_id uuid NOT NULL REFERENCES aura.tickets(id),
  analysis_id uuid,
  analyst_id uuid NOT NULL,
  rating text CHECK (rating IN ('useful','incorrect','unresolved')),
  comment text,
  changes jsonb NOT NULL DEFAULT '{}',
  review_outcome text CHECK (review_outcome IN ('reviewed')),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY(ticket_id,analysis_id) REFERENCES aura.ticket_analyses(ticket_id,id),
  CHECK (rating IS NULL OR analysis_id IS NOT NULL)
);
CREATE INDEX feedback_ticket ON aura.analyst_feedback(ticket_id,created_at DESC);

CREATE TABLE aura.audit_logs (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ticket_id uuid NOT NULL REFERENCES aura.tickets(id),
  actor_id uuid NOT NULL,
  request_id uuid NOT NULL,
  event_type text NOT NULL,
  details jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX audit_ticket ON aura.audit_logs(ticket_id,created_at DESC);

CREATE TABLE aura.idempotency (
  actor_id uuid NOT NULL,
  route text NOT NULL,
  request_key text NOT NULL,
  request_digest text NOT NULL,
  result_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(actor_id,route,request_key)
);
CREATE TABLE aura.evaluation_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  evaluated_at timestamptz NOT NULL DEFAULT now(),
  protocol_version text NOT NULL,
  config_id text NOT NULL,
  summary jsonb NOT NULL
);

CREATE FUNCTION aura.actor() RETURNS uuid LANGUAGE sql STABLE
SET search_path = pg_catalog
AS $$ SELECT nullif(current_setting('aura.actor',true),'')::uuid $$;
CREATE FUNCTION aura.analyst() RETURNS boolean LANGUAGE sql STABLE
SET search_path = pg_catalog
AS $$ SELECT coalesce(current_setting('aura.role',true) = 'analyst', false) $$;
REVOKE ALL ON FUNCTION aura.actor(), aura.analyst() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aura.actor(), aura.analyst() TO aura_runtime;

ALTER TABLE aura.tickets ENABLE ROW LEVEL SECURITY;
CREATE POLICY ticket_select ON aura.tickets FOR SELECT TO aura_runtime
 USING (owner_id = (SELECT aura.actor()) OR
        ((SELECT aura.analyst()) AND assignment_group = current_setting('aura.group', true)));
CREATE POLICY ticket_insert ON aura.tickets FOR INSERT TO aura_runtime
 WITH CHECK (owner_id = (SELECT aura.actor()) AND assignment_group = 'Service Desk');
CREATE POLICY ticket_update ON aura.tickets FOR UPDATE TO aura_runtime
 USING (owner_id = (SELECT aura.actor()) OR
        ((SELECT aura.analyst()) AND assignment_group = current_setting('aura.group', true)))
 WITH CHECK (owner_id = (SELECT aura.actor()) OR
        ((SELECT aura.analyst()) AND assignment_group = current_setting('aura.group', true)));

ALTER TABLE aura.ticket_analyses ENABLE ROW LEVEL SECURITY;
CREATE POLICY scoped_analysis ON aura.ticket_analyses TO aura_runtime
 USING (EXISTS (SELECT FROM aura.tickets t WHERE t.id=ticket_id))
 WITH CHECK (EXISTS (SELECT FROM aura.tickets t WHERE t.id=ticket_id));

ALTER TABLE aura.retrieved_evidence ENABLE ROW LEVEL SECURITY;
CREATE POLICY scoped_evidence ON aura.retrieved_evidence TO aura_runtime
 USING (EXISTS (SELECT FROM aura.ticket_analyses a WHERE a.id=analysis_id))
 WITH CHECK (EXISTS (SELECT FROM aura.ticket_analyses a WHERE a.id=analysis_id));

ALTER TABLE aura.analyst_feedback ENABLE ROW LEVEL SECURITY;
CREATE POLICY scoped_feedback ON aura.analyst_feedback TO aura_runtime
 USING ((SELECT aura.analyst()) AND EXISTS (SELECT FROM aura.tickets t WHERE t.id=ticket_id))
 WITH CHECK ((SELECT aura.analyst()) AND analyst_id=(SELECT aura.actor())
             AND EXISTS (SELECT FROM aura.tickets t WHERE t.id=ticket_id));

ALTER TABLE aura.audit_logs ENABLE ROW LEVEL SECURITY;
CREATE POLICY scoped_audit ON aura.audit_logs FOR INSERT TO aura_runtime
 WITH CHECK (actor_id=(SELECT aura.actor()) AND EXISTS (SELECT FROM aura.tickets t WHERE t.id=ticket_id));

ALTER TABLE aura.idempotency ENABLE ROW LEVEL SECURITY;
CREATE POLICY scoped_replay ON aura.idempotency TO aura_runtime
 USING (actor_id=(SELECT aura.actor())) WITH CHECK (actor_id=(SELECT aura.actor()));

ALTER TABLE aura.kb_imports ENABLE ROW LEVEL SECURITY;
CREATE POLICY runtime_kb ON aura.kb_imports FOR SELECT TO aura_runtime USING ((SELECT aura.actor()) IS NOT NULL);
ALTER TABLE aura.historical_tickets ENABLE ROW LEVEL SECURITY;
CREATE POLICY runtime_history ON aura.historical_tickets FOR SELECT TO aura_runtime USING ((SELECT aura.actor()) IS NOT NULL);
ALTER TABLE aura.evaluation_runs ENABLE ROW LEVEL SECURITY;
CREATE POLICY runtime_evals ON aura.evaluation_runs FOR SELECT TO aura_runtime
 USING ((SELECT aura.analyst()) AND (SELECT aura.actor()) IS NOT NULL);

GRANT SELECT,INSERT ON aura.tickets TO aura_runtime;
GRANT UPDATE (category,subcategory,priority,impact,urgency,status,updated_at,version,
              recommendation_at,handling_method,resolved_at,resolution_summary,resolved_by,
              comparison_group_id,used_analysis_id) ON aura.tickets TO aura_runtime;
GRANT SELECT,INSERT,UPDATE ON aura.ticket_analyses TO aura_runtime;
GRANT SELECT,INSERT ON aura.retrieved_evidence,aura.analyst_feedback,aura.idempotency TO aura_runtime;
GRANT INSERT ON aura.audit_logs TO aura_runtime;
GRANT SELECT ON aura.kb_imports,aura.historical_tickets,aura.evaluation_runs TO aura_runtime;
