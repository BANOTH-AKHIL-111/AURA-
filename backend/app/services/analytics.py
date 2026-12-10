from backend.app.repositories.postgres import list_conditions


def rate(count, total):
    return count / total if total else None


def overview(repo, actor, filters):
    conditions, values = list_conditions(filters)
    where = " AND ".join(conditions) if conditions else "true"
    with repo.connection(actor) as conn:
        totals = conn.execute(
            f"""SELECT count(*) AS total,count(*) FILTER(WHERE status<>'resolved') AS open,
                count(*) FILTER(WHERE status='resolved') AS resolved,
                count(*) FILTER(WHERE status<>'resolved' AND priority='P1') AS critical
                FROM aura.tickets t WHERE {where}""", values,
        ).fetchone()
        for label, column in (("categories", "category"), ("priorities", "priority")):
            totals[label] = conn.execute(
                f"""SELECT coalesce(t.{column},'Unassigned') AS name,count(*) AS count
                    FROM aura.tickets t WHERE {where} GROUP BY 1 ORDER BY 2 DESC,1""", values,
            ).fetchall()
        totals["recent"] = conn.execute(
            f"""SELECT id,title,left(description,160) AS issue_excerpt,status,category,priority,created_at,version FROM aura.tickets t WHERE {where}
                ORDER BY created_at DESC,id DESC LIMIT 8""", values,
        ).fetchall()
        attempts = conn.execute(
            f"""WITH latest AS (
                  SELECT DISTINCT ON(a.ticket_id) a.* FROM aura.ticket_analyses a
                  JOIN aura.tickets t ON t.id=a.ticket_id WHERE a.state='completed' AND {where}
                  ORDER BY a.ticket_id,a.attempt_no DESC
                )
                SELECT count(*) AS analyzed,count(*) FILTER(WHERE review_required) AS review_total,
                  count(*) FILTER(WHERE review_status='pending' AND t.status<>'resolved') AS needs_review,
                  count(*) FILTER(WHERE retrieval_status IN ('ok','no_matches')) AS retrieved,
                  count(*) FILTER(WHERE EXISTS(SELECT FROM aura.retrieved_evidence e WHERE e.analysis_id=a.id
                                               AND e.qualifies)) AS strong,
                  count(*) FILTER(WHERE source_type='historical_grounded') AS grounded,
                  count(*) FILTER(WHERE source_type='tentative_ai') AS tentative,
                  avg((stage_durations_ms->>'total')::double precision)
                    FILTER(WHERE recommended_at IS NOT NULL) AS recommendation_latency_ms
                FROM latest a JOIN aura.tickets t ON t.id=a.ticket_id""", values,
        ).fetchone()
        totals.update(needs_review=attempts["needs_review"], review_rate=rate(attempts["review_total"], attempts["analyzed"]),
                      match_coverage=rate(attempts["strong"], attempts["retrieved"]),
                      sources={"historical_grounded": attempts["grounded"], "tentative_ai": attempts["tentative"]},
                      recommendation_latency_ms=attempts["recommendation_latency_ms"])
        totals["feedback_distribution"] = {}
        if actor.analyst:
            totals["feedback_distribution"] = {
                row["rating"]: row["count"] for row in conn.execute(
                    f"""SELECT rating,count(*) FROM aura.analyst_feedback f
                        JOIN aura.tickets t ON t.id=f.ticket_id WHERE ({where}) AND rating IS NOT NULL GROUP BY 1""",
                    values,
                ).fetchall()
            }
        return totals


def summarize_mttr(rows, approved):
    result = {method: {"count": 0, "mttr_minutes": None} for method in ("manual", "ai_assisted")}
    for row in rows:
        result[row["handling_method"]] = {"count": row["count"], "mttr_minutes": row["mean_minutes"]}
    baseline = result["manual"]["mttr_minutes"]
    assisted = result["ai_assisted"]["mttr_minutes"]
    comparable = approved and baseline is not None and assisted is not None and baseline > 0
    result.update(comparable=comparable, improvement_percent=(baseline - assisted) * 100 / baseline if comparable else None)
    return result


def mttr(repo, actor, date_from, date_to, comparison_group_id):
    conditions = ["status='resolved'", "resolved_at>=created_at"]
    values = []
    if date_from:
        conditions.append("resolved_at>=%s")
        values.append(date_from)
    if date_to:
        conditions.append("resolved_at<%s")
        values.append(date_to)
    if comparison_group_id:
        conditions.append("comparison_group_id=%s")
        values.append(comparison_group_id)
    where = " AND ".join(conditions)
    with repo.connection(actor) as conn:
        rows = conn.execute(
            f"""SELECT handling_method,count(*),avg(extract(epoch FROM resolved_at-created_at)/60)::float8 AS mean_minutes
                FROM aura.tickets WHERE {where} GROUP BY handling_method""", values,
        ).fetchall()
    groups = {group.strip() for group in repo.settings.approved_comparison_groups.split(",") if group.strip()}
    return summarize_mttr(rows, comparison_group_id in groups)
