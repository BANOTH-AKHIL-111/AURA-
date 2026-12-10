"""Evaluate real inference on prepared held-out intake, with optional independent labels and judgments."""
import argparse
import json
import statistics
from pathlib import Path
from uuid import uuid4

import psycopg
from dotenv import dotenv_values
from psycopg.types.json import Jsonb
from pydantic import SecretStr

from backend.app.core.auth import Actor
from backend.app.core.config import load_settings
from backend.app.repositories.postgres import Postgres
from backend.app.services.analysis import Gemini, run_analysis


def ratios(predictions, truth):
    if not truth:
        return {"count": 0, "accuracy": None, "precision_macro": None, "recall_macro": None, "f1_macro": None}
    labels = sorted(set(truth) | {value for value in predictions if value is not None})
    parts = []
    for label in labels:
        true = sum(actual == label and predicted == label for actual, predicted in zip(truth, predictions, strict=True))
        false_positive = predictions.count(label) - true
        false_negative = truth.count(label) - true
        precision = true / (true + false_positive) if true + false_positive else 0
        recall = true / (true + false_negative) if true + false_negative else 0
        parts.append((precision, recall, 2 * precision * recall / (precision + recall) if precision + recall else 0))
    return {"count": len(truth), "accuracy": sum(a == b for a, b in zip(truth, predictions, strict=True)) / len(truth),
            "precision_macro": statistics.fmean(part[0] for part in parts),
            "recall_macro": statistics.fmean(part[1] for part in parts),
            "f1_macro": statistics.fmean(part[2] for part in parts)}


def measure(results, reviews):
    out = {"evaluated": len(results), "classification": {}, "threshold_sensitivity": {}, "sources": {}}
    for field in ("category", "subcategory", "priority"):
        predicted, expected = [], []
        for ticket_id, result in results:
            ground = reviews.get(ticket_id, {}).get(field)
            if ground:
                expected.append(ground)
                label = result["effective_priority"] if field == "priority" else (result["classification"] or {}).get(field)
                predicted.append(label)
        out["classification"][field] = ratios(predicted, expected)
    hit_metrics = []
    judgments = 0
    for ticket_id, result in results:
        label = reviews.get(ticket_id, {})
        if "relevant_ids" not in label or result["retrieval_status"] not in {"ok", "no_matches"}:
            continue
        actual = [item["historical_ticket_id"] for item in result["evidence"]]
        ids = set(label["relevant_ids"])
        first = next((rank for rank, key in enumerate(actual, 1) if key in ids), None)
        matched = len(ids.intersection(actual))
        hit_metrics.append((matched / 5, matched / len(ids) if ids else None, 1 / first if first else 0))
        judgments += 1
    mean = lambda values: statistics.fmean(values) if values else None
    out["retrieval"] = {"judged_count": judgments, "precision_at_5": mean([row[0] for row in hit_metrics]),
                        "recall_at_5": mean([row[1] for row in hit_metrics if row[1] is not None]),
                        "mrr": mean([row[2] for row in hit_metrics])}
    for threshold in (.80, .85, .90):
        successful = strong = incorrect = judged_hits = 0
        for ticket_id, result in results:
            if result["retrieval_status"] not in {"ok", "no_matches"}:
                continue
            successful += 1
            qualified = [row["historical_ticket_id"] for row in result["evidence"] if row["score"] >= threshold]
            strong += bool(qualified)
            if "relevant_ids" in reviews.get(ticket_id, {}):
                judged_hits += len(qualified)
                incorrect += sum(key not in reviews[ticket_id]["relevant_ids"] for key in qualified)
        out["threshold_sensitivity"][str(threshold)] = {
            "successful_queries": successful, "strong_match_coverage": strong / successful if successful else None,
            "judged_qualifying_hits": judged_hits, "incorrect_match_rate": incorrect / judged_hits if judged_hits else None,
        }
    for _, result in results:
        source = result["source_type"]
        out["sources"][source] = out["sources"].get(source, 0) + 1
    completed = [r["stage_durations_ms"]["total"] for _, r in results]
    out["mean_end_to_end_latency_ms"] = mean(completed)
    out["recommendations"] = {
        field: mean([reviews[ticket_id][field] for ticket_id, _ in results if field in reviews.get(ticket_id, {})])
        for field in ("technical_relevance", "groundedness", "actionability", "citation_validity",
                      "unsupported_claims", "appropriate_escalation")
    }
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", type=Path, default=Path("dataset/processed"))
    parser.add_argument("--reviewer-labels", type=Path)
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--local", action="store_true", help="Use the isolated loopback pgvector database.")
    args = parser.parse_args()
    settings = load_settings()
    if args.local:
        settings = settings.model_copy(update={"database_url": SecretStr(
            "postgresql://aura_runtime@127.0.0.1:55431/postgres",
        )})
    if not (settings.gemini_model and settings.embedding_model and settings.database_url.get_secret_value()):
        raise SystemExit("Verify both models, configure runtime access and complete KB ingestion first.")
    rows = [json.loads(line) for line in (args.dir / "held_out.jsonl").read_text(encoding="utf-8").splitlines()]
    reviews = {}
    if args.reviewer_labels:
        reviews = {row["ticket_id"]: row for row in (
            json.loads(line) for line in args.reviewer_labels.read_text(encoding="utf-8").splitlines()
        )}
    if reviews:
        rows = [row for row in rows if row["ticket_id"] in reviews]
    else:
        rows.sort(key=lambda row: (row["data_source"] != "aura_synthetic_v1", row["category"] or ""))
        distinct = {}
        for row in rows:
            distinct.setdefault(row.get("category") or row["scenario_group_id"], row)
        rows = list(distinct.values())
    if not rows or args.limit <= 0:
        raise SystemExit("No eligible held-out evaluation rows.")
    auth = Actor(uuid4(), "analyst", "Service Desk")
    repo, ai = Postgres(settings), Gemini(settings)
    repo.open()
    try:
        with repo.connection(auth) as conn:
            if not conn.execute(
                """SELECT 1 FROM aura.kb_imports WHERE kb_version=%s AND embedding_config=%s
                   AND completed_at IS NOT NULL""", (settings.kb_version, settings.embedding_config),
            ).fetchone():
                raise SystemExit("The knowledge base has not completed ingestion.")
        results = []
        for row in rows[:args.limit]:
            outcome = run_analysis(settings, ai, repo, auth, {**row, "id": row["ticket_id"]})
            results.append((row["ticket_id"], outcome))
    finally:
        repo.close()
    summary = measure(results, reviews)
    Path(".aura-local").mkdir(exist_ok=True)
    Path(".aura-local/evaluation.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if args.record:
        admin = ("postgresql://postgres@127.0.0.1:55431/postgres" if args.local
                 else dotenv_values(".env").get("SUPABASE_ADMIN_DATABASE_URL"))
        if not admin:
            raise SystemExit("The evaluation ran locally; provide the dedicated admin DSN to record results.")
        with psycopg.connect(admin, connect_timeout=8) as conn:
            conn.execute(
                "INSERT INTO aura.evaluation_runs(protocol_version,config_id,summary) VALUES (%s,%s,%s)",
                ("held-out-v1", f"{settings.kb_version}:{settings.gemini_model}:{settings.embedding_config}", Jsonb(summary)),
            )


if __name__ == "__main__":
    main()
