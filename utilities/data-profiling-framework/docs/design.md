# Design: Data Profiling Framework (DEA-004)

## Business Problem

Every data delivery engagement — migration, new pipeline, DQ remediation, or vendor file onboarding — starts with the same question: *what does this data actually look like?* Teams either skip profiling (and discover nulls, duplicates, and type drift in UAT) or hand-roll throwaway pandas notebooks that are never versioned, never repeatable, and never wired into CI.

Commercial profilers (Informatica IDQ, Great Expectations suites, Snowflake native profiling) are heavyweight, licence-bound, or require a warehouse connection. There is no lightweight, zero-dependency tool a delivery team can point at a landed CSV/TSV file and get a defensible DQ baseline in seconds.

## Target Users

- **Data engineers** onboarding new source files who need a baseline before writing ETL.
- **DQ analysts** producing evidence for data contracts and remediation backlogs.
- **Delivery leads** who need a repeatable, CI-enforceable quality gate on file landings.

## Pain Point

Profiling today is manual, inconsistent, and unrepeatable: ad-hoc SQL `COUNT(*)` queries, Excel pivot tables, or one-off notebooks. Results are not comparable run-to-run, thresholds are tribal knowledge, and nothing fails the build when a supplier file degrades.

## Solution

A single-pass, streaming CSV/TSV profiler with zero mandatory dependencies:

1. **Profile** — one pass over the file computes, per column: inferred type (int / float / bool / date / datetime / string), null count and %, distinct count, min/max, mean and population std-dev for numerics, min/max/avg length for strings, top-N frequent values, and a candidate-key flag (100% populated + 100% distinct).
2. **Check** — an optional JSON config declares thresholds (`max_null_pct`, `min_distinct`, `expected_type`, `min_rows`, `max_rows`, `not_null`, `unique`); violations are reported and `--fail-on-violations` turns them into a non-zero exit code for CI.
3. **Report** — Markdown (human review / PR comment), JSON (machine baseline, diffable run-to-run), or CSV (spreadsheet-friendly DQ evidence).
4. **Narrate (optional GenAI)** — with `--ai` and `ANTHROPIC_API_KEY` set, Claude writes an executive summary of notable findings; without a key it degrades gracefully to a deterministic template summary.

## Architecture

```
file.csv ──► profiler.py (single streaming pass, csv stdlib)
                 │  uses inference.py (type inference per value)
                 ▼
             models.py (ColumnProfile, TableProfile dataclasses)
                 │
     ┌───────────┼─────────────┐
     ▼           ▼             ▼
 checks.py   report.py      genai.py (optional narrative,
 (JSON rule  (md/json/csv)   graceful degrade)
  engine)
     │
     ▼
 CLI exit code (CI gate)
```

Modules (`src/data_profiler/`):

- `models.py` — frozen-free dataclasses `ColumnProfile` and `TableProfile` with `to_dict()`; no logic beyond serialisation.
- `inference.py` — pure functions classifying a raw string value (`infer_value_type`) and reconciling column-level type from observed value types (`reconcile`); recognises configurable null tokens (`""`, `NULL`, `null`, `N/A`, `NA`, `None`).
- `profiler.py` — `profile_file` / `profile_rows`: one streaming pass, constant memory except distinct/frequency tracking, which is capped (`max_distinct_tracked`, default 100 000) so multi-GB files cannot exhaust memory; Welford-free two-accumulator mean/std-dev.
- `checks.py` — loads a JSON rules config, evaluates table- and column-level rules, returns structured `Violation` list.
- `report.py` — renderers for Markdown, JSON, CSV; pure functions of `TableProfile` (+ violations).
- `genai.py` — `narrate(profile)`: template summary always; upgraded by Claude only when `--ai` and API key present; API errors fall back silently to the template.
- `cli.py` — argparse entry point `data-profile`.

## Technology Choices

- **Python 3.10+, stdlib only** (`csv`, `argparse`, `dataclasses`, `statistics`, `collections`, `datetime`, `json`). Matches repo standard; installable anywhere including locked-down client environments.
- **Optional extra** `[genai]` → `anthropic`; never imported unless `--ai` used.
- **difflib-style graceful degradation** pattern reused from DEA-003 for the GenAI layer.

## Data Flow

1. CLI validates args, loads optional checks config (JSON).
2. `profile_file` streams rows via `csv.reader`, updating per-column accumulators.
3. Accumulators finalise into `TableProfile`.
4. `checks.evaluate` produces violations (empty list if no config).
5. Renderer writes the chosen format to stdout or `--output`.
6. Exit code: 0 clean; 1 usage/IO error; 2 violations found with `--fail-on-violations`.

## Security

- No network access unless `--ai` is explicitly passed; only column names, types, and aggregate statistics are sent to the API — **never raw data values** except top-N frequent values, which can be suppressed with `--no-samples`.
- No credentials handled; API key read from environment only.
- Input treated as untrusted: malformed rows counted and reported, never crash the run.

## Scalability

- Single pass, O(1) memory per numeric column; distinct/top-N tracking capped per column with an explicit `distinct_overflow` flag so results stay honest.
- 1M-row × 20-column file profiles in seconds on a laptop; no file-size limit beyond disk.
- Future: chunked parallel profiling, Parquet input, Snowflake table source.

## Roadmap

- v0.2: baseline diffing (`data-profile --compare baseline.json`) → drift report.
- v0.3: Parquet/JSONL input adapters.
- v0.4: Snowflake connector source (`--table db.schema.t`) reusing the same accumulator core.
- v0.5: emit Great Expectations / dbt test suggestions from observed profile.
