# Source-to-Target Mapping Generator

Best-effort column-level Source-to-Target Mapping (STM) generator from two `CREATE TABLE` DDL files — no ETL SQL required. Zero-dependency Python core, with an optional GenAI rationale layer powered by Claude.

## Problem Solved

Migration and replatforming projects (Oracle → Snowflake, legacy warehouse → cloud, application cutover) need a formal STM document *before* any ETL code is written — it drives test case design, UAT sign-off, and data-loss risk assessment. Today it's built by hand: an analyst reads two DDLs side by side, guesses which source column feeds which target column, and manually checks type compatibility. This utility proposes that first-draft mapping automatically from schema alone: exact and fuzzy column-name matching, type-compatibility checking, and an explicit gap analysis so no orphaned column is silently dropped.

This is the upstream counterpart to [DEA-002 ETL Pipeline Documentation Generator](../etl-doc-generator/): DEA-002 documents mappings that already exist as written SQL; this utility proposes the mapping before any transformation SQL exists.

## Architecture

```
Source DDL ──┐
             ├─> DDL Parser (ddl_parser.py) ──> TableSchema (models.py)
Target DDL ──┘                                        │
                                    Matcher (matcher.py) ──> list[MappingRow]
                                                        │
                                (optional) genai.py ──> per-row rationale
                                                        │
                                  Report renderer (report.py) ──> markdown | csv | json
                                                        │
                                              CLI (cli.py) ──> stdout or --output file
```

## Installation

```bash
pip install .            # core (stdlib only)
pip install .[genai]     # + AI rationale layer
pip install .[dev]       # + pytest, ruff
```

## Configuration

No config file required. All behaviour is controlled via CLI flags (`--format`, `--fuzzy-cutoff`, `--ai`, `--fail-on-gaps`). The GenAI layer activates only when `ANTHROPIC_API_KEY` is set in the environment.

## Usage

```bash
# Markdown report to stdout
stm-generate --source oracle_hr_employees.sql --target dim_employee.sql

# CSV deliverable for QA/test analysts, written to a file
stm-generate --source src.sql --target tgt.sql --format csv --output stm.csv

# Machine-readable JSON, e.g. for feeding downstream tooling
stm-generate --source src.sql --target tgt.sql --format json

# Multi-table DDL files: disambiguate which table to use
stm-generate --source warehouse.sql --source-table employees --target warehouse.sql --target-table dim_employee

# CI gate: exit non-zero if any type mismatch or unmapped column is found
stm-generate --source src.sql --target tgt.sql --fail-on-gaps

# With AI-written rationale on non-trivial rows (requires ANTHROPIC_API_KEY)
stm-generate --source src.sql --target tgt.sql --ai
```

As a library:

```python
from stm_generator.ddl_parser import parse_single_table
from stm_generator.matcher import match_schemas
from stm_generator.report import to_markdown

source = parse_single_table("src.sql")
target = parse_single_table("tgt.sql")
rows = match_schemas(source, target)
print(to_markdown(rows, source.table_name, target.table_name))
```

## Sample Output

```
# Source-to-Target Mapping: `oracle_hr.employees` → `analytics.dim_employee`

| Source Column | Source Type | Target Column | Target Type | Match | Confidence | Status | Note |
|---|---|---|---|---|---|---|---|
| emp_id | NUMBER(10,0) | employee_id | NUMBER(38,0) | fuzzy | 0.67 | ✅ matched | Fuzzy name match, compatible types — confirm this is the intended pairing. |
| full_name | VARCHAR2(100) | full_name | VARCHAR(100) | exact | 1.00 | ✅ matched | Exact name match, compatible types. |
| salary | NUMBER(12,2) | annual_salary | VARCHAR(20) | fuzzy | 0.67 | ⚠️ type_mismatch | Type family mismatch: source numeric (NUMBER(12,2)) -> target string (VARCHAR(20)); explicit CAST/transformation required. |
| legacy_notes | VARCHAR2(4000) | — | — | none | 0.00 | 🔴 unmapped_source | No target column found — potential data-loss risk; confirm decommission or add an explicit mapping. |
| — | — | load_ts | TIMESTAMP_NTZ(9) | none | 0.00 | 🟡 unmapped_target | No source column found — target needs a default value or a derivation rule. |

## Summary

- **Total rows**: 7
- **Matched**: 4
- **Type mismatches**: 1
- **Unmapped source columns (data-loss risk)**: 1
- **Unmapped target columns (needs default/derivation)**: 1
```

## Limitations

Not a full SQL grammar: handles standard `CREATE TABLE` DDL (ANSI/Snowflake/Oracle-flavoured); table-level clauses (`PRIMARY KEY`, `FOREIGN KEY`, `CONSTRAINT`, `UNIQUE`, `CHECK`, `INDEX`) are detected and skipped rather than parsed as columns. Matching is name-and-type based only — it has no knowledge of actual data content, so a high-confidence fuzzy match should always be reviewed by a person before being relied on for a migration cutover. One-to-one greedy assignment means a genuinely ambiguous rename (two equally-similar candidates) is resolved deterministically by score, not by business context.

## Future Enhancements

Batch mode across a directory of source/target DDL pairs → one consolidated migration-wide CSV; multi-table DDL files already support `--source-table`/`--target-table` disambiguation; confidence-weighted auto-generation of draft ETL `INSERT INTO ... SELECT` skeletons from accepted mappings, feeding into DEA-002; a diff hook to compare a proposed STM against DEA-002-parsed as-built lineage once ETL SQL is written.
