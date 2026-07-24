# Solution Design — ETL Pipeline Documentation Generator

**Utility ID:** DEA-002 | **Date:** 2026-07-24 | **Category:** GenAI Data Engineering Assistant (Priority 1)

## Business Problem

ETL pipelines are typically documented as tribal knowledge, not artifacts. SQL (CTAS, `INSERT INTO ... SELECT`, `MERGE`) encodes source-to-target lineage, join logic, filters, and transformations, but this information is locked inside code and drifts out of sync with any hand-written wiki page. When a pipeline breaks, or a new engineer joins, or an auditor asks "where does this column come from," teams re-read SQL from scratch every time.

## Target Users

Data engineers maintaining ETL pipelines, tech leads doing design/impact reviews, new joiners onboarding onto a codebase, governance/audit teams needing lineage evidence.

## Current Pain Point

- No automated way to turn ETL SQL into human-readable lineage/column-mapping documentation.
- Hand-written source-to-target mapping docs go stale the moment the SQL changes.
- Impact analysis ("what breaks if I drop this column?") requires manually reading every script.

## Proposed Solution

A CLI + library utility that statically parses ETL SQL scripts (CTAS, `CREATE VIEW`, `INSERT INTO ... SELECT`, `MERGE`) and generates always-current documentation:

1. **Parser (deterministic core):** paren/quote-aware tokenizer extracts target table, source tables, join clauses (type + condition), column mappings (target column → source expression), WHERE filters, and GROUP BY aggregations. Runs fully offline — safe for CI, no SQL execution.
2. **Doc generator:** renders Markdown per pipeline — overview, Mermaid lineage diagram, sources table, join logic table, column mapping table, business-rule filters, aggregations.
3. **GenAI layer (optional):** if `ANTHROPIC_API_KEY` is present, asks Claude for a one-paragraph plain-English narrative summary of the pipeline. Degrades gracefully to a deterministic template-based summary when absent.
4. **Machine-readable output:** `--format json` emits the parsed pipeline model for downstream tooling (lineage graphs, catalogues).

## Architecture

```
SQL files ──> Parser (parser.py) ──> Pipeline model (models.py)
                                          │
                          (optional) NarrativeAdvisor (genai.py) ──> plain-English summary
                                          │
                                    DocRenderer (docgen.py) ──> markdown | json
                                          │
                                    CLI (cli.py) ──> stdout or --output-dir/*.md
```

Clean architecture: parser knows nothing about IO/rendering; renderer knows nothing about parsing; CLI is a thin shell. Mirrors the DEA-001 SQL Optimisation Assistant structure and conventions.

## Technology Choices

- Python 3.10+, stdlib only for the core (`re`, `dataclasses`, `json`, `pathlib`) — zero-dependency deploy.
- PyTest for tests; reuses the shared repo GitHub Actions CI workflow; packaged via `pyproject.toml`.
- Optional: `anthropic` SDK for the narrative layer (extra: `pip install .[genai]`).

## Data Flow

File/stdin → strip comments & mask string literals for structural scanning (original text retained for output) → split into statements → detect statement type → paren-depth-aware clause extraction (SELECT / FROM / JOIN / WHERE / GROUP BY) → `Pipeline` dataclass → Markdown/JSON render → optional narrative append.

## Security Considerations

- No SQL is executed; static analysis only.
- GenAI layer is opt-in and clearly flagged; SQL text only leaves the machine if `ANTHROPIC_API_KEY` is configured and `--ai` is passed.
- No credentials stored or required by the core utility.

## Scalability Considerations

- Linear per-statement processing; hundreds of files per second on a laptop.
- JSON output enables downstream lineage-graph aggregation across an entire repo of ETL scripts.

## Future Roadmap

- Cross-file lineage graph (stitch pipelines where one pipeline's target is another's source).
- PySpark/dbt model parsing in addition to raw SQL.
- Confluence/SharePoint auto-publish integration for generated docs.
- Column-level impact analysis ("what downstream pipelines break if column X is dropped").
