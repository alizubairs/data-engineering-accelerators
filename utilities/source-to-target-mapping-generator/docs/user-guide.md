# User Guide — Source-to-Target Mapping Generator

## Quick start

1. `pip install .` from the utility root.
2. Save the source table's `CREATE TABLE` DDL to one file, and the target table's DDL to another.
3. Run `stm-generate --source src.sql --target tgt.sql` to preview the Markdown mapping on stdout.
4. Run with `--format csv --output stm.csv` to produce the QA/test deliverable spreadsheet.

## What gets parsed

A single `CREATE [OR REPLACE] TABLE [IF NOT EXISTS] name (...)` statement per side (ANSI/Snowflake/Oracle-flavoured). Column name, data type (with precision/scale preserved, e.g. `NUMBER(10,2)`), and nullability (`NOT NULL`) are extracted. Table-level clauses — `PRIMARY KEY`, `FOREIGN KEY`, `CONSTRAINT`, `UNIQUE`, `CHECK`, `INDEX` — are detected by leading keyword and skipped, not parsed as columns.

If a file contains more than one `CREATE TABLE` statement, pass `--source-table NAME` / `--target-table NAME` to pick which one to use; otherwise the CLI reports an error listing the tables found.

## How matching works

1. **Exact match** — normalised column names (lower-cased, punctuation stripped) that are identical are paired first, confidence 1.0.
2. **Fuzzy match** — remaining columns are scored with stdlib `difflib.SequenceMatcher`; any pair scoring at or above `--fuzzy-cutoff` (default 0.6) is a candidate.
3. **Greedy assignment** — all candidate pairs (exact + fuzzy) are sorted by score, highest first, and assigned one-to-one so no column on either side is claimed twice.
4. **Type check** — every assigned pair is compared by type family (numeric / string / datetime / boolean / other); a mismatch is flagged `type_mismatch` with a note recommending an explicit `CAST`.
5. **Gap analysis** — any source column left unassigned is `unmapped_source` (potential data-loss risk); any target column left unassigned is `unmapped_target` (needs a default value or derivation rule).

Every column on both sides appears exactly once in the output — nothing is silently dropped.

## Reading the report

Each row shows source column/type, target column/type, match method (`exact`/`fuzzy`/`none`), confidence score, status (with an icon: ✅ matched, ⚠️ type mismatch, 🔴 unmapped source, 🟡 unmapped target), and a note explaining the row. A summary block at the end totals each status — a quick health check on how "clean" the migration is.

## CI / migration-gate integration (GitHub Actions example)

```yaml
- name: Check source-to-target mapping for gaps
  run: |
    pip install ./utilities/source-to-target-mapping-generator
    stm-generate --source ddl/legacy_employees.sql --target ddl/dim_employee.sql --fail-on-gaps
```

`--fail-on-gaps` exits 1 if any `type_mismatch`, `unmapped_source`, or `unmapped_target` row is present — useful as an early warning gate before ETL development starts.

## Machine-readable output

`stm-generate ... --format json` emits `{source_table, target_table, summary, mappings: [...]}` — feed this into a migration-inventory tracker, or into DEA-002's lineage tooling once the as-built ETL SQL exists.

## AI rationale

Export `ANTHROPIC_API_KEY`, install the `[genai]` extra, add `--ai`. Non-trivial rows (fuzzy matches, type mismatches, unmapped columns) get a one-line Claude-written rationale in place of the deterministic template note; exact matches are left untouched since they need no explanation. Without a key, `--ai` is a silent no-op — the deterministic note is always the fallback, so the utility is fully usable with zero configuration.

## Multi-table files

`--source-table` / `--target-table` let both DDLs live in the same multi-table file — pass a suffix match on the (optionally schema-qualified) table name, e.g. `--source-table employees` matches `oracle_hr.employees`.
