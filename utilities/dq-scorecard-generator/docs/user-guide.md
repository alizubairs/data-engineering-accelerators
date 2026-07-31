# User Guide — DQ Scorecard Generator

## Who this is for

Data delivery leads and DQ stewards who already profile files with DEA-004 and need a
business-facing, trending health report; platform engineers wiring a portfolio-level DQ gate
into CI.

## Prerequisites

- Python 3.10+ (no other runtime dependencies).
- One or more DEA-004 profile JSONs (`data-profile file.csv --format json --output p.json`).
  Tip: run DEA-004 with `--checks` so the scorecard's validity dimension is available.

## Quick start

```bash
mkdir -p profiles
data-profile landing/customers.csv --checks dq_rules.json --format json \
  --output profiles/customers.json
data-profile landing/orders.csv --checks dq_rules.json --format json \
  --output profiles/orders.json

dq-scorecard profiles/ --history dq_history.jsonl
```

First run shows `•` (no prior data); every later run shows deltas and sparklines.

## Understanding the score

Each dimension scores 0–100. The overall is a weighted mean of the **available** dimensions —
if validity is N/A (checks not run), its weight is redistributed, so you are never punished
for a dimension you can't measure, and never flattered by a fake 100.

| Dimension | Driven by | How to improve |
|-----------|-----------|----------------|
| Completeness | mean null % across columns | fix upstream null feeds; use `exclude_columns` for legitimately-sparse columns |
| Uniqueness | distinct/(rows−nulls) on key columns | configure `datasets.<source>.key_columns`; dedupe at source |
| Validity | DEA-004 violation count × penalty | run profiles with `--checks`; fix or re-baseline rules |
| Conformity | malformed rows / physical rows | fix delimiter/quoting issues in the supplier extract |
| Freshness | profile-file age vs `max_age_hours` | re-profile on every landing; alert on stale feeds |

Grades default to A ≥ 95, B ≥ 85, C ≥ 70, D ≥ 50, F < 50. Override via `grade_bands`
(e.g. RAG: `[[85,"Green"],[60,"Amber"],[0,"Red"]]`).

## Trend tracking

Pass `--history dq_history.jsonl` on every run. The file is append-only JSONL — commit it to
git for an auditable score history. Use `--no-append` for experiments so a what-if run does
not pollute the trend. Corrupt lines are skipped, never fatal.

## The weekly exec one-pager

```bash
dq-scorecard profiles/ --config scorecard_config.json \
  --history dq_history.jsonl --format html --output scorecard.html
```

The HTML is fully self-contained (inline CSS, no JS/CDN) so it renders in Outlook. Hover any
dimension cell for the underlying detail.

## CI gating

```bash
dq-scorecard profiles/ --history dq_history.jsonl --fail-under 80
```

Exit 2 fails the build when the portfolio slips below 80. Start with a threshold slightly
below your current score and ratchet it up as quality improves.

## GenAI commentary

`--ai` with `ANTHROPIC_API_KEY` set (and `pip install ".[genai]"`) prepends a Claude-written
executive summary. Only dataset names, scores, grades, and deltas leave your machine. Without
a key, a deterministic template summary is used — output shape is identical.

## Troubleshooting

| Symptom | Cause / fix |
|---------|-------------|
| `error: ...not a DEA-004 profile` | The JSON isn't a `--format json` DEA-004 output; regenerate it |
| Uniqueness always N/A | No `key_columns` configured and no candidate key detected — add config |
| Freshness always N/A | Set `max_age_hours` in the config |
| Validity always N/A | Profiles were built without `--checks` |
| Score dropped after adding checks | Expected: validity is now measured; re-baseline `--fail-under` |
