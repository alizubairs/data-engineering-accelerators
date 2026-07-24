# Delivery Backlog

| Idea | Category | Business Value | Complexity | Priority |
|------|----------|----------------|------------|----------|
| ~~SQL optimisation assistant~~ | GenAI | Cuts review effort + Snowflake spend | M | ✅ Done (DEA-001) |
| ~~ETL pipeline documentation generator~~ | GenAI | Auto-docs from SQL, always current | M | ✅ Done (DEA-002) |
| Source-to-target mapping generator | GenAI | Accelerates design + testing handoff | M | 1 |
| Data profiling framework | Data quality | Baseline DQ metrics for any table/CSV | M | 2 |
| Data quality scorecard generator | Data quality | Exec-visible DQ trend reporting | S | 3 |
| Snowflake cost analyser | Snowflake | Direct credit-spend reduction | M | 4 |
| SQL anti-pattern detector (AST, sqlglot) | Snowflake | Dialect-aware upgrade of DEA-001 | L | 5 |
| Metadata crawler + data dictionary generator | Governance | Governance foundation | M | 6 |
| PII detection framework | Governance | Compliance risk reduction | M | 7 |
| S3 data quality scanner | AWS | Early detection of bad landings | M | 8 |
| Glue job analyser | AWS | Pipeline reliability | M | 9 |
| Oracle → Snowflake conversion helper | Migration | Modernisation acceleration | L | 10 |
| Power BI report inventory generator | Power BI | Estate visibility | S | 11 |
| DAX optimisation assistant | Power BI | Report performance | M | 12 |
| Business rule extractor | GenAI | Legacy knowledge capture | L | 13 |
| Cross-file ETL lineage graph builder | GenAI | Repo-wide impact analysis, extends DEA-002 | M | 14 |
| PySpark/dbt model doc generator | GenAI | Extends DEA-002 beyond raw SQL | M | 15 |
