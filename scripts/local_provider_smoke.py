"""Use a disposable local pgvector database and real Gemini with synthetic intake."""
import argparse
import json
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg.conninfo import conninfo_to_dict
from pydantic import SecretStr

from backend.app.core.auth import Actor
from backend.app.core.config import load_settings
from backend.app.repositories.postgres import Postgres
from backend.app.services.analysis import Gemini, run_analysis
from evals.run import measure
from scripts.ingest_knowledge import store_record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin", default="postgresql://postgres@127.0.0.1:55431/postgres")
    parser.add_argument("--runtime", default="postgresql://aura_runtime@127.0.0.1:55431/postgres")
    parser.add_argument("--known-only", action="store_true")
    args = parser.parse_args()
    if any(conninfo_to_dict(dsn).get("host") not in {"127.0.0.1", "localhost"} for dsn in (args.admin, args.runtime)):
        raise SystemExit("The provider smoke runner is restricted to a loopback database.")
    settings = load_settings().model_copy(update={
        "database_url": SecretStr(args.runtime), "kb_version": f"provider-smoke-{uuid4()}",
    })
    profile = settings.kb_version, settings.embedding_config
    rows = [json.loads(line) for line in Path("dataset/processed/knowledge_base.jsonl").read_text(encoding="utf-8").splitlines()]
    held = [json.loads(line) for line in Path("dataset/processed/held_out.jsonl").read_text(encoding="utf-8").splitlines()]
    synthetic = [row for row in rows if row["data_source"] == "aura_synthetic_v1"]
    wanted = [("Hardware", "Mouse"), ("Network", "DNS"), ("Access Management", "Account lockout"),
              ("Software", "Application crash"), ("Database", "Connectivity"), ("Email", "Delivery")]
    selected = [next(row for row in synthetic if (row["category"], row["subcategory"]) == pair) for pair in wanted]
    ai = Gemini(settings)
    vectors = ai.embeddings([row["retrieval_text"] for row in selected])
    with psycopg.connect(args.admin) as conn:
        conn.execute("INSERT INTO aura.kb_imports VALUES (%s,%s,'local-smoke',%s,now())", (*profile, len(selected)))
        for row, vector in zip(selected, vectors, strict=True):
            store_record(conn, settings, {**row, "ticket_id": f"SMK-{settings.kb_version[-12:]}-{row['ticket_id']}"}, vector)
    analyst = Actor(uuid4(), "analyst", "Service Desk")
    repo = Postgres(settings)
    repo.open()
    try:
        strong = selected[0]
        examples = [
            ("Known-case provider smoke", {"title": strong["title"], "description": strong["description"],
                "application": strong["application"], "symptoms": strong["symptoms"], "impact": "low", "urgency": "medium"}),
            ("Weak-match provider smoke", {"title": "Calendar schedule labels shifted",
                "description": "Only calendar dates appear in a different locale after travel. Manual notes are unchanged."}),
            ("Ambiguous provider smoke", {"title": "Intermittent database export failure",
                "description": "Database exports fail in one environment. Other users report a lag in a different environment."}),
        ]
        smoke = {}
        for name, ticket in examples[:1] if args.known_only else examples:
            result = run_analysis(settings, ai, repo, analyst, {**ticket, "id": str(uuid4())})
            smoke[name] = compact(result)
        held_out = []
        for category in (() if args.known_only else ("Hardware", "Network", "Collaboration")):
            ticket = next(row for row in held if row["category"] == category and row["data_source"] == "aura_synthetic_v1")
            assert ticket["scenario_group_id"] not in {row["scenario_group_id"] for row in selected}
            result = run_analysis(settings, ai, repo, analyst, {**ticket, "id": ticket["ticket_id"]})
            held_out.append((ticket["ticket_id"], result))
        output = {"generation_model": settings.gemini_model, "embedding_model": settings.embedding_model,
                  "local_vectors": len(vectors), "dimensions": settings.embedding_dimensions, "smoke": smoke,
                  "unjudged_held_out_sample": measure(held_out, {}),
                  "held_out_cases": [compact(result) for _, result in held_out]}
        Path(".aura-local").mkdir(exist_ok=True)
        report = "provider-grounded.json" if args.known_only else "provider-smoke.json"
        (Path(".aura-local") / report).write_text(json.dumps(output, indent=2), encoding="utf-8")
        print(json.dumps(output, indent=2))
    finally:
        repo.close()


def compact(result):
    classification = result["classification"]
    return {"source": result["source_type"], "classification": classification["category"] if classification else None,
            "priority": result["effective_priority"], "review_required": result["review_required"],
            "top_scores": [round(row["score"], 5) for row in result["evidence"]],
            "cited_count": sum(row["cited"] for row in result["evidence"]),
            "reasons": result["reason_codes"], "timings_ms": result["stage_durations_ms"]}


if __name__ == "__main__":
    main()
