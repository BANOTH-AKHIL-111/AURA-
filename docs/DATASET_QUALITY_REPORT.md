# Dataset quality report

The Phase 2 preparation script read the original Parquet with PyArrow and wrote ignored JSONL and Parquet partitions using Pandas. Source SHA-256 is `246aaa4266e9ebbd027e2352254871c9fad4143895a28ba351d3a14d2860f3c1`.

| Measurement | Actual count |
|---|---:|
| Original incidents and unique source IDs | 745 |
| Source incidents with diagnostics and resolution steps | 745 |
| Empty source application lists | 18 |
| Additional explicitly synthetic incidents | 1,200 |
| Valid rows after processing | 1,945 |
| Exact duplicates removed | 0 |
| Knowledge base | 1,556 |
| Held out | 389 |
| Shared groups across splits | 0 |
| KB few-shot examples selected | 4 |
| Rows without a supported taxonomy mapping | 676 |

Source priority values were high (249), medium (254), low (242). Original priority values are preserved in provenance, and standardized priority is null when the original impact/urgency facts and approved P1–P4 mapping are absent. Source resolution timestamps remain null. Generated health, status and log entries are explicitly synthetic.

Near-duplicate families are grouped before the split using curated family membership and normalized token-set similarity. Normalized intake excludes root causes, resolutions and post-intake diagnostics from embedding text. Redaction is pattern-based and requires additional review before handling real enterprise tickets. The split is a KB/evaluation partition. Generated labels and source heuristics are distinct from independent reviewer judgments.

Run `python -m scripts.prepare_dataset` from the repository root. Raw files, processed records and embedding caches are excluded from Git and the Docker image.

The hosted import checkpoint contains 928 of 1,556 KB rows, all verified at 768 dimensions. A resume request for the remaining 628 returned HTTP 429 with an explicit daily-quota violation, so the importer stopped. The profile remains inactive. The current exact Top-5 check returned descending scores of 1.00000, 0.95773, 0.94591, 0.94563 and 0.94442 for a known mouse case. Exactly 0.85 qualifies. The importer budgets up to 50 embedding inputs and an estimated 20,000 input tokens per rolling minute, retries transient errors with bounded exponential backoff, and validates the expected ID set and dimensions before activation.

Source attribution is Alexander Meau, MIT. [Dataset card](https://huggingface.co/datasets/ameau01/synthetic-it-support-tickets).
