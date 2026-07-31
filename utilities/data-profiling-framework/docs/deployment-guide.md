# Deployment Guide — Data Profiling Framework

## Prerequisites

Python 3.10+. No mandatory third-party packages.

## Local install

```bash
cd utilities/data-profiling-framework
pip install .
data-profile --help
```

Optional extras: `pip install .[genai]` (Claude narrative), `pip install .[dev]` (pytest, ruff).

## CI quality gate (GitHub Actions)

```yaml
jobs:
  dq-gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install ./utilities/data-profiling-framework
      - name: Profile landed file and enforce DQ rules
        run: |
          data-profile data/landing/customers.csv \
            --checks dq/customers_rules.json \
            --fail-on-violations \
            --format json --output artifacts/customers_profile.json
      - uses: actions/upload-artifact@v4
        if: always()
        with: { name: dq-profile, path: artifacts/ }
```

Exit code 2 fails the job when any rule is violated; the JSON profile is kept as an artifact either way.

## Scheduled landing-zone scan (cron / Task Scheduler)

```bash
#!/usr/bin/env bash
set -euo pipefail
for f in /data/landing/*.csv; do
  name=$(basename "$f" .csv)
  data-profile "$f" --checks "/etc/dq/${name}_rules.json" \
    --format json --output "/var/dq/profiles/${name}_$(date +%F).json" \
    --fail-on-violations || echo "DQ FAILURE: $f" >> /var/dq/failures.log
done
```

## Docker

```dockerfile
FROM python:3.12-slim
COPY utilities/data-profiling-framework /app
RUN pip install --no-cache-dir /app
ENTRYPOINT ["data-profile"]
```

```bash
docker build -t data-profile .
docker run --rm -v "$PWD/data:/data" data-profile /data/customers.csv --checks /data/rules.json
```

## GenAI layer in production

- Set `ANTHROPIC_API_KEY` via your secret manager (never in config files).
- Override the model with `DATA_PROFILE_MODEL` if needed.
- The layer is fail-open: any API error silently falls back to the deterministic template, so pipelines never break because of the narrative.
- For regulated data, run with `--no-samples`; the API payload already excludes raw values.

## Operational notes

- Memory is bounded by `--max-distinct` (per column). For very wide files with high cardinality, lower it (e.g. `--max-distinct 20000`).
- Malformed rows are counted, padded, and profiled — gate on them with `"table": {"max_malformed_rows": 0}`.
- Keep checks configs in version control next to the pipeline they protect; treat rule changes as code review events.
