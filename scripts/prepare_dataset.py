"""Normalize the local source and generate grouped, redacted synthetic data."""
import argparse
import hashlib
import itertools
import json
import random
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from backend.app.core.rules import TAXONOMY, priority, redact, retrieval_text, valid_pair
from scripts.scenarios import SCENARIOS

SOURCE = "ameau01/synthetic-it-support-tickets"
ENVIRONMENTS = ["Windows workstation", "managed laptop", "shared workstation", "office client",
                "remote workstation"]
TIME_CONTEXTS = ["at first sign-in", "after starting the morning shift", "during ordinary daytime use",
                 "during a scheduled service window"]
APP = {
    "Network": "Network access", "Hardware": "Endpoint devices", "Operating System": "Windows",
    "Software": "Workstation software", "Access Management": "Identity portal", "Email": "Mail client",
    "Database": "Reporting service", "Server": "Internal application", "Security": "Security console",
    "Storage": "Workspace storage", "Cloud Services": "Cloud workspace", "Collaboration": "Collaboration client",
}
LOG_TYPE = {"Network": "network_logs", "Hardware": "hardware_logs", "Operating System": "system_logs",
            "Software": "application_logs", "Server": "system_logs", "Database": "application_logs",
            "Email": "application_logs", "Storage": "system_logs", "Collaboration": "application_logs",
            "Cloud Services": "application_logs", "Access Management": "application_logs", "Security": "system_logs"}


def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items() if k not in {"performed_by", "user_group"}}
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, str):
        return redact(value)
    return value


def normalize_time(value):
    if not value:
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result.astimezone(timezone.utc).isoformat() if result.tzinfo else None
    except ValueError:
        return None


def heuristic_label(title):
    description = title.casefold()
    rules = [(r"\b(mouse|pointer)\b", "Hardware", "Mouse"), (r"\bprinter\b", "Hardware", "Printer"),
             (r"\bkeyboard\b", "Hardware", "Keyboard"), (r"\bdns\b", "Network", "DNS"),
             (r"\b(?:wi-fi|wifi|wireless)\b", "Network", "Wi-Fi"), (r"\b(?:lockout|locked out)\b", "Access Management", "Account lockout"),
             (r"\b(?:crash|crashes)\b", "Software", "Application crash")]
    matches = [(category, subtype) for pattern, category, subtype in rules if re.search(pattern, description)]
    return matches[0] if len(matches) == 1 else (None, None)


def original_rows(records, source_hash):
    counts = Counter()
    rows = []
    for record in records:
        ticket = record.get("ticket") or {}
        rid = record.get("record_id")
        title = redact(ticket.get("submitted_title"), 200)
        description = redact(ticket.get("submitted_description"))
        if not rid or not title or not description:
            counts["missing_required_source_fields"] += 1
            continue
        category, subtype = heuristic_label(title)
        apps = [redact(application, 120) for application in ticket.get("applications") or []]
        raw_priority = ticket.get("priority")
        normalized_priority = str(raw_priority or "").strip().upper()
        steps = clean((record.get("resolution") or {}).get("steps") or [])
        diagnostic = clean(record.get("diagnostics"))
        if record.get("status") != "closed" or not steps:
            counts["unconfirmed_source_resolutions"] += 1
            continue
        row = {
            "ticket_id": "AM-" + hashlib.sha256(str(rid).encode()).hexdigest()[:18],
            "ticket_type": record.get("record_type"), "title": title, "description": description,
            "category": category, "subcategory": subtype, "priority": normalized_priority
            if normalized_priority in {"P1", "P2", "P3", "P4"} else None,
            "impact": None, "urgency": None, "affected_users": None, "application": apps[0] if apps else None,
            "environment": redact((ticket.get("environment") or {}).get("platform"), 120) or None,
            "assignment_group": None, "symptoms": None, "status": "resolved",
            "root_cause": redact(record.get("root_cause")) or None, "diagnostics": diagnostic,
            "resolution_steps": steps, "created_at": normalize_time(ticket.get("submitted_at")), "resolved_at": None,
            "resolution_time_minutes": None, "correspondence": clean(record.get("correspondence")),
            "network_logs": None, "hardware_logs": None, "application_logs": None, "system_logs": None,
            "data_source": SOURCE, "label_source": "title_heuristic" if category else "unknown",
            "is_synthetic": True, "scenario_group_id": None,
            "provenance": {"dataset": SOURCE, "license": "MIT", "author": "Alexander Meau",
                           "file_sha256": source_hash, "raw_priority": raw_priority, "raw_status": record["status"]},
        }
        rows.append(row)
    return rows, counts


def synthetic_rows():
    rows = []
    base = datetime(2025, 1, 1, 9, tzinfo=timezone.utc)
    for category_index, (category, scenarios) in enumerate(SCENARIOS.items(), 1):
        for scenario_index, (subcategory, symptom, observed, cause, advice) in enumerate(scenarios, 1):
            assert valid_pair(category, subcategory)
            group = f"SYN-{category_index:02}-{scenario_index:02}"
            for variant, (environment, timing) in enumerate(itertools.product(ENVIRONMENTS, TIME_CONTEXTS), 1):
                impact = ("low", "medium", "high")[(variant + scenario_index) % 3] if category != "Hardware" else "low"
                urgency = ("low", "medium", "high")[variant % 3]
                created = base + timedelta(days=(category_index - 1) * 25 + variant, hours=scenario_index)
                duration = 12 + ((variant * 19 + scenario_index * 31) % 150)
                diag = {key: None for key in LOG_TYPE.values()}
                diag[LOG_TYPE[category]] = [{"synthetic": True, "level": "warning", "observation": observed}]
                rows.append({
                    "ticket_id": f"{group}-{variant:02}", "ticket_type": "incident",
                    "title": f"{symptom.capitalize()} on {environment}",
                    "description": f"On the {environment}, {symptom} {timing}. Visible observation: {observed}.",
                    "category": category, "subcategory": subcategory, "priority": priority(impact, urgency),
                    "impact": impact, "urgency": urgency,
                    "affected_users": {"low": 1, "medium": 4, "high": 20}[impact],
                    "application": APP[category], "environment": environment, "assignment_group": "Service Desk",
                    "symptoms": [symptom, observed], "status": "resolved", "root_cause": cause,
                    "diagnostics": {"synthetic": True, "observed": observed},
                    "resolution_steps": [advice, "An authorized analyst verified normal service in the affected environment."],
                    "created_at": created.isoformat(), "resolved_at": (created + timedelta(minutes=duration)).isoformat(),
                    "resolution_time_minutes": duration, "correspondence": None, **diag,
                    "data_source": "aura_synthetic_v1", "label_source": "curated_scenario_author",
                    "is_synthetic": True, "scenario_group_id": group,
                    "provenance": {"generator": "aura_synthetic_v1", "family": group, "variant": variant},
                })
    return rows


def split_rows(rows):
    parents = list(range(len(rows)))
    seen = {}
    seen_family = {}
    tokens = []
    inverse = defaultdict(list)
    kept = []
    duplicate = 0
    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index
    for row in rows:
        snapshot = " ".join(re.findall(r"[a-z0-9]+", (row["title"] + " " + row["description"]).casefold()))
        if snapshot in seen:
            duplicate += 1
            continue
        index = len(kept)
        seen[snapshot] = index
        kept.append(row)
        if row["scenario_group_id"]:
            previous = seen_family.setdefault(row["scenario_group_id"], index)
            parents[root(index)] = root(previous)
        words = set(snapshot.split())
        overlap = Counter(old for word in words for old in inverse[word])
        for old, shared in overlap.items():
            union = len(words) + len(tokens[old]) - shared
            if union and shared / union >= 0.78:
                parents[root(index)] = root(old)
        for word in words:
            inverse[word].append(index)
        tokens.append(words)
    groups = defaultdict(list)
    for index, row in enumerate(kept):
        groups[root(index)].append(row)
    rng = random.Random(113)
    strata = defaultdict(list)
    for members in groups.values():
        label = Counter(row["category"] or "Unclassified" for row in members).most_common(1)[0][0]
        strata[label].append(members)
    kb, held = [], []
    for stratum in strata.values():
        rng.shuffle(stratum)
        wanted = sum(map(len, stratum)) * .2
        current = 0
        for members in stratum:
            group_id = "GRP-" + hashlib.sha256(min(row["ticket_id"] for row in members).encode()).hexdigest()[:12]
            choose_held = abs(current + len(members) - wanted) < abs(current - wanted)
            for row in members:
                row["scenario_group_id"] = group_id
                row["retrieval_text"] = retrieval_text(row)
                row["few_shot"] = False
            (held if choose_held else kb).extend(members)
            if choose_held:
                current += len(members)
    assert not ({row["scenario_group_id"] for row in kb} & {row["scenario_group_id"] for row in held})
    for category in ("Hardware", "Network", "Access Management", "Software"):
        example = next((row for row in kb if row["category"] == category and row["data_source"] == "aura_synthetic_v1"), None)
        if example:
            example["few_shot"] = True
    return kb, held, duplicate


def write_partition(out, name, rows):
    with (out / f"{name}.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    # Store nested data in JSON columns consistently across original and synthetic records.
    frame = pd.DataFrame(rows)
    for column in ("diagnostics", "correspondence", "provenance", "network_logs", "hardware_logs",
                   "system_logs", "application_logs"):
        frame[column] = frame[column].map(lambda value: json.dumps(value, ensure_ascii=False) if value is not None else None)
    frame.to_parquet(out / f"{name}.parquet", engine="pyarrow", index=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("dataset/train.parquet"))
    parser.add_argument("--output", type=Path, default=Path("dataset/processed"))
    args = parser.parse_args()
    source_hash = hashlib.sha256(args.source.read_bytes()).hexdigest()
    raw = pq.read_table(args.source).to_pylist()
    original, rejected = original_rows(raw, source_hash)
    generated = synthetic_rows()
    kb, held, duplicates = split_rows(original + generated)
    args.output.mkdir(parents=True, exist_ok=True)
    write_partition(args.output, "knowledge_base", kb)
    write_partition(args.output, "held_out", held)
    stats = {
        "source_rows": len(raw), "valid_source_before_dedup": len(original), "generated_rows": len(generated),
        "valid_rows": len(kb) + len(held), "kb_rows": len(kb), "held_out_rows": len(held),
        "source_priority_counts": dict(Counter((x.get("ticket") or {}).get("priority") for x in raw)),
        "source_missing_application": sum(not (x.get("ticket") or {}).get("applications") for x in raw),
        "source_with_diagnostics": sum(bool(x.get("diagnostics")) for x in raw),
        "source_with_resolution": sum(bool((x.get("resolution") or {}).get("steps")) for x in raw),
        "source_duplicate_ids": len(raw) - len({x.get("record_id") for x in raw}),
        "exact_duplicates_removed": duplicates, "rejected": dict(rejected),
        "group_overlap": 0, "few_shot_count": sum(row["few_shot"] for row in kb),
        "unlabelled": sum(not row["category"] for row in kb + held),
        "source_sha256": source_hash,
    }
    for file, data in (("quality.json", stats), ("taxonomy.json", TAXONOMY),
                       ("few_shot.json", [row["ticket_id"] for row in kb if row["few_shot"]])):
        (args.output / file).write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
