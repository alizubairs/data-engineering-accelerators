# User Guide — ETL Lineage Graph Builder

## What it does

Scans every `.sql` file under a directory (recursively), extracts *target ← sources* dependencies
from CTAS, `CREATE VIEW`, `INSERT INTO … SELECT`, and `MERGE` statements, and assembles one
repo-wide lineage graph. Nothing is executed — it is pure text analysis, safe on any codebase.

## Quick start

```bash
etl-lineage path/to/sql
```

You get a Markdown report: summary, embedded Mermaid diagram, node inventory, edge list, warnings.

## Reading the graph

Every table/view is classified by how the repo uses it:

- **source** — read but never written here: an external input (raw/landing tables, reference data).
- **transform** — written and read: an intermediate stage.
- **sink** — written but never read: a final output (marts, report tables).

In the Mermaid diagram, sources are green cylinders, transforms blue boxes, sinks orange
double-boxes. Edge labels show the statement type that created the dependency.

## Impact analysis

Before changing a shared table, ask what depends on it:

```bash
etl-lineage sql/ --impact STG_ORDERS
```

The report gains an Impact Analysis section: **upstream** (everything `STG_ORDERS` transitively
depends on) and **downstream** (everything that would be affected by a change to it — your
regression-test scope). Lookup is case-insensitive; a typo lists all known tables.

## Output formats

| Flag | Result |
|------|--------|
| `--format markdown` (default) | Full human-readable report |
| `--format mermaid` | Diagram only — paste into a README or PR description |
| `--format json` | Full graph document for downstream tooling (Power BI, catalogs) |

Add `-o FILE` to write to a file instead of stdout.

## Scoping the scan

```bash
etl-lineage sql/ --exclude "archive/*" --exclude "**/scratch*.sql"
```

Globs match the path relative to the scan root. Repeat `--exclude` as needed.

## Governance warnings

The Warnings section flags, automatically:

- **Circular dependencies** — tables that transitively feed themselves.
- **Multi-writer tables** — the same target written by more than one file (ownership risk).
- **Self-references** — a statement reading its own target (common in dedup/incremental patterns;
  the edge is skipped but noted).
- **No detectable sources** — writer statements whose inputs could not be found (often dynamic SQL).

## CI gate

```bash
etl-lineage sql/ --fail-on-cycles   # exit code 2 if any cycle exists
```

Example GitHub Actions step:

```yaml
- name: Lineage cycle gate
  run: |
    pip install ./utilities/etl-lineage-graph-builder
    etl-lineage sql/ --fail-on-cycles --format json -o lineage.json
```

## GenAI narrative (optional)

With `ANTHROPIC_API_KEY` set and `pip install .[genai]`, add `--ai` for a Claude-written
executive summary of the estate topology. Only table names and aggregate counts are sent — never
SQL text. Without a key the tool prints a note to stderr and uses the deterministic narrative;
output and exit code are unaffected.

## Troubleshooting

- **"no .sql files found"** — check the path and your `--exclude` patterns.
- **A table appears twice (e.g. `orders` and `prod.orders`)** — the tool does not resolve schema
  qualification; standardise naming in the SQL or treat both nodes as one when reading.
- **Missing dependency** — the SQL is likely dynamic (built as a string) or a dialect construct
  outside CTAS/VIEW/INSERT/MERGE; check the Warnings section.
