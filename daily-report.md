# Daily Delivery Report — 2026-08-14

## Delivered: DEA-006 ETL Lineage Graph Builder

**Category:** GenAI / lineage & impact analysis (backlog item "Cross-file ETL lineage graph builder", priority 13)
**Location:** `utilities/etl-lineage-graph-builder/`

### What it is

A zero-dependency CLI that scans a directory of `.sql` files and assembles a single repo-wide
lineage graph — pure static text analysis, no SQL executed, no warehouse connection. It extracts
*target ← sources* edges from CTAS, `CREATE VIEW`, `INSERT INTO … SELECT`, and `MERGE` statements
(CTE-aware, subquery-aware, comment/literal-safe via an offset-preserving masking lexer), then
classifies every table as external **source**, intermediate **transform**, or final **sink**.

One scan yields: a Mermaid `flowchart` estate diagram (renders natively in GitHub Markdown), a full
Markdown report (summary, node inventory with file provenance, edge list, warnings), a JSON graph
for downstream tooling, and `--impact TABLE` upstream/downstream closures for change planning.
Governance warnings cover circular dependencies (Kahn reduction, `--fail-on-cycles` exits 2 as a CI
gate), multi-writer conflicts, self-references, and writer statements with no detectable sources.
Optional `--ai` Claude estate narrative degrades gracefully without an API key; only table names
and aggregate counts are ever sent.

### Why it matters

Impact analysis today is grep plus tribal knowledge; lineage diagrams are stale the day they're
drawn. This answers "what breaks downstream if I change STG_ORDERS?" in one command and turns
newly-introduced circular dependencies into a failed build instead of a production incident.
Extends DEA-002 from single-statement documentation to estate-level topology.

### Quality

- 77 PyTest tests (lexer 12, parser 25, graph 17, render 13, CLI 13 incl. exit-code gates and
  GenAI degradation), all passing in the sandbox.
- Design doc written before code; README + user guide + deployment guide shipped.
- Stdlib only; `anthropic` is an optional extra.

### Decisions made autonomously

- Chose backlog item 13 over higher-listed "Business rule extractor" (12): the extractor is
  L-complexity, too large for a one-run delivery; lineage builder is the top GenAI item that fits.
- Self-referencing edges (e.g. `INSERT INTO t SELECT … FROM t`) are excluded from the graph and
  surfaced as warnings, so incremental-load patterns don't register as false cycles.
- Added three follow-on backlog ideas: lineage diff mode, dbt ref() resolver, column-level lineage.

### Repo updates

- `delivery/backlog.md` — DEA-006 marked done; 3 new ideas added (priorities 21–23).
- `delivery/delivery-dashboard.md` — 6 utilities, 368 tests, GenAI category count now 4.
- Root `README.md` — utility 006 row added.

### Next up

Snowflake cost analyser (backlog priority 3) or STM batch mode (S-complexity quick win).
