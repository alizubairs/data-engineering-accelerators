# Deployment Guide — ETL Lineage Graph Builder

## Requirements

Python 3.10+. Core has **zero external dependencies**. Optional extras: `anthropic` (GenAI
narrative), `pytest`/`ruff` (dev).

## Local install

```bash
cd utilities/etl-lineage-graph-builder
pip install .
etl-lineage --version
```

Air-gapped / no-install alternative (stdlib only):

```bash
PYTHONPATH=src python3 -m etl_lineage.cli path/to/sql
```

## CI integration (GitHub Actions)

```yaml
lineage:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4
    - uses: actions/setup-python@v5
      with: { python-version: "3.11" }
    - run: pip install ./utilities/etl-lineage-graph-builder
    - name: Build lineage + cycle gate
      run: etl-lineage sql/ --fail-on-cycles --format json -o lineage.json
    - uses: actions/upload-artifact@v4
      with: { name: lineage, path: lineage.json }
```

Exit code 2 fails the build when a circular dependency is introduced. Publish the Markdown report
to the repo wiki or PR comment for an always-current estate map.

## Docker

```dockerfile
FROM python:3.12-slim
COPY utilities/etl-lineage-graph-builder /app
RUN pip install --no-cache-dir /app
ENTRYPOINT ["etl-lineage"]
```

```bash
docker build -t etl-lineage .
docker run --rm -v "$PWD/sql:/sql:ro" etl-lineage /sql --format json
```

## GenAI layer (optional)

```bash
pip install ./utilities/etl-lineage-graph-builder[genai]
export ANTHROPIC_API_KEY=...   # store in your secret manager / CI secret
etl-lineage sql/ --ai
```

Only table names and aggregate counts leave the machine. Without the key the flag degrades
gracefully — safe to leave `--ai` in scripts.

## Scheduled estate map (Windows example)

```powershell
schtasks /create /tn "LineageMap" /sc daily /st 07:00 ^
  /tr "py -m etl_lineage.cli C:\repos\etl\sql --format markdown -o C:\reports\lineage.md"
```

## Verification

```bash
PYTHONPATH=src python3 -m pytest tests -q   # 77 tests expected to pass
```

## Operational notes

- Read-only over the scanned directory; writes only the `-o` file. Safe on production repos.
- Runtime is linear in file count; a 1,000-file repo completes in seconds.
- No state between runs; diff two JSON outputs to track lineage change over time.
