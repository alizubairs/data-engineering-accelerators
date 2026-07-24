# ETL Pipeline Documentation Generator

Static SQL parser that turns ETL scripts (CTAS, `CREATE VIEW`, `INSERT INTO ... SELECT`, `MERGE`) into always-current Markdown documentation. Zero-dependency Python core, with an optional GenAI narrative layer powered by Claude.

## Problem Solved

ETL lineage, join logic, and column transformations live only in SQL — hand-written mapping docs and wiki pages go stale the moment the SQL changes. This utility regenerates documentation directly from the source of truth: a lineage diagram, source/join tables, a full column mapping, and the business-rule filters, in one CLI call.

## Architecture

```
SQL files ──> Parser (paren/quote-aware, stdlib regex) ──> Pipeline model
                                                              ├─> Mermaid lineage + tables (Markdown)
                                (optional) Claude narrative ──┤
                                                              └─> JSON (machine-readable)
```

## Installation

```bash
pip install .            # core (stdlib only)
pip install .[genai]     # + AI narrative layer
pip install .[dev]       # + pytest, ruff
```

## Configuration

No config file required. All behaviour is controlled via CLI flags (`--format`, `--output-dir`, `--ai`).

## Usage

```bash
# Print combined Markdown docs for one file or a directory of .sql files to stdout
etl-doc pipelines/load_orders.sql

# Write one .md file per input SQL file into docs_out/
etl-doc pipelines/ --output-dir docs_out

# Machine-readable output for downstream lineage tooling
etl-doc pipelines/ --format json

# With AI-written narrative summaries (requires ANTHROPIC_API_KEY)
etl-doc pipelines/load_orders.sql --ai
```

As a library:

```python
from etl_doc_generator.parser import parse_file
from etl_doc_generator.docgen import render_markdown

pipelines = parse_file("pipelines/load_orders.sql")
print(render_markdown(pipelines))
```

## Sample Output

```
# Pipeline Documentation: analytics.fact_customer_orders

**Source file:** `load_orders.sql`
**Statement type:** CREATE TABLE ... AS SELECT

## Summary
This CREATE TABLE ... AS SELECT pipeline loads data from raw.orders, raw.customers into
**analytics.fact_customer_orders**. It combines sources using 1 join(s). Rows are filtered
by 2 condition(s). Results are aggregated by o.customer_id.

## Lineage
​```mermaid
graph LR
    S0["raw.orders"] --> T["analytics.fact_customer_orders"]
    S1["raw.customers"] --> T["analytics.fact_customer_orders"]
​```

## Column Mapping
| Target Column | Source Expression |
|---|---|
| customer_id | `o.customer_id` |
| total_amount | `SUM(o.order_amount)` |
```

## Limitations

Regex/paren-depth based (not a full SQL AST): handles one primary `SELECT` body per statement — `UNION` branches after the first are not walked, subquery-nested FROM/WHERE are not recursed into, and `BETWEEN x AND y` inside a `WHERE` clause is split as if the `AND` were a condition separator (documented, minor cosmetic effect only). `MERGE` support covers a single `WHEN MATCHED` / `WHEN NOT MATCHED` block. Findings are documentation aids, not a substitute for reading the SQL on anything safety-critical.

## Future Enhancements

Cross-file lineage graph, PySpark/dbt model parsing, Confluence/SharePoint auto-publish, column-level impact analysis.
