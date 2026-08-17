# Design — Cross-File ETL Lineage Graph Builder (DEA-006)

## Business Problem

DEA-002 documents ETL SQL one statement at a time, but real estates are hundreds of SQL files whose
targets feed each other. The questions that actually block delivery are cross-file: *"If I change
`STG_ORDERS`, what breaks downstream?"*, *"Which raw tables does the finance mart really depend
on?"*, *"Do two jobs write the same table?"*. Today those answers come from grep, tribal knowledge,
and hand-drawn Visio diagrams that are stale the day they are saved. Impact analysis for a single
column change can consume hours of senior engineer time, and missed dependencies surface as
production incidents.

## Target Users

- **Data engineers** doing impact analysis before changing a shared table.
- **Delivery leads / architects** needing an always-current estate map for design reviews.
- **Migration teams** inventorying dependency order for cutover sequencing.
- **Governance teams** flagging multi-writer conflicts and circular dependencies.

## Pain Point

Repo-wide lineage exists only in people's heads. Static lineage tools are heavyweight, need a
running warehouse connection or paid catalog product, and can't run in CI on a plain SQL repo.

## Solution

A zero-dependency CLI that scans a directory of `.sql` files, statically extracts
*target ← sources* edges from every CTAS, `CREATE VIEW`, `INSERT INTO … SELECT`, and `MERGE`
statement, and assembles a single repo-wide directed lineage graph. Pure text analysis — no SQL is
executed, no warehouse connection needed, safe in CI.

Outputs from one scan:

- **Mermaid diagram** (`flowchart LR`) — paste into any Markdown/README/PR description.
- **Markdown report** — node inventory (source / transform / sink classification), edge list with
  file provenance, warnings section.
- **JSON graph** — nodes + edges + warnings for downstream tooling (e.g. Power BI, catalogs).
- **Impact analysis** (`--impact TABLE`) — full upstream and downstream closure of any table.
- **Governance warnings** — circular dependencies and multi-writer conflicts (same table written by
  more than one file); `--fail-on-cycles` exits non-zero to gate CI.
- **Optional GenAI narrative** (`--ai`) — one-paragraph executive summary of the estate topology;
  degrades gracefully to a deterministic template without an API key.

## Architecture

```
cli.py      argparse CLI, exit codes, file discovery (glob include/exclude)
lexer.py    comment stripping + literal masking (offset-preserving), top-level splitting
parser.py   statement → LineageEdge extraction (CTAS/VIEW/INSERT/MERGE), CTE-aware
graph.py    LineageGraph: classification, BFS closures, cycle + multi-writer detection
render.py   mermaid / markdown / json renderers
genai.py    optional Claude narrative, graceful degradation
models.py   frozen dataclasses: LineageEdge, Node, ImpactResult
```

Clean architecture: parsing, graph logic, and rendering are independently testable; the CLI is a
thin composition layer. All configuration via CLI flags (config-driven, no hidden state).

## Data Flow

1. Discover `*.sql` files under the scan root (recursive; `--exclude` glob filters).
2. Per file: strip comments, mask literals, split on top-level `;` into statements.
3. Per statement: match writer patterns (CTAS, VIEW, INSERT, MERGE) → target; collect source
   tables from `FROM` / `JOIN` / MERGE `USING` clauses; exclude CTE names defined in the same
   statement; record `LineageEdge(target, source, statement_type, file)`.
4. Build graph: nodes classified **source** (never written), **transform** (written and read),
   **sink** (written, never read). Detect cycles (Kahn reduction) and multi-writers.
5. Render requested format; optionally run impact closure; exit 2 on `--fail-on-cycles` violation.

## Technology Choices

- **Python 3.10+ stdlib only** (`re`, `argparse`, `pathlib`, `json`, `collections`) — repo standard,
  zero mandatory dependencies, trivially deployable.
- **Regex + offset-preserving masking lexer** (proven in DEA-002) rather than a full SQL grammar —
  right-sized for lineage extraction; the AST upgrade path is the backlog's sqlglot item.
- **Mermaid** for diagrams — renders natively in GitHub/GitLab/Azure DevOps Markdown, no image
  toolchain.
- **Optional `anthropic` extra** for the GenAI layer, identical pattern to DEA-002/004/005.

## Security

No SQL execution, no credentials, no network calls in the core path. The GenAI layer sends only
table names and aggregate counts (never SQL bodies) and activates only when `ANTHROPIC_API_KEY` is
set and `--ai` is passed. Output HTML is not produced; Markdown/Mermaid output escapes node labels.

## Scalability

Single pass per file, O(files × statements); graph operations are linear BFS/Kahn over
nodes + edges. A 1,000-file repo parses in seconds. Memory holds only the edge list, not file
contents.

## Roadmap

- Column-level lineage (join with DEA-003 STM output).
- `dbt` `ref()`/`source()` resolution and PySpark `spark.sql` string extraction.
- HTML interactive renderer (collapsible subgraphs).
- Diff mode: lineage change report between two git refs for PR review.
