# Delivery Dashboard

_Last updated: 2026-08-14_

| Metric | Value |
|--------|-------|
| Total utilities built | 6 |
| Estimated manual effort automated | ~25 min per SQL review (DEA-001) + hours per stale mapping doc rewrite (DEA-002) + hours per hand-built STM spreadsheet (DEA-003) + hours per ad-hoc profiling notebook & manual DQ baseline (DEA-004) + hours per hand-built exec DQ deck each governance cycle (DEA-005) + hours per grep-based impact analysis & hand-drawn lineage diagram (DEA-006) |
| Technology coverage | Python, SQL (Snowflake/ANSI/Oracle), Mermaid, GitHub Actions, Docker |
| Test coverage | 368 unit/integration tests, all passing (21 DEA-001 + 29 DEA-002 + 35 DEA-003 + 95 DEA-004 + 111 DEA-005 + 77 DEA-006) |
| Categories delivered | GenAI assistants (4), Data quality (2) |

## Business Impact

DEA-001 SQL Optimisation Assistant: replaces manual SQL review (~20–30 min/script) with a sub-second automated CI gate; directly targets Snowflake credit overspend from anti-pattern SQL.

DEA-002 ETL Pipeline Documentation Generator: replaces hand-written, perpetually-stale source-to-target mapping docs with documentation regenerated directly from ETL SQL (CTAS/VIEW/INSERT/MERGE) — lineage diagram, join logic, column mapping, and business-rule filters in one CLI call, usable as a docs-as-code CI step.

DEA-003 Source-to-Target Mapping Generator: replaces the hand-built STM spreadsheet that migration/replatforming projects need *before* any ETL SQL exists — proposes column-level mapping from DDL alone (exact + fuzzy name matching), flags type incompatibilities needing a `CAST`, and surfaces every unmapped column explicitly as a data-loss risk or missing-derivation gap; outputs Markdown, CSV (QA deliverable), and JSON in one CLI call, with an optional `--fail-on-gaps` CI gate.

DEA-004 Data Profiling Framework: replaces throwaway profiling notebooks and ad-hoc `COUNT(*)` queries with a repeatable, zero-dependency, single-pass CSV/TSV profiler — per-column type inference, null %, distinct counts, numeric stats, candidate-key detection — plus a versioned JSON DQ rules engine (`not_null`, `unique`, `expected_type`, `max_null_pct`, `allowed_values`, row-count bounds) whose `--fail-on-violations` exit code turns supplier-file degradation into a failed build instead of a UAT surprise; optional GenAI executive narrative degrades gracefully without an API key.

DEA-006 ETL Lineage Graph Builder: replaces grep sessions and stale hand-drawn Visio lineage diagrams with a repo-wide dependency graph built statically from the SQL itself — one CLI scan yields a Mermaid estate diagram, node inventory (source/transform/sink), full edge list with file provenance, table-level upstream/downstream impact analysis for change planning, and governance warnings (circular dependencies as a `--fail-on-cycles` CI gate, multi-writer conflicts); zero dependencies, no warehouse connection, optional GenAI estate narrative degrades gracefully without an API key.

DEA-005 DQ Scorecard Generator: replaces the hand-assembled PowerPoint DQ update — with its ad-hoc, method-of-the-month scoring — with a consistent, repeatable executive scorecard built directly from DEA-004 JSON baselines: five weighted DQ dimensions (completeness, uniqueness, validity, conformity, freshness) with honest N/A renormalisation, letter grades, run-over-run trend arrows and sparklines from an append-only JSONL history, self-contained email-able HTML output, and a `--fail-under` exit-code gate that turns portfolio score regression into a failed build; optional GenAI executive commentary degrades gracefully without an API key.
