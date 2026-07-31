# User Guide — Data Profiling Framework

## Who this is for

Data engineers onboarding new files, DQ analysts producing evidence, and delivery leads enforcing landing-quality gates in CI.

## Quick start

```bash
pip install .
data-profile my_extract.csv
```

You get a Markdown report: row/column counts, per-column type, null %, distinct counts, min/max, numeric mean/std-dev, top values, and candidate-key flags.

## Choosing an output format

| Format | Use for |
|--------|---------|
| `--format markdown` (default) | Human review, PR comments, wiki pages |
| `--format json` | Machine-readable baseline; commit it and diff run-to-run |
| `--format csv` | One row per column — paste into Excel as DQ evidence |

Add `--output path/to/report.md` to write to a file (directories are created).

## Delimiters and encodings

- `.tsv`/`.tab` files default to tab; everything else to comma.
- Override with `--delimiter "|"` for pipe-delimited extracts.
- `--encoding latin-1` (or any Python codec) for legacy files; undecodable bytes are replaced, never fatal.

## Null handling

These values count as null: empty string, `NULL`, `null`, `Null`, `N/A`, `n/a`, `NA`, `None`, `none` (whitespace-trimmed).

## Type inference rules

- Column type is reconciled from all observed values: int+float → float, date+datetime → datetime, int+bool → int; any other mix → string.
- `007`-style zero-padded values are treated as string codes, not numbers.
- `0`/`1` count as int; textual `true/false/yes/no/y/n/t/f` count as bool.

## Writing a checks config

Create `dq_rules.json`:

```json
{
  "table": {"min_rows": 1000, "max_rows": 5000000, "max_malformed_rows": 0},
  "require_columns": ["customer_id", "email"],
  "columns": {
    "customer_id": {"not_null": true, "unique": true, "expected_type": "int"},
    "email":       {"max_null_pct": 5.0, "min_distinct": 100},
    "country":     {"max_distinct": 250},
    "status":      {"allowed_values": ["ACTIVE", "CLOSED", "PENDING"]}
  }
}
```

Run with `data-profile file.csv --checks dq_rules.json`. Violations print to stderr and appear in the report; add `--fail-on-violations` to exit 2 (fails a CI job). Unknown rule names are rejected at load time so typos can't silently pass.

## Sensitive data

`--no-samples` removes raw top values from Markdown and JSON output. With `--ai`, only aggregate statistics are sent to the API — top values are always stripped from the payload.

## GenAI narrative

```bash
export ANTHROPIC_API_KEY=sk-ant-...
pip install .[genai]
data-profile file.csv --ai
```

Without a key (or on any API failure) you still get a deterministic template summary — the run never fails because of the AI layer.

## Large files

Profiling is single-pass and streaming. Distinct/top-value tracking is capped per column (default 100 000; tune with `--max-distinct`). When a column exceeds the cap, `distinct_overflow` is flagged and the distinct count shows a `+` — the tool stays honest instead of guessing.

## Exit codes

`0` success · `1` bad input/file/config · `2` check violations with `--fail-on-violations`.
