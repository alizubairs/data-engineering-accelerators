# Solution Design — SQL Optimisation Assistant

**Utility ID:** DEA-001 | **Date:** 2026-07-24 | **Category:** GenAI Data Engineering Assistant (Priority 1)

## Business Problem

Enterprise data teams write and maintain thousands of SQL statements across Snowflake, Oracle, and ETL pipelines. Inefficient SQL is the single largest driver of Snowflake credit overspend and slow batch windows. Reviews are manual, inconsistent, and depend on the availability of senior engineers.

## Target Users

Data engineers, ETL developers, tech leads performing code review, platform teams enforcing SQL standards in CI.

## Current Pain Point

- No automated, repeatable SQL review step in the delivery pipeline.
- Anti-patterns (SELECT *, non-sargable predicates, implicit casts, cartesian joins) reach production and are found only via cost/performance incidents.
- Senior engineer review time: ~20–30 min per script; hundreds of scripts per release.

## Proposed Solution

A CLI + library utility that statically analyses SQL files and produces a scored findings report:

1. **Rule engine (deterministic core):** 12+ configurable anti-pattern rules with severity, explanation, and rewrite suggestion. Runs fully offline — safe for CI.
2. **GenAI layer (optional):** if `ANTHROPIC_API_KEY` is present, sends the SQL plus rule findings to Claude for a contextual rewrite proposal. Degrades gracefully when absent.
3. **Reports:** console (human), JSON (machine/CI gate), and Markdown (PR comment).

## Architecture

```
sql files ──> Analyzer ──> RuleEngine (rules.py, config-driven)
                              │
                              ├─> Findings (dataclasses)
                              │
                (optional) GenAIAdvisor ──> rewrite suggestions
                              │
                        ReportRenderer ──> console | json | markdown
                              │
                        exit code (CI gate: fail on severity >= threshold)
```

Clean architecture: rules know nothing about IO; renderers know nothing about parsing; CLI is a thin shell.

## Technology Choices

- Python 3.10+, stdlib only for the core (zero-dependency deploy, trivially portable into locked-down enterprise environments).
- PyTest for tests; GitHub Actions for CI; packagable via `pyproject.toml`.
- Optional: `anthropic` SDK for the GenAI layer (extra: `pip install .[genai]`).

## Data Flow

File/stdin → normalised SQL text → per-statement split → rule evaluation → findings with line numbers → severity scoring → report + exit code.

## Security Considerations

- No SQL is executed; static analysis only.
- GenAI layer is opt-in and clearly flagged; no data leaves the environment unless the key is configured.
- No credentials stored; config is plain YAML/JSON with no secrets.

## Scalability Considerations

- Linear per-file processing; hundreds of files per second on a laptop.
- CI-friendly: JSON output + exit codes enable pipeline gating at scale.

## Future Roadmap

- sqlglot-based AST rules (dialect-aware) as an optional extra.
- Snowflake `QUERY_HISTORY` integration to prioritise findings by actual credit spend.
- Pre-commit hook packaging; SARIF output for GitHub code scanning.
