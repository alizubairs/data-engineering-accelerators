# User Guide — ETL Pipeline Documentation Generator

## Quick start

1. `pip install .` from the utility root.
2. Run `etl-doc your_pipeline.sql` to preview Markdown docs on stdout.
3. Run `etl-doc pipelines/ --output-dir docs/etl` to generate one `.md` file per pipeline script for your repo/wiki.

## What gets parsed

- `CREATE [OR REPLACE] TABLE ... AS SELECT` (CTAS)
- `CREATE [OR REPLACE] VIEW ... AS SELECT`
- `INSERT [OVERWRITE] INTO ... SELECT`
- `MERGE INTO ... USING ... ON ... WHEN MATCHED ... WHEN NOT MATCHED ...` (single block)

Anything else (`DROP`, `CREATE SCHEMA`, plain `SELECT` with no target, etc.) is silently skipped — it isn't an ETL load statement.

## Reading the generated doc

Each pipeline gets: a one-paragraph summary, a Mermaid lineage diagram (sources → target), a sources table, a join logic table (type, table, ON condition), a column mapping table (target column → source expression), the `WHERE` filters as bullet points, and any `GROUP BY` aggregation columns.

## CI / docs-as-code integration (GitHub Actions example)

```yaml
- name: Regenerate ETL docs
  run: |
    pip install ./utilities/etl-doc-generator
    etl-doc sql/pipelines/ --output-dir docs/etl
    git diff --exit-code docs/etl || echo "::warning::ETL docs are stale — commit the regenerated files"
```

## Machine-readable output

`etl-doc pipelines/ --format json` emits the full parsed model (target, sources, joins, column mappings, filters, group-by) as JSON — feed this into a lineage-graph builder or a data catalogue importer.

## AI narrative summaries

Export `ANTHROPIC_API_KEY`, install the `[genai]` extra, add `--ai`. Each pipeline's summary paragraph is then written by Claude from the parsed metadata instead of the deterministic template. Without a key, `--ai` is a silent no-op — the deterministic summary is always used as the fallback.

## Multiple statements per file

A single `.sql` file may contain several semicolon-separated ETL statements; each is parsed and documented as its own pipeline section, in file order.
