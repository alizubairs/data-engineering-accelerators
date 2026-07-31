# DQ Scorecard Generator (DEA-005)

Executive data quality scorecard with trend tracking, built directly on the JSON baselines
produced by the [Data Profiling Framework (DEA-004)](../data-profiling-framework/). Zero
mandatory dependencies, one CLI call, CI gate included.

## Problem

DQ effort is invisible to the business. Profilers produce per-file technical reports; nobody
hand-builds a consistent, trending, exec-facing view of estate health — so DQ funding stays
reactive. This tool turns the profile JSONs you already generate in CI into a graded, trending
scorecard executives will actually read.

## What it does

- Scores each dataset across five DQ dimensions computed purely from DEA-004 profile output:
  **completeness** (null rates), **uniqueness** (key-column distinct ratios), **validity**
  (DQ check violations), **conformity** (malformed rows), **freshness** (profile age vs budget).
- Weighted overall score (0–100) and letter grade (A–F) per dataset, plus a row-weighted
  portfolio score. Unavailable dimensions are N/A and renormalised — never silently zero.
- **Trend tracking** via an append-only JSONL history file: run-over-run deltas (▲ ▼ ─) and
  unicode sparklines of the last 10 runs.
- Renders **Markdown**, **self-contained HTML** (inline CSS, email-able), or **JSON**.
- `--fail-under SCORE` exits 2 when the portfolio drops below threshold — a CI regression gate.
- Optional `--ai` executive commentary via Claude; degrades to a deterministic template
  without an API key. Only scores/grades/names are sent, never data or column statistics.

## Architecture

```
DEA-004 profiles/*.json ─▶ loader ─▶ scoring ─▶ report (md/html/json)
                                      │  ▲
                            history.jsonl (trends)
```

Stdlib-only, clean separation: `loader` (I/O + validation), `scoring` (pure functions),
`history` (JSONL state), `report` (pure renderers), `genai` (optional), `cli` (orchestration).

## Install

```bash
cd utilities/dq-scorecard-generator
pip install .              # zero runtime dependencies
pip install ".[genai]"     # optional Claude commentary
pip install ".[dev]"       # pytest + ruff
```

Or run without installing: `PYTHONPATH=src python3 -m dq_scorecard.cli profiles/`

## Configuration (optional JSON)

```json
{
  "weights": {"completeness": 0.3, "uniqueness": 0.2, "validity": 0.25,
              "conformity": 0.15, "freshness": 0.1},
  "grade_bands": [[95, "A"], [85, "B"], [70, "C"], [50, "D"], [0, "F"]],
  "penalty_per_violation": 5.0,
  "max_age_hours": 26,
  "exclude_columns": ["_etl_loaded_at"],
  "datasets": {"customers.csv": {"key_columns": ["customer_id"]}}
}
```

All keys optional; partial `weights` merge with defaults.

## Usage

```bash
# Profile your files first (DEA-004), keeping JSON baselines
data-profile customers.csv --format json --output profiles/customers.json

# Score the estate
dq-scorecard profiles/
dq-scorecard profiles/ --config scorecard_config.json --history dq_history.jsonl
dq-scorecard profiles/ --format html --output scorecard.html   # email-able one-pager
dq-scorecard profiles/ --fail-under 80                          # CI gate (exit 2)
dq-scorecard profiles/ --history dq_history.jsonl --no-append   # dry run, no snapshot
dq-scorecard profiles/ --ai                                     # GenAI commentary
```

## Sample output (Markdown)

```
# Data Quality Scorecard

## Portfolio: **91.25 / 100 (Grade B)** ▲ +2.25 `▆▇`

| Dataset       | Rows  | Score | Grade | Trend | Δ     | History |
|---------------|------:|------:|:-----:|:-----:|------:|---------|
| customers.csv | 1,234 | 91.25 | B     | ▲     | +2.25 | `▆▇`    |
```

## Exit codes

0 success · 1 usage/parse/config error · 2 `--fail-under` breached.

## Limitations

- Uniqueness needs configured `key_columns` (or a DEA-004-detected candidate key); composite
  keys are not evaluated jointly.
- Freshness uses profile-file mtime, not source-data timestamps.
- Validity is a violation-count deduction; it does not weight violation severity.
- History is JSONL — fine for thousands of snapshots, not millions.

## Future enhancements

Stability dimension from profile drift; SQLite history backend; Power BI CSV export of
history; composite-key uniqueness; severity-weighted validity.
