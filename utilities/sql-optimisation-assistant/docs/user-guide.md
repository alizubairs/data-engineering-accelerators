# User Guide — SQL Optimisation Assistant

## Quick start

1. `pip install .` from the utility root.
2. Run `sql-optimise your_file.sql`.
3. Read findings bottom-up: fix CRITICAL first, re-run until score ≥ 90.

## CI integration (GitHub Actions example)

```yaml
- name: SQL review gate
  run: |
    pip install ./utilities/sql-optimisation-assistant
    sql-optimise sql/ --format json --fail-on CRITICAL > sql-report.json
```

## Tuning rules for your team

Create `rules.json` and pass `--config rules.json`. Disable rules that conflict with local standards; escalate severities you want to gate on. Config is plain JSON — commit it next to your SQL so the standard is versioned.

## Reading the score

100 = clean. Deductions: INFO −2, WARNING −5, CRITICAL −15. The score is a trend signal per file, not an absolute measure — track it release over release.

## AI rewrites

Export `ANTHROPIC_API_KEY`, install the `[genai]` extra, add `--ai`. The assistant sends the SQL and findings to Claude and prints a semantically-equivalent rewrite with per-change explanations. Always validate against an execution plan before merging.
