import base64
import binascii
import json
from contextlib import contextmanager
from datetime import datetime
from uuid import UUID, uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from backend.app.core.rules import json_value, payload_digest, priority, utcnow, valid_pair


class DomainError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


def fail(status, code, message):
    raise DomainError(status, code, message)


def jsonb(value):
    return Jsonb(value, dumps=lambda document: json.dumps(document, default=json_value))


def require_row(row):
    if row is None:
        fail(404, "not_found", "The requested record was not found.")
    return row


HISTORY = """ticket_id,title,description,category,subcategory,priority,application,environment,
             assignment_group,status,created_at,root_cause,diagnostics,resolution_steps,provenance,details"""
HISTORY_SUMMARY = """ticket_id,title,category,subcategory,priority,application,environment,
                     assignment_group,status,created_at"""


class Postgres:
    def __init__(self, settings):
        self.settings = settings
        dsn = settings.database_url.get_secret_value()
        self.pool = ConnectionPool(
            dsn, min_size=1, max_size=4, timeout=12, open=False,
            kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 8},
        ) if dsn else None

    def open(self):
        if self.pool:
            self.pool.open()

    def close(self):
        if self.pool:
            self.pool.close()

    @contextmanager
    def connection(self, actor=None):
        if not self.pool:
            fail(503, "database_unconfigured", "Database access is not configured.")
        with self.pool.connection() as conn, conn.transaction():
            conn.execute("SET LOCAL statement_timeout = '4500ms'")
            conn.execute("SET LOCAL lock_timeout = '2500ms'")
            if actor:
                conn.execute(
                    "SELECT set_config('aura.actor',%s,true),set_config('aura.role',%s,true),set_config('aura.group',%s,true)",
                    (str(actor.id), actor.role, actor.group),
                )
            yield conn

    def ready(self):
        with self.connection() as conn:
            row = conn.execute(
                """SELECT current_user='aura_runtime' AS runtime,
                   to_regclass('aura.tickets') IS NOT NULL AS schema_ready,
                   to_regtype('extensions.vector') IS NOT NULL AS vector_ready"""
            ).fetchone()
            return all(row.values())

    @staticmethod
    def _audit(conn, ticket_id, actor, request_id, kind, details=None):
        conn.execute(
            """INSERT INTO aura.audit_logs(ticket_id,actor_id,request_id,event_type,details)
               VALUES (%s,%s,%s,%s,%s)""", (ticket_id, actor.id, request_id, kind, jsonb(details or {})),
        )

    @staticmethod
    def _replay(conn, actor, route, key, payload):
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (f"{actor.id}:{route}:{key}",))
        row = conn.execute(
            """SELECT request_digest,result_id FROM aura.idempotency
               WHERE actor_id=%s AND route=%s AND request_key=%s""", (actor.id, route, key),
        ).fetchone()
        digest = payload_digest(payload)
        if row and row["request_digest"] != digest:
            fail(409, "idempotency_conflict", "This request key already belongs to a different payload.")
        return row["result_id"] if row else None, digest

    @staticmethod
    def _save_replay(conn, actor, route, key, digest, result):
        conn.execute(
            """INSERT INTO aura.idempotency(actor_id,route,request_key,request_digest,result_id)
               VALUES (%s,%s,%s,%s,%s)""", (actor.id, route, key, digest, result),
        )

    @staticmethod
    def _ticket(conn, ticket_id, *, lock=False):
        return require_row(conn.execute(
            "SELECT * FROM aura.tickets WHERE id=%s" + (" FOR UPDATE" if lock else ""), (ticket_id,),
        ).fetchone())

    @staticmethod
    def _analysis(conn, *, analysis_id=None, ticket_id=None, complete=False):
        if analysis_id:
            row = conn.execute("SELECT * FROM aura.ticket_analyses WHERE id=%s", (analysis_id,)).fetchone()
        elif complete:
            row = conn.execute(
                """SELECT * FROM aura.ticket_analyses WHERE ticket_id=%s AND state='completed'
                   ORDER BY attempt_no DESC LIMIT 1""", (ticket_id,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM aura.ticket_analyses WHERE ticket_id=%s ORDER BY attempt_no DESC LIMIT 1", (ticket_id,),
            ).fetchone()
        if row:
            if row["state"] == "running" and row["lease_until"] < utcnow():
                row.update(state="failed", reason_codes=["lease_expired"])
            row["evidence"] = [entry["evidence_snapshot"] for entry in conn.execute(
                "SELECT evidence_snapshot FROM aura.retrieved_evidence WHERE analysis_id=%s ORDER BY rank", (row["id"],),
            ).fetchall()]
        return row

    def get_ticket(self, actor, ticket_id):
        with self.connection(actor) as conn:
            return self._ticket(conn, ticket_id)

    def get_analysis(self, actor, ticket_id):
        with self.connection(actor) as conn:
            self._ticket(conn, ticket_id)
            return require_row(self._analysis(conn, ticket_id=ticket_id))

    def create(self, actor, key, request_id, data):
        with self.connection(actor) as conn:
            previous, digest = self._replay(conn, actor, "ticket.create", key, data)
            if previous:
                return self._ticket(conn, previous)
            title = data["title"] or " ".join(data["description"].split())[:120]
            row = conn.execute(
                """INSERT INTO aura.tickets(owner_id,original_intake,title,description,application,environment,
                       impact,urgency,affected_users,diagnostic_logs,priority)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
                (actor.id, jsonb(data), title, data["description"], data["application"], data["environment"],
                 data["impact"], data["urgency"], data["affected_users"], data["diagnostic_logs"],
                 priority(data["impact"], data["urgency"])),
            ).fetchone()
            self._audit(conn, row["id"], actor, request_id, "ticket_created")
            self._save_replay(conn, actor, "ticket.create", key, digest, row["id"])
            return row

    def claim(self, actor, ticket_id, key, request_id):
        route = f"analyze:{ticket_id}"
        with self.connection(actor) as conn:
            previous, digest = self._replay(conn, actor, route, key, {})
            ticket = self._ticket(conn, ticket_id, lock=True)
            expired = conn.execute(
                """UPDATE aura.ticket_analyses SET state='failed',finished_at=now(),
                       reason_codes=ARRAY['lease_expired']
                   WHERE ticket_id=%s AND state='running' AND lease_until<now() RETURNING id""", (ticket_id,),
            ).fetchall()
            for row in expired:
                self._audit(conn, ticket_id, actor, request_id, "analysis_expired", {"analysis_id": row["id"]})
            if previous:
                return ticket, require_row(self._analysis(conn, analysis_id=previous)), False
            if ticket["status"] == "resolved":
                fail(409, "ticket_resolved", "Resolved tickets cannot be analyzed again.")
            if conn.execute(
                "SELECT 1 FROM aura.ticket_analyses WHERE ticket_id=%s AND state='running'", (ticket_id,)
            ).fetchone():
                fail(409, "analysis_running", "An analysis is already running for this ticket.")
            row = conn.execute(
                """INSERT INTO aura.ticket_analyses(ticket_id,attempt_no,input_ticket_version,model_id,kb_version,
                                                     embedding_config)
                   SELECT %s,coalesce(max(attempt_no),0)+1,%s,%s,%s,%s FROM aura.ticket_analyses WHERE ticket_id=%s
                   RETURNING *""",
                (ticket_id, ticket["version"], self.settings.gemini_model, self.settings.kb_version,
                 self.settings.embedding_config, ticket_id),
            ).fetchone()
            self._audit(conn, ticket_id, actor, request_id, "analysis_started", {"analysis_id": row["id"]})
            self._save_replay(conn, actor, route, key, digest, row["id"])
            return ticket, row, True

    def finish(self, actor, analysis, result, request_id):
        ticket_id, analysis_id = analysis["ticket_id"], analysis["id"]
        with self.connection(actor) as conn:
            ticket = self._ticket(conn, ticket_id, lock=True)
            current = conn.execute(
                "SELECT *, lease_until>now() AS lease_valid FROM aura.ticket_analyses WHERE id=%s FOR UPDATE",
                (analysis_id,),
            ).fetchone()
            if current["state"] != "running":
                return self._analysis(conn, analysis_id=analysis_id)
            if ticket["version"] != current["input_ticket_version"] or not current["lease_valid"] or result is None:
                problem = "ticket_changed" if ticket["version"] != current["input_ticket_version"] else "analysis_interrupted"
                conn.execute(
                    """UPDATE aura.ticket_analyses SET state='failed',finished_at=now(),reason_codes=ARRAY[%s]
                       WHERE id=%s""", (problem, analysis_id),
                )
                self._audit(conn, ticket_id, actor, request_id, "analysis_failed", {"reason": problem})
                return self._analysis(conn, analysis_id=analysis_id)
            conn.execute(
                """UPDATE aura.ticket_analyses SET state='completed', finished_at=now(), classification=%s,
                   effective_priority=%s, recommendation=%s, source_type=%s, review_required=%s, review_status=%s,
                   reason_codes=%s, retrieval_status=%s, stage_durations_ms=%s,
                   recommended_at=CASE WHEN %s <> 'none' THEN now() END WHERE id=%s""",
                (jsonb(result["classification"]) if result["classification"] else None, result["effective_priority"],
                 jsonb(result["recommendation"]) if result["recommendation"] else None, result["source_type"],
                 result["review_required"], result["review_status"], result["reason_codes"], result["retrieval_status"],
                 jsonb(result["stage_durations_ms"]), result["source_type"], analysis_id),
            )
            for candidate in result["evidence"]:
                conn.execute(
                    """INSERT INTO aura.retrieved_evidence(analysis_id,historical_ticket_id,rank,cosine_similarity,
                                                           cited,evidence_snapshot) VALUES (%s,%s,%s,%s,%s,%s)""",
                    (analysis_id, candidate["historical_ticket_id"], candidate["rank"], candidate["score"],
                     candidate["cited"], jsonb(candidate)),
                )
            classification = result["classification"] or {}
            conn.execute(
                """UPDATE aura.tickets SET category=coalesce(category,%s),subcategory=coalesce(subcategory,%s),
                   priority=coalesce(%s,priority),version=version+1,updated_at=now(),
                   recommendation_at=coalesce(recommendation_at,CASE WHEN %s <> 'none' THEN now() END)
                   WHERE id=%s""",
                (classification.get("category"), classification.get("subcategory"), result["effective_priority"],
                 result["source_type"], ticket_id),
            )
            self._audit(conn, ticket_id, actor, request_id, "analysis_completed",
                        {"analysis_id": analysis_id, "source_type": result["source_type"],
                         "review_required": result["review_required"], "reasons": result["reason_codes"]})
            return self._analysis(conn, analysis_id=analysis_id)

    def few_shot(self, actor, kb_version, embedding_config):
        with self.connection(actor) as conn:
            return conn.execute(
                """SELECT h.title,h.description,h.category,h.subcategory,h.priority FROM aura.historical_tickets h
                   JOIN aura.kb_imports i USING(kb_version,embedding_config)
                   WHERE h.kb_version=%s AND h.embedding_config=%s AND i.completed_at IS NOT NULL
                     AND h.few_shot AND h.category IS NOT NULL
                   ORDER BY h.ticket_id LIMIT 4""", (kb_version, embedding_config),
            ).fetchall()

    def retrieve(self, actor, vector, kb_version, embedding_config):
        encoded = "[" + ",".join(map(str, vector)) + "]"
        with self.connection(actor) as conn:
            if not conn.execute(
                """SELECT 1 FROM aura.kb_imports WHERE kb_version=%s AND embedding_config=%s
                   AND completed_at IS NOT NULL""", (kb_version, embedding_config)
            ).fetchone():
                return [], "incomplete"
            # Exact cosine search: no category filter or approximate index.
            rows = conn.execute(
                """SELECT ticket_id AS historical_ticket_id,title,description,category,subcategory,priority,
                   application,environment,root_cause,diagnostics,resolution_steps,
                   greatest(-1.0,least(1.0,1.0-(embedding OPERATOR(extensions.<=>) %s::extensions.vector))) AS score
                   FROM aura.historical_tickets WHERE kb_version=%s AND embedding_config=%s AND status='resolved'
                   ORDER BY embedding OPERATOR(extensions.<=>) %s::extensions.vector,ticket_id LIMIT 5""",
                (encoded, kb_version, embedding_config, encoded),
            ).fetchall()
            for rank, row in enumerate(rows, 1):
                row.update(rank=rank, excerpt=None, supporting_reason=None)
            return rows, "ok" if rows else "no_matches"

    def historical(self, actor, ticket_id):
        with self.connection(actor) as conn:
            return require_row(conn.execute(
                f"""SELECT {HISTORY} FROM aura.historical_tickets WHERE ticket_id=%s
                    AND kb_version=%s AND embedding_config=%s
                    AND EXISTS (SELECT FROM aura.kb_imports i WHERE i.kb_version=%s AND i.embedding_config=%s
                                AND i.completed_at IS NOT NULL)""",
                (ticket_id, self.settings.kb_version, self.settings.embedding_config, self.settings.kb_version,
                 self.settings.embedding_config),
            ).fetchone())

    def list(self, actor, filters, *, history=False):
        table, identity = ("historical_tickets", "ticket_id") if history else ("tickets", "id")
        projection = HISTORY_SUMMARY if history else "t.*"
        joins = ""
        criteria, args = list_conditions(filters)
        if history:
            criteria.extend(("t.kb_version=%s", "t.embedding_config=%s",
                             "EXISTS (SELECT FROM aura.kb_imports i WHERE i.kb_version=t.kb_version "
                             "AND i.embedding_config=t.embedding_config AND i.completed_at IS NOT NULL)"))
            args.extend((self.settings.kb_version, self.settings.embedding_config))
        elif filters.review_required is not None:
            joins = """LEFT JOIN LATERAL (
                SELECT id, classification, recommendation, source_type, reason_codes, review_required, review_status
                FROM aura.ticket_analyses a WHERE a.ticket_id=t.id AND a.state='completed'
                ORDER BY a.attempt_no DESC LIMIT 1
            ) analysis ON true"""
            criteria.append("coalesce(analysis.review_required AND analysis.review_status='pending',false)=%s")
            args.append(filters.review_required)
            if actor.analyst and filters.review_required:
                projection += """, jsonb_build_object(
                    'category', analysis.classification->>'category',
                    'reason_codes', analysis.reason_codes,
                    'tentative', CASE WHEN analysis.recommendation IS NOT NULL AND
                       analysis.source_type='tentative_ai'
                       THEN analysis.recommendation->'paths'->0->'steps'->>0 END,
                    'highest_similarity', (SELECT max(e.cosine_similarity) FROM aura.retrieved_evidence e
                                          WHERE e.analysis_id=analysis.id)
                ) AS review_summary"""
        if filters.cursor:
            timestamp, record_id = decode_cursor(filters.cursor, history)
            if timestamp is None:
                criteria.append(f"t.created_at IS NULL AND t.{identity}<%s")
                args.append(record_id)
            else:
                criteria.append(f"(t.created_at IS NULL OR (t.created_at,t.{identity})<(%s,%s))")
                args.extend((timestamp, record_id))
        where = " AND ".join(criteria) if criteria else "true"
        with self.connection(actor) as conn:
            rows = conn.execute(
                f"""SELECT {projection} FROM aura.{table} t {joins} WHERE {where}
                    ORDER BY t.created_at DESC NULLS LAST,t.{identity} DESC LIMIT %s""", (*args, filters.limit + 1),
            ).fetchall()
        next_cursor = encode_cursor(rows[filters.limit - 1], identity) if len(rows) > filters.limit else None
        return {"items": rows[:filters.limit], "next_cursor": next_cursor}

    def mutate(self, actor, ticket_id, operation, key, request_id, data):
        route = f"{operation}:{ticket_id}"
        with self.connection(actor) as conn:
            previous, digest = self._replay(conn, actor, route, key, data)
            ticket = self._ticket(conn, ticket_id, lock=True)
            if previous:
                if operation == "feedback":
                    saved = require_row(conn.execute(
                        "SELECT changes FROM aura.analyst_feedback WHERE id=%s", (previous,),
                    ).fetchone())
                    return saved["changes"]["response"]
                return ticket
            if not actor.analyst:
                fail(403, "analyst_required", "An analyst is required for this action.")
            if ticket["version"] != data["expected_version"] or ticket["status"] == "resolved":
                fail(409, "ticket_changed", "Refresh the ticket before making another change.")
            if operation == "feedback":
                result = self._feedback(conn, actor, ticket, data)
                result_id = result["feedback_id"]
                audit = {"feedback_id": result_id, "rating": data["rating"], "review": data["review_outcome"]}
            elif operation == "status":
                if data["status"] == ticket["status"]:
                    fail(409, "status_unchanged", "Select a different status.")
                result = conn.execute(
                    """UPDATE aura.tickets SET status=%s,version=version+1,updated_at=now() WHERE id=%s RETURNING *""",
                    (data["status"], ticket_id),
                ).fetchone()
                result_id = ticket_id
                audit = {"old": ticket["status"], "new": data["status"], "reason": data["reason"]}
            else:
                result = self._resolve(conn, actor, ticket, data)
                result_id = ticket_id
                audit = {"handling_method": data["handling_method"], "used_analysis_id": data["used_analysis_id"]}
            self._audit(conn, ticket_id, actor, request_id, f"ticket_{operation}", audit)
            self._save_replay(conn, actor, route, key, digest, result_id)
            return result

    def _feedback(self, conn, actor, ticket, data):
        corrected = {key: value for key, value in data.items() if key.startswith("corrected_") and value is not None}
        if not (corrected or data["rating"] or data["comment"] or data["review_outcome"]):
            fail(422, "empty_feedback", "Provide a rating, comment, correction or review.")
        aid = data["analysis_id"]
        if (data["rating"] or data["review_outcome"]) and not aid:
            fail(422, "missing_analysis", "Select a completed analysis for this feedback.")
        row = self._analysis(conn, analysis_id=aid) if aid else None
        if aid and (not row or row["ticket_id"] != ticket["id"] or row["state"] != "completed"):
            fail(422, "invalid_analysis", "The analysis is not a completed attempt for this ticket.")
        if data["review_outcome"]:
            latest = self._analysis(conn, ticket_id=ticket["id"], complete=True)
            if latest["id"] != aid or not data["comment"] or row["review_status"] != "pending":
                fail(409, "invalid_review", "Review the latest pending analysis and include a rationale.")
            conn.execute("UPDATE aura.ticket_analyses SET review_status='reviewed' WHERE id=%s", (aid,))
        category = corrected.get("corrected_category", ticket["category"])
        subcategory = corrected.get("corrected_subcategory", ticket["subcategory"])
        if not valid_pair(category, subcategory):
            fail(422, "unknown_taxonomy", "Choose a valid category and subcategory pair.")
        impact = corrected.get("corrected_impact", ticket["impact"])
        urgency = corrected.get("corrected_urgency", ticket["urgency"])
        effective = ticket["priority"]
        if "corrected_impact" in corrected or "corrected_urgency" in corrected:
            effective = priority(impact, urgency) or effective
        updated = conn.execute(
            """UPDATE aura.tickets SET category=%s,subcategory=%s,impact=%s,urgency=%s,priority=%s,
               version=version+1,updated_at=now() WHERE id=%s RETURNING version""",
            (category, subcategory, impact, urgency, effective, ticket["id"]),
        ).fetchone()
        feedback_id = uuid4()
        response = {"feedback_id": feedback_id, "ticket_version": updated["version"],
                    "review_status": data["review_outcome"] or (row["review_status"] if row else "not_required"),
                    "effective_priority": effective}
        conn.execute(
            """INSERT INTO aura.analyst_feedback(id,ticket_id,analysis_id,analyst_id,rating,comment,changes,review_outcome)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
            (feedback_id, ticket["id"], aid, actor.id, data["rating"], data["comment"],
             jsonb({"corrections": corrected, "response": response}), data["review_outcome"]),
        )
        return response

    def _resolve(self, conn, actor, ticket, data):
        ticket_id = ticket["id"]
        latest = self._analysis(conn, ticket_id=ticket_id, complete=True)
        if latest and latest["review_status"] == "pending":
            fail(409, "pending_review", "Record the required analyst review before resolving this ticket.")
        used = data["used_analysis_id"]
        if data["handling_method"] == "ai_assisted":
            analysis = self._analysis(conn, analysis_id=used) if used else None
            if (not analysis or analysis["ticket_id"] != ticket_id or analysis["source_type"] == "none"
                    or analysis["review_status"] != "reviewed"):
                fail(422, "analysis_required", "Select the reviewed recommendation used for the resolution.")
        elif used:
            fail(422, "manual_analysis_conflict", "A manual resolution cannot name an AI recommendation used.")
        if data["comparison_group_id"] and data["handling_method"] == "manual" and ticket["recommendation_at"]:
            fail(422, "comparison_exposure", "A manual comparison ticket cannot have an AI recommendation.")
        return conn.execute(
            """UPDATE aura.tickets SET status='resolved',resolved_at=now(),resolved_by=%s,resolution_summary=%s,
               handling_method=%s,comparison_group_id=%s,used_analysis_id=%s,updated_at=now(),version=version+1
               WHERE id=%s RETURNING *""",
            (actor.id, data["resolution_summary"], data["handling_method"], data["comparison_group_id"], used,
             ticket_id),
        ).fetchone()

    def evaluation(self, actor, run_id):
        with self.connection(actor) as conn:
            if run_id:
                row = require_row(conn.execute("SELECT * FROM aura.evaluation_runs WHERE id=%s", (run_id,)).fetchone())
                return {"runs": [row]}
            return {"runs": conn.execute(
                "SELECT * FROM aura.evaluation_runs ORDER BY evaluated_at DESC,id DESC LIMIT 50"
            ).fetchall()}


def list_conditions(filters):
    criteria, args = [], []
    for key in ("category", "subcategory", "priority", "application", "environment", "assignment_group", "status"):
        if (value := getattr(filters, key)) is not None:
            criteria.append(f"t.{key}=%s")
            args.append(value)
    if filters.date_from is not None:
        criteria.append("t.created_at>=%s")
        args.append(filters.date_from)
    if filters.date_to is not None:
        criteria.append("t.created_at<%s")
        args.append(filters.date_to)
    if filters.q:
        criteria.append("position(lower(%s) in lower(t.title || ' ' || t.description))>0")
        args.append(filters.q)
    return criteria, args


def encode_cursor(row, identity):
    return base64.urlsafe_b64encode(json.dumps([row["created_at"], row[identity]], default=json_value).encode()).decode()


def decode_cursor(value, history):
    try:
        timestamp, record_id = json.loads(base64.b64decode(value, altchars=b"-_", validate=True))
        if not isinstance(record_id, str) or not 1 <= len(record_id) <= 120:
            raise ValueError
        parsed = datetime.fromisoformat(timestamp) if timestamp else None
        if (parsed is None and not history) or (parsed is not None and parsed.utcoffset() is None):
            raise ValueError
        return parsed, record_id if history else UUID(record_id)
    except (ValueError, TypeError, binascii.Error):
        fail(422, "invalid_cursor", "Use the next cursor returned by the preceding search.")
