# Delivery Dashboard

_Last updated: 2026-07-29_

| Metric | Value |
|--------|-------|
| Total utilities built | 3 |
| Estimated manual effort automated | ~25 min per SQL review (DEA-001) + hours per stale mapping doc rewrite (DEA-002) + hours per hand-built STM spreadsheet (DEA-003) |
| Technology coverage | Python, SQL (Snowflake/ANSI/Oracle), GitHub Actions, Docker |
| Test coverage | 85 unit/integration tests, all passing (21 DEA-001 + 29 DEA-002 + 35 DEA-003) |
| Categories delivered | GenAI assistants (3) |

## Business Impact

DEA-001 SQL Optimisation Assistant: replaces manual SQL review (~20–30 min/script) with a sub-second automated CI gate; directly targets Snowflake credit overspend from anti-pattern SQL.

DEA-002 ETL Pipeline Documentation Generator: replaces hand-written, perpetually-stale source-to-target mapping docs with documentation regenerated directly from ETL SQL (CTAS/VIEW/INSERT/MERGE) — lineage diagram, join logic, column mapping, and business-rule filters in one CLI call, usable as a docs-as-code CI step.

DEA-003 Source-to-Target Mapping Generator: replaces the hand-built STM spreadsheet that migration/replatforming projects need *before* any ETL SQL exists — proposes column-level mapping from DDL alone (exact + fuzzy name matching), flags type incompatibilities needing a `CAST`, and surfaces every unmapped column explicitly as a data-loss risk or missing-derivation gap; outputs Markdown, CSV (QA deliverable), and JSON in one CLI call, with an optional `--fail-on-gaps` CI gate.
