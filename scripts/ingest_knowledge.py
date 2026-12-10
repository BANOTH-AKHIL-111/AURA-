"""Ingest only the prepared KB partition, with resumable real embedding calls."""
import argparse
import hashlib
import json
import os
import random
import re
import time
from collections import deque
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from google.genai import errors
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.types.json import Jsonb

from backend.app.core.config import load_settings
from backend.app.core.transport import TRANSPORT_ERRORS
from backend.app.services.analysis import Gemini, ModelUnavailable, checked_vector
from scripts.provision_runtime import project_admin_options

DETAILS = ("ticket_type", "impact", "urgency", "affected_users", "symptoms", "network_logs", "system_logs",
           "application_logs", "hardware_logs", "resolved_at", "resolution_time_minutes", "data_source",
           "label_source", "scenario_group_id", "is_synthetic")


EMBED_RPM = 50
EMBED_TPM = 20_000
RETRYABLE = {408, 429, 500, 502, 503, 504}


def token_budget(text):
    # Budget a token for every UTF-8 byte plus per-input overhead.
    return len(text.encode("utf-8")) + 32


def batches(items, size):
    chunk = []
    tokens = 0
    for row in items:
        cost = token_budget(row["retrieval_text"])
        if cost > EMBED_TPM:
            raise SystemExit("A retrieval input exceeds the embedding token budget.")
        if chunk and (len(chunk) == size or tokens + cost > EMBED_TPM):
            yield chunk
            chunk, tokens = [], 0
        chunk.append(row)
        tokens += cost
    if chunk:
        yield chunk


class EmbeddingBudget:
    def __init__(self):
        self.window = deque()

    def reserve(self, texts):
        # Count each input independently even if the SDK sends a single batch request.
        requests, tokens = len(texts), sum(map(token_budget, texts))
        if not 0 < requests <= EMBED_RPM or tokens > EMBED_TPM:
            raise ValueError("Embedding batch exceeds the configured minute budget.")
        while True:
            now = time.monotonic()
            while self.window and now - self.window[0][0] >= 60:
                self.window.popleft()
            if (requests + sum(entry[1] for entry in self.window) <= EMBED_RPM
                    and tokens + sum(entry[2] for entry in self.window) <= EMBED_TPM):
                self.window.append((now, requests, tokens))
                return
            time.sleep(max(0.05, self.window[0][0] + 60 - now))


def daily_quota(error):
    details = json.dumps(getattr(error, "details", None), default=str)
    description = (str(getattr(error, "message", "")) + " " + details).lower()
    return bool(re.search(r"per.?day|daily|requests/day|/day|\brpd\b", description))


def retry_delay(error, attempt):
    response = getattr(error, "response", None)
    retry_after = response.headers.get("Retry-After", "") if response is not None else ""
    details = json.dumps(getattr(error, "details", None), default=str)
    values = [float(retry_after)] if retry_after.isdecimal() else []
    values.extend(float(value) for value in re.findall(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', details))
    hint = max(values, default=0)
    if hint > 120:
        raise ModelUnavailable("embedding_provider_cooldown") from None
    base = 30 if getattr(error, "code", None) == 429 else 2
    return max(hint, base * 2**attempt) + random.uniform(0, 1)


def embeddings(client, pending, budget):
    texts = [row["retrieval_text"] for row in pending]
    for attempt in range(3):
        budget.reserve(texts)
        try:
            return client.embeddings(texts, timeout_ms=15000)
        except (errors.APIError, *TRANSPORT_ERRORS) as error:
            code = getattr(error, "code", None)
            if code == 429 and daily_quota(error):
                raise ModelUnavailable("embedding_daily_quota_exhausted") from None
            if attempt == 2 or (code is not None and code not in RETRYABLE):
                raise ModelUnavailable("embedding_quota_or_provider_failure") from None
            delay = retry_delay(error, attempt)
            print(f"Embedding call interrupted ({code or 'transport'}); retrying in {delay:.1f}s.", flush=True)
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


def operator_connection(local, settings):
    if local:
        return "postgresql://postgres@127.0.0.1:55431/postgres"
    env = dotenv_values(".env")
    ref = settings.supabase_url.removeprefix("https://").split(".")[0]
    if importer := env.get("SUPABASE_INGEST_DATABASE_URL"):
        params = conninfo_to_dict(importer)
        host = params.get("host", "")
        user = params.get("user", "")
        if not ref or not host.endswith(".pooler.supabase.com") or user != f"aura_ingest.{ref}":
            raise SystemExit("Use the dedicated project's aura_ingest Session pooler connection.")
        if params.get("port", "5432") != "5432":
            raise SystemExit("The operator requires the Session pooler on port 5432.")
        if params.get("sslmode") not in {"verify-ca", "verify-full"}:
            params["sslmode"] = "require"
        return make_conninfo(**params)
    if admin := env.get("SUPABASE_ADMIN_DATABASE_URL"):
        try:
            return make_conninfo(**project_admin_options(admin, ref))
        except ValueError as error:
            raise SystemExit(str(error)) from None
    raise SystemExit("Configure the dedicated project importer or admin DSN in the ignored .env.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch-size", type=int, default=12, choices=range(1, 33), metavar="1–32")
    parser.add_argument("--directory", type=Path, default=Path("dataset/processed"))
    parser.add_argument("--limit-new", type=int, default=None, help="Bound new calls while debugging. Keeps KB unpublished.")
    parser.add_argument("--local", action="store_true", help="Use the disposable pgvector test database on port 55431.")
    parser.add_argument("--cached-only", action="store_true", help="Import cached vectors without making provider calls.")
    args = parser.parse_args()
    settings = load_settings()
    if not settings.embedding_model:
        raise SystemExit("Verify EMBEDDING_MODEL before ingestion.")
    operator = operator_connection(args.local, settings)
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
    with psycopg.connect(operator, autocommit=True, connect_timeout=8) as conn:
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
        if args.cached_only:
            remaining = [
                row for row in remaining if hashlib.sha256(row["retrieval_text"].encode()).hexdigest() in vectors
            ]
        if args.limit_new is not None:
            remaining = remaining[:max(args.limit_new, 0)]
        print(f"Prepared {len(rows)} KB rows, already stored {len(known)}, now processing {len(remaining)}.", flush=True)
        service = Gemini(settings)
        budget = EmbeddingBudget()
        generated = 0
        inserted = 0
        for chunk in batches(remaining, args.batch_size):
            by_hash = {hashlib.sha256(row["retrieval_text"].encode()).hexdigest(): row for row in chunk}
            pending = {digest: row for digest, row in by_hash.items() if digest not in vectors}
            if pending:
                fresh = embeddings(service, list(pending.values()), budget)
                with cache.open("a", encoding="utf-8") as target:
                    for digest, vector in zip(pending, fresh, strict=True):
                        target.write(json.dumps([digest, vector], separators=(",", ":")) + "\n")
                        vectors[digest] = vector
                        generated += 1
                    target.flush()
                    os.fsync(target.fileno())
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
        imported_ids = {row[0] for row in conn.execute(
            """SELECT ticket_id FROM aura.historical_tickets
               WHERE kb_version=%s AND embedding_config=%s""", profile,
        )}
        complete = count == len(rows) and dimensions == count and imported_ids == ids
        if complete:
            conn.execute(
                """UPDATE aura.kb_imports SET completed_at=coalesce(completed_at,now())
                   WHERE kb_version=%s AND embedding_config=%s""", profile,
            )
        print(f"Real embeddings generated: {generated}. Verified stored rows: {count}/{len(rows)}. Valid dimensions: {dimensions}.")
        if not complete:
            print("KB remains unpublished because ingestion is incomplete.")
            if not args.cached_only:
                raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit("Ingestion interrupted. Committed batches and flushed vector cache can be resumed.") from None
    except (psycopg.Error, ModelUnavailable, *TRANSPORT_ERRORS) as error:
        raise SystemExit(f"Ingestion stopped ({getattr(error, 'code', type(error).__name__)}). "
                         "Committed batches can be resumed.") from None
