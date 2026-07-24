# SQL Optimisation Assistant

Static SQL anti-pattern analyser and optimisation assistant. Zero-dependency Python core, CI-gate ready, with an optional GenAI rewrite layer powered by Claude.

## Problem Solved

Inefficient SQL reaching production is the largest driver of Snowflake credit overspend and slow batch windows. This utility automates the SQL review step: 12 configurable anti-pattern rules, severity scoring, and machine-readable output for pipeline gating — turning a 20–30 minute manual review into a sub-second automated check.

## Architecture

```
sql files ──> Analyzer ──> RuleEngine (config-driven rules)
                              ├─> Findings + 0-100 quality score
                (optional) GenAIAdvisor (Claude) ──> rewrite proposals
                              └─> console | json | markdown report ──> CI exit code
```

## Installation

```bash
pip install .            # core (stdlib only)
pip install .[genai]     # + AI rewrite layer
pip install .[dev]       # + pytest, ruff
```

## Configuration

Optional JSON config:

```json
{
  "disabled_rules": ["SQL005"],
  "severity_overrides": { "SQL001": "CRITICAL" }
}
```

## Usage

```bash
# Human-readable review
sql-optimise path/to/queries/

# CI gate: fail the build on any CRITICAL finding
sql-optimise sql/ --format json --fail-on CRITICAL

# With AI rewrite proposals (requires ANTHROPIC_API_KEY)
sql-optimise slow_query.sql --ai
```

As a library:

```python
from sql_optimiser import Analyzer
result = Analyzer().analyse_text("SELECT * FROM t;")
print(result.score, result.findings)
```

## Sample Output

```
=== demo.sql  (score: 60/100, findings: 4) ===
  ⚠ [WARNING] SQL001 select-star (line 1)
      SELECT * FROM a, b WHERE UPPER(a.name)='X' AND note LIKE '%acme';
      why: SELECT * retrieves unnecessary columns...
      fix: List only the columns you need...
  ✖ [CRITICAL] SQL009 delete-without-where (line 2)
      DELETE FROM staging.orders;
```

## Rules

SQL001 select-star, SQL002 function-on-filter-column, SQL003 not-in-subquery, SQL004 implicit-cross-join, SQL005 distinct-band-aid, SQL006 leading-wildcard-like, SQL007 union-instead-of-union-all, SQL008 order-by-in-subquery, SQL009 delete-without-where, SQL010 update-without-where, SQL011 scalar-udf-in-select, SQL012 between-on-timestamp.

## Limitations

Regex-based (not a full parser): dialect-exotic syntax may produce false positives/negatives; SQL004 requires table aliases to fire. The GenAI layer requires network access and an API key. Findings are advisory — validate rewrites against execution plans.

## Future Enhancements

sqlglot AST rules (dialect-aware), Snowflake QUERY_HISTORY cost-weighted prioritisation, pre-commit hook, SARIF output for GitHub code scanning.
