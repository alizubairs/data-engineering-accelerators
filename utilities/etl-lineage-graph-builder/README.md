# ETL Lineage Graph Builder (DEA-006)

Repo-wide static lineage: scan a directory of SQL files and get a single dependency graph —
Mermaid diagram, Markdown report, JSON, table-level impact analysis, and governance warnings
(cycles, multi-writer conflicts). Zero dependencies, no SQL executed, CI-safe.

## Problem

Cross-file questions block delivery: *what breaks downstream if I change this table?* *Which raw
tables feed the finance mart?* *Do two jobs write the same target?* The answers usually live in
grep sessions and stale Visio diagrams. DEA-002 documents one statement at a time; this utility
joins every statement in the repo into one graph.

## Architecture

```
cli.py      argparse CLI, exit codes, file discovery
lexer.py    comment stripping + literal masking (offset-preserving)
parser.py   statement → LineageEdge (CTAS / VIEW / INSERT..SELECT / MERGE), CTE-aware
graph.py    LineageGraph: source/transform/sink classification, BFS closures, Kahn cycles
render.py   mermaid / markdown / json renderers
genai.py    optional Claude narrative (graceful degradation)
```

## Install

```bash
cd utilities/etl-lineage-graph-builder
pip install .            # core: zero dependencies
pip install .[genai]     # optional Claude narrative
pip install .[dev]       # pytest + ruff
```

Or run without installing: `PYTHONPATH=src python3 -m etl_lineage.cli <dir>`

## Usage

```bash
etl-lineage sql/                                  # Markdown report to stdout
etl-lineage sql/ --format mermaid -o lineage.mmd  # diagram only
etl-lineage sql/ --format json -o lineage.json    # machine-readable graph
etl-lineage sql/ --impact STG_ORDERS              # upstream + downstream closure
etl-lineage sql/ --exclude "archive/*" --exclude "scratch/*"
etl-lineage sql/ --fail-on-cycles                 # CI gate: exit 2 on circular deps
etl-lineage sql/ --ai                             # Claude estate narrative (needs ANTHROPIC_API_KEY)
```

Exit codes: `0` success, `1` usage/scan error, `2` cycle gate triggered.

## Sample Output

```
flowchart LR
    dim_date[("dim_date")]:::source
    raw_orders[("raw.orders")]:::source
    stg_orders["stg_orders"]:::transform
    mart_sales[["mart_sales"]]:::sink
    raw_orders -->|CTAS| stg_orders
    stg_orders -->|INSERT| mart_sales
    dim_date -->|INSERT| mart_sales
```

The Markdown report adds a summary table, node inventory (kind, written-by, read-by files), full
edge list with file provenance, optional impact section, and a warnings section covering circular
dependencies, multi-writer tables, self-references, and statements with no detectable sources.

## Configuration

All configuration is via CLI flags (no config file needed): `--format`, `-o/--output`,
`--exclude` (repeatable glob), `--impact`, `--fail-on-cycles`, `--ai`.

## Limitations

- Regex-based extraction (like DEA-002), not a full SQL grammar: dynamic SQL, `EXECUTE IMMEDIATE`,
  dbt `ref()`, and PySpark string SQL are not resolved.
- Table-level lineage only; column-level lineage is on the roadmap (pairs with DEA-003).
- Names are matched case-insensitively without schema resolution: `orders` and `sales.orders`
  are distinct nodes.
- `FROM` inside function calls is skipped for known functions (EXTRACT, SUBSTRING, TRIM,
  POSITION, OVERLAY); exotic dialect functions taking `FROM` may produce a false source.

## Future Enhancements

Column-level lineage, dbt/PySpark resolution, git-ref diff mode for PR review, interactive HTML
renderer. See `docs/design.md`.
