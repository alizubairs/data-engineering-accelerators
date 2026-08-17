# Data Engineering Accelerators

A growing portfolio of production-quality, reusable data engineering utilities — one delivered every working day. Covering Snowflake, AWS, data quality, governance, GenAI engineering, ETL modernisation, and developer productivity.

**Mission:** 365 accelerators in 12 months. AI-powered Data Delivery Excellence.

## Utilities

| # | Utility | Category | Status |
|---|---------|----------|--------|
| 001 | [SQL Optimisation Assistant](utilities/sql-optimisation-assistant/) | GenAI / SQL quality | ✅ Delivered 2026-07-24 |
| 002 | [ETL Pipeline Documentation Generator](utilities/etl-doc-generator/) | GenAI / ETL documentation | ✅ Delivered 2026-07-24 |
| 003 | [Source-to-Target Mapping Generator](utilities/source-to-target-mapping-generator/) | GenAI / migration design | ✅ Delivered 2026-07-29 |
| 004 | [Data Profiling Framework](utilities/data-profiling-framework/) | Data quality / CI gating | ✅ Delivered 2026-07-31 |
| 005 | [DQ Scorecard Generator](utilities/dq-scorecard-generator/) | Data quality / exec reporting | ✅ Delivered 2026-07-31 |
| 006 | [ETL Lineage Graph Builder](utilities/etl-lineage-graph-builder/) | GenAI / lineage & impact analysis | ✅ Delivered 2026-08-14 |

## Repository Structure

```
utilities/<name>/      one self-contained utility: src, tests, docs, pyproject.toml
delivery/              backlog + delivery dashboard
.github/workflows/     shared CI (lint, test, security scan, build)
daily-report.md        latest daily delivery report
```

## Standards

Python 3.10+, clean architecture, SOLID, config-driven design, PyTest, ruff, bandit, GitHub Actions CI. Every utility ships with design doc, user guide, deployment guide, and tests.
