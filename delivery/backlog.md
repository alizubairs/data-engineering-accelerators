# Delivery Backlog

| Idea | Category | Business Value | Complexity | Priority |
|------|----------|----------------|------------|----------|
| ~~SQL optimisation assistant~~ | GenAI | Cuts review effort + Snowflake spend | M | ✅ Done (DEA-001) |
| ~~ETL pipeline documentation generator~~ | GenAI | Auto-docs from SQL, always current | M | ✅ Done (DEA-002) |
| ~~Source-to-target mapping generator~~ | GenAI | Accelerates design + testing handoff | M | ✅ Done (DEA-003) |
| ~~Data profiling framework~~ | Data quality | Baseline DQ metrics for any table/CSV | M | ✅ Done (DEA-004) |
| ~~Data quality scorecard generator~~ | Data quality | Exec-visible DQ trend reporting | S | ✅ Done (DEA-005) |
| Snowflake cost analyser | Snowflake | Direct credit-spend reduction | M | 3 |
| SQL anti-pattern detector (AST, sqlglot) | Snowflake | Dialect-aware upgrade of DEA-001 | L | 4 |
| Metadata crawler + data dictionary generator | Governance | Governance foundation | M | 5 |
| PII detection framework | Governance | Compliance risk reduction | M | 6 |
| S3 data quality scanner | AWS | Early detection of bad landings | M | 7 |
| Glue job analyser | AWS | Pipeline reliability | M | 8 |
| Oracle → Snowflake conversion helper | Migration | Modernisation acceleration | L | 9 |
| Power BI report inventory generator | Power BI | Estate visibility | S | 10 |
| DAX optimisation assistant | Power BI | Report performance | M | 11 |
| Business rule extractor | GenAI | Legacy knowledge capture | L | 12 |
| ~~Cross-file ETL lineage graph builder~~ | GenAI | Repo-wide impact analysis, extends DEA-002 | M | ✅ Done (DEA-006) |
| PySpark/dbt model doc generator | GenAI | Extends DEA-002 beyond raw SQL | M | 14 |
| STM batch mode (directory-wide migration inventory) | GenAI | One consolidated CSV across a whole migration, extends DEA-003 | S | 15 |
| Draft ETL skeleton generator from accepted STM mappings | GenAI | Confidence-weighted `INSERT INTO ... SELECT` scaffolding from DEA-003 output, feeds DEA-002 | M | 16 |
| Profile drift detector (`--compare baseline.json`) | Data quality | Run-to-run drift alerts on DEA-004 baselines | S | 17 |
| Great Expectations / dbt test suggester from profile | Data quality | Auto-draft test suites from DEA-004 output | M | 18 |
| Scorecard stability dimension from profile drift | Data quality | Sixth DQ dimension for DEA-005, pairs with drift detector | S | 19 |
| Scorecard history → Power BI CSV exporter | Reporting | Estate-level DQ dashboards from DEA-005 JSONL history | S | 20 |
| Lineage diff mode (compare two DEA-006 JSON graphs) | GenAI | PR-review lineage change report, extends DEA-006 | S | 21 |
| dbt `ref()`/`source()` resolver for lineage builder | GenAI | Extends DEA-006 beyond raw SQL repos | M | 22 |
| Column-level lineage (DEA-006 × DEA-003 STM join) | GenAI | Column impact analysis for migrations | L | 23 |
