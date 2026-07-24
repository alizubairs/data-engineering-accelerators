# Delivery Dashboard

_Last updated: 2026-07-24_

| Metric | Value |
|--------|-------|
| Total utilities built | 2 |
| Estimated manual effort automated | ~25 min per SQL review (DEA-001) + hours per stale mapping doc rewrite (DEA-002) |
| Technology coverage | Python, SQL (Snowflake/ANSI/Oracle), GitHub Actions, Docker |
| Test coverage | 50 unit/integration tests, all passing (21 DEA-001 + 29 DEA-002) |
| Categories delivered | GenAI assistants (2) |

## Business Impact

DEA-001 SQL Optimisation Assistant: replaces manual SQL review (~20–30 min/script) with a sub-second automated CI gate; directly targets Snowflake credit overspend from anti-pattern SQL.

DEA-002 ETL Pipeline Documentation Generator: replaces hand-written, perpetually-stale source-to-target mapping docs with documentation regenerated directly from ETL SQL (CTAS/VIEW/INSERT/MERGE) — lineage diagram, join logic, column mapping, and business-rule filters in one CLI call, usable as a docs-as-code CI step.
