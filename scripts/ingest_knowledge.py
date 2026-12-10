"""Ingest only the prepared KB partition, with resumable real embedding calls."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from google.genai import errors
from psycopg.types.json import Jsonb

from backend.app.core.config import load_settings
from backend.app.core.transport import TRANSPORT_ERRORS
from backend.app.services.analysis import Gemini, ModelUnavailable, checked_vector

DETAILS = ("ticket_type", "impact", "urgency", "affected_users", "symptoms", "network_logs", "system_logs",
           "application_logs", "hardware_logs", "resolved_at", "resolution_time_minutes", "data_source",
           "label_source", "scenario_group_id", "is_synthetic")


def batches(items, size):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def embeddings(client, pending):
    texts = [row["retrieval_text"] for row in pending]
    for attempt in range(3):
        try:
            return client.embeddings(texts, timeout_ms=15000)
        except (errors.APIError, *TRANSPORT_ERRORS) as error:
            code = getattr(error, "code", None)
            if attempt == 2 or (code is not None and code not in {408, 429, 500, 502, 503, 504}):
                raise ModelUnavailable("embedding_quota_or_provider_failure") from None
            response = getattr(error, "response", None)
            retry_after = response.headers.get("Retry-After", "") if response is not None else ""
            delay = 55 if code == 429 else 2 + attempt
            if retry_after.isdecimal():
                delay = min(60, max(delay, int(retry_after)))
            print(f"Embedding call interrupted ({code or 'transport'}); retrying in {delay}s.", flush=True)
            time.sleep(delay)


def store_record(conn, settings, row, vector):
    checked_vector(vector, settings.embedding_dimensions)
    encoded = "[" + ",".join(map(str, vector)) + "]"
    details = {key: row.get(key) for key in DETAILS}
    conn.execute(
        """INSERT INTO aura.historical_tickets(ticket_id,kb_version,embedding_config,title,description,category,
           subcategory,priority,application,environment,assignment_group,status,created_at,root_cause,diagnostics,
           resolution_steps,retrieval_text,provenance,details,few_shot,embedding)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::extensions.vector)
           ON CONFLICT(ticket_id) DO NOTHING""",
        (row["ticket_id"], settings.kb_version, settings.embedding_config, row["title"], row["description"],
         row["category"], row["subcategory"], row["priority"], row["application"], row["environment"],
         row["assignment_group"], row["status"], row["created_at"], row["root_cause"], Jsonb(row["diagnostics"]),
         row["resolution_steps"], row["retrieval_text"], Jsonb(row["provenance"]), Jsonb(details),
         row["few_shot"], encoded),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch-size", type=int, default=12, choices=range(1, 33), metavar="1–32")
    parser.add_argument("--directory", type=Path, default=Path("dataset/processed"))
    parser.add_argument("--limit-new", type=int, default=None, help="Bound new calls while debugging. Keeps KB unpublished.")
    parser.add_argument("--local", action="store_true", help="Use the disposable pgvector test database on port 55431.")
    args = parser.parse_args()
    settings = load_settings()
    admin = ("postgresql://postgres@127.0.0.1:55431/postgres" if args.local
             else dotenv_values(".env").get("SUPABASE_ADMIN_DATABASE_URL"))
    if not admin or not settings.embedding_model:
        raise SystemExit("Configure the dedicated Supabase admin DSN and verify EMBEDDING_MODEL before ingestion.")
    kb = (args.directory / "knowledge_base.jsonl").read_bytes()
    rows = [json.loads(line) for line in kb.splitlines()]
    held = [json.loads(line) for line in (args.directory / "held_out.jsonl").read_bytes().splitlines()]
    ids = {row["ticket_id"] for row in rows}
    assert len(ids) == len(rows) and ids.isdisjoint(row["ticket_id"] for row in held)
    assert {row["scenario_group_id"] for row in rows}.isdisjoint(row["scenario_group_id"] for row in held)
    checksum = hashlib.sha256(kb).hexdigest()
    profile = (settings.kb_version, settings.embedding_config)
    cache = Path(".aura-local") / ("embedding-" + hashlib.sha256(settings.embedding_config.encode()).hexdigest()[:12] + ".jsonl")
    cache.parent.mkdir(exist_ok=True)
    vectors = {}
    if cache.is_file():
        for line in cache.read_text(encoding="utf-8").splitlines():
            try:
                digest, vector = json.loads(line)
                vectors[digest] = checked_vector(vector, settings.embedding_dimensions)
            except (ValueError, ModelUnavailable):
                continue
    with psycopg.connect(admin, autocommit=True, connect_timeout=8) as conn:
        conn.execute("SELECT pg_advisory_lock(hashtext(%s))", ("aura-ingest:" + settings.kb_version,))
        conn.execute(
            """INSERT INTO aura.kb_imports(kb_version,embedding_config,manifest_hash,expected_count) VALUES (%s,%s,%s,%s)
               ON CONFLICT DO NOTHING""", (*profile, checksum, len(rows)),
        )
        manifest = conn.execute(
            """SELECT manifest_hash,expected_count FROM aura.kb_imports WHERE kb_version=%s AND embedding_config=%s""",
            profile,
        ).fetchone()
        if manifest != (checksum, len(rows)):
            raise SystemExit("The configured KB version already references a different manifest.")
        known = {item[0] for item in conn.execute(
            "SELECT ticket_id FROM aura.historical_tickets WHERE kb_version=%s AND embedding_config=%s", profile,
        ).fetchall()}
        remaining = [row for row in rows if row["ticket_id"] not in known]
        if args.limit_new is not None:
            remaining = remaining[:max(args.limit_new, 0)]
        print(f"Prepared {len(rows)} KB rows, already stored {len(known)}, now processing {len(remaining)}.", flush=True)
        service = Gemini(settings)
        generated = 0
        inserted = 0
        for chunk in batches(remaining, args.batch_size):
            by_hash = {hashlib.sha256(row["retrieval_text"].encode()).hexdigest(): row for row in chunk}
            pending = {digest: row for digest, row in by_hash.items() if digest not in vectors}
            if pending:
                fresh = embeddings(service, list(pending.values()))
                with cache.open("a", encoding="utf-8") as target:
                    for digest, vector in zip(pending, fresh, strict=True):
                        target.write(json.dumps([digest, vector], separators=(",", ":")) + "\n")
                        vectors[digest] = vector
                        generated += 1
            with conn.transaction():
                for row in chunk:
                    digest = hashlib.sha256(row["retrieval_text"].encode()).hexdigest()
                    store_record(conn, settings, row, vectors[digest])
                    inserted += 1
            if inserted % (args.batch_size * 10) == 0:
                print(f"Embedded {generated} new vectors. Committed {inserted} rows this run.", flush=True)
        count, dimensions = conn.execute(
            """SELECT count(*),count(*) FILTER(WHERE extensions.vector_dims(embedding)=768)
               FROM aura.historical_tickets WHERE kb_version=%s AND embedding_config=%s""", profile,
        ).fetchone()
        if count == len(rows) and dimensions == count:
            conn.execute(
                """UPDATE aura.kb_imports SET completed_at=coalesce(completed_at,now())
                   WHERE kb_version=%s AND embedding_config=%s""", profile,
            )
        print(f"Real embeddings generated: {generated}. Verified stored rows: {count}/{len(rows)}. Valid dimensions: {dimensions}.")
        if count != len(rows) or dimensions != count:
            raise SystemExit("KB remains unpublished because ingestion is incomplete.")


if __name__ == "__main__":
    try:
        main()
    except (psycopg.Error, ModelUnavailable, *TRANSPORT_ERRORS) as error:
        raise SystemExit(f"Ingestion stopped ({getattr(error, 'code', type(error).__name__)}). "
                         "Committed batches can be resumed.") from None
