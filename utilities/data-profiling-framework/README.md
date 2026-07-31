# Data Profiling Framework (DEA-004)

Single-pass, zero-dependency CSV/TSV data profiler with JSON-configurable data quality checks, a CI exit-code gate, and an optional GenAI executive narrative.

## Problem

Every migration, pipeline build, or vendor-file onboarding starts with "what does this data actually look like?" — and today that answer comes from throwaway notebooks, ad-hoc SQL, or nothing at all. Results aren't repeatable, thresholds aren't versioned, and nothing fails the build when a supplier file degrades.

## What It Does

- **Profiles** any delimited file in one streaming pass: inferred type (int/float/bool/date/datetime/string), null %, distinct count, min/max, mean/std-dev, string lengths, top-N values, candidate-key detection, malformed-row count.
- **Checks** the profile against a versioned JSON rules file (`not_null`, `unique`, `expected_type`, `max_null_pct`, `min_distinct`, `max_distinct`, `allowed_values`, `min_rows`, `max_rows`, `require_columns`, `max_malformed_rows`).
- **Gates** CI: `--fail-on-violations` exits 2 when any rule fails.
- **Reports** as Markdown (human review), JSON (diffable baseline), or CSV (DQ evidence).
- **Narrates** (optional): `--ai` + `ANTHROPIC_API_KEY` gets a Claude-written executive summary; without a key it degrades to a deterministic template. Only aggregate statistics are sent — never raw values.

## Architecture

```
file.csv ─► profiler.py (one streaming pass) ─► models.py (TableProfile)
                │ inference.py (type inference)      │
                                        ┌────────────┼────────────┐
                                    checks.py    report.py     genai.py
                                    (rule engine) (md/json/csv) (optional)
                                        │
                                    CLI exit code (CI gate)
```

Stdlib only; constant memory except a capped distinct tracker (default 100k values/column, overflow flagged).

## Install

```bash
cd utilities/data-profiling-framework
pip install .            # core, zero dependencies
pip install .[genai]     # optional Claude narrative
```

## Usage

```bash
data-profile data.csv                                  # Markdown profile to stdout
data-profile data.tsv --format json --output base.json # machine-readable baseline
data-profile data.csv --checks dq_rules.json --fail-on-violations   # CI gate
data-profile data.csv --no-samples                     # suppress raw values (PII)
data-profile data.csv --ai                             # GenAI executive summary
```

Checks config example (`dq_rules.json`):

```json
{
  "table": {"min_rows": 1, "max_malformed_rows": 0},
  "require_columns": ["customer_id"],
  "columns": {
    "customer_id": {"not_null": true, "unique": true, "expected_type": "int"},
    "email": {"max_null_pct": 5.0},
    "status": {"allowed_values": ["ACTIVE", "CLOSED"]}
  }
}
```

## Sample Output

```markdown
# Data Profile: `demo.csv`

- Rows: **4** · Columns: **5** · Malformed rows: **0**
- Candidate key column(s): **id, name**

| # | Column | Type | Nulls | Null % | Distinct | Min | Max | Mean | Std Dev | Key? |
|---|--------|------|-------|--------|----------|-----|-----|------|---------|------|
| 0 | `id` | int | 0 | 0.0% | 4 | 1 | 4 | 2.5 | 1.118 | ✅ |
| 2 | `amount` | float | 1 | 25.0% | 3 | 10.5 | 40.25 | 23.5833 | 12.4069 |  |
| 3 | `signup_date` | date | 1 | 25.0% | 3 | 2026-01-01 | 2026-01-03 | — | — |  |
```

Exit codes: `0` OK · `1` usage/IO error · `2` check violations (with `--fail-on-violations`).

## Limitations

- CSV/TSV (any single-char delimiter) only — no Parquet/JSONL/database sources yet.
- Single-column candidate keys only; composite keys not detected.
- `allowed_values` compares against tracked distinct values; extremely high-cardinality columns (past the distinct cap) report overflow rather than exact violations.
- Date recognition covers common ISO/UK/US formats, not arbitrary locales.

## Future Enhancements

Baseline diffing (`--compare baseline.json`) for drift detection, Parquet/JSONL adapters, Snowflake table source, and auto-generation of Great Expectations / dbt test suggestions from the observed profile.

## Tests

```bash
PYTHONPATH=src python3 -m pytest tests -q   # 95 tests
```
