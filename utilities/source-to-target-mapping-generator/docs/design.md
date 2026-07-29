# Solution Design — Source-to-Target Mapping Generator

**Utility ID:** DEA-003 | **Date:** 2026-07-28 | **Category:** GenAI Data Engineering Assistant (Priority 1)

## Business Problem

Migration and replatforming projects (Oracle → Snowflake, legacy warehouse → cloud, application cutover) require a formal Source-to-Target Mapping (STM) document before any ETL code is written: it drives test case design, UAT sign-off, and data-loss risk assessment. Today this is built by hand in a spreadsheet — an analyst reads two DDLs side by side, guesses which source column feeds which target column, and manually checks type compatibility. It is slow, error-prone, and the first thing that goes stale once schemas change. DEA-002 (ETL Pipeline Documentation Generator) solves a related but different problem: it documents mappings that already exist as *written SQL*. This utility solves the upstream problem — proposing the mapping itself, from schema alone, before any transformation SQL exists.

## Target Users

Migration/delivery leads scoping a cutover, data engineers designing new ETL before SQL is written, QA/test analysts building UAT test cases, governance teams assessing data-loss risk on decommission.

## Current Pain Point

- No automated first draft of column-level source→target mapping when only DDL (not ETL SQL) is available.
- Manual side-by-side DDL comparison is slow and misses type incompatibilities (e.g. source `VARCHAR` → target `NUMBER`).
- No systematic flag for "orphan" columns: source columns nobody mapped (possible silent data loss) or target columns nobody feeds (need a default/derivation).
- Deliverable needs to be a spreadsheet (CSV) usable directly by QA/testers, not just a markdown doc.

## Proposed Solution

A CLI + library utility that takes two `CREATE TABLE` DDL inputs (source, target) and produces a best-effort STM matrix automatically:

1. **DDL parser (deterministic core):** regex/paren-aware extraction of table name and column definitions (name, data type, nullability) from standard `CREATE TABLE` DDL (ANSI/Snowflake/Oracle-flavoured).
2. **Matching engine:** normalises column names, finds exact matches first, then fuzzy name matches (stdlib `difflib`) for renamed columns, assigns greedily one-to-one by descending confidence so no target column is claimed twice. Every source/target column not confidently matched is reported explicitly rather than silently dropped.
3. **Type compatibility check:** groups data types into families (numeric, string, date/time, boolean, other) and flags any matched pair whose families differ as `type_mismatch` — these need an explicit cast/transformation.
4. **Gap analysis:** any source column with no target match is `unmapped_source` (data-loss risk); any target column with no source match is `unmapped_target` (needs a default value or derivation rule).
5. **GenAI layer (optional):** if `ANTHROPIC_API_KEY` is present, asks Claude for a one-line plain-English transformation rationale per non-trivial row (fuzzy match or type mismatch). Degrades to a deterministic templated note otherwise — the utility is fully useful with zero API key.
6. **Outputs:** Markdown (human review), CSV (QA/test deliverable spreadsheet), JSON (machine-readable, for downstream tooling/DEA-002 lineage graphs).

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

Clean architecture: parser knows nothing about matching; matcher knows nothing about rendering; CLI is a thin shell. Mirrors DEA-001/DEA-002 structure and conventions.

## Technology Choices

- Python 3.10+, stdlib only for the core (`re`, `dataclasses`, `difflib`, `csv`, `json`) — zero-dependency deploy.
- PyTest for tests; reuses the shared repo GitHub Actions CI workflow; packaged via `pyproject.toml`.
- Optional: `anthropic` SDK for the rationale layer (extra: `pip install .[genai]`), same opt-in pattern as DEA-001/DEA-002.

## Data Flow

Source/target DDL files → strip comments, extract `CREATE TABLE ... (...)` column block → paren-aware column-definition split → `TableSchema` (table name + `ColumnDef` list: name, raw type, type family, nullable) → matcher builds normalized-name index, scores all source×target pairs (exact=1.0, fuzzy=`difflib` ratio, cutoff 0.6), greedily assigns unique pairs highest-score-first → type-family check per assigned pair → unmatched columns on either side flagged → `MappingRow` list → render.

## Security Considerations

- No SQL is executed and no data is read — DDL (schema) only, never row-level data.
- GenAI layer is opt-in and clearly flagged; column/type metadata only leaves the machine if `ANTHROPIC_API_KEY` is configured and `--ai` is passed. No table data ever sent.
- No credentials stored or required by the core utility.

## Scalability Considerations

- O(n·m) pairwise scoring for n source / m target columns — trivial at typical table widths (tens to low hundreds of columns); fast enough for CI.
- JSON output enables batch runs across many table pairs to build a migration-wide mapping inventory.

## Future Roadmap

- Batch mode: directory of source/target DDL pairs → one consolidated workbook-style CSV across an entire migration.
- Multi-table DDL files with `--source-table`/`--target-table` disambiguation (already stubbed; single-table files fully supported now).
- Confidence-weighted auto-generation of draft ETL `INSERT INTO ... SELECT` skeletons from accepted mappings, feeding into DEA-002.
- Integration hook to diff a proposed STM against actual DEA-002-parsed ETL SQL once written, closing the loop between design-time mapping and as-built lineage.
