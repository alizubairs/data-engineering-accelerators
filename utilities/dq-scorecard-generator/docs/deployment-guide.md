# Deployment Guide — DQ Scorecard Generator

## Local install

```bash
cd utilities/dq-scorecard-generator
pip install .            # zero runtime deps
dq-scorecard --help
```

Air-gapped environments: copy `src/dq_scorecard/` anywhere and run
`PYTHONPATH=src python3 -m dq_scorecard.cli ...` — stdlib only.

## GitHub Actions: profile + score + gate

```yaml
name: dq-scorecard
on:
  schedule:
    - cron: "0 6 * * 1-5"   # weekdays 06:00 UTC
  workflow_dispatch:

jobs:
  scorecard:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - name: Install tools
        run: |
          pip install ./utilities/data-profiling-framework
          pip install ./utilities/dq-scorecard-generator
      - name: Profile landed files
        run: |
          mkdir -p profiles
          for f in landing/*.csv; do
            data-profile "$f" --checks dq_rules.json --format json \
              --output "profiles/$(basename "$f" .csv).json"
          done
      - name: Score portfolio (gate at 80)
        run: |
          dq-scorecard profiles/ --config scorecard_config.json \
            --history dq_history.jsonl --format html --output scorecard.html \
            --fail-under 80
      - name: Persist history + report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: dq-scorecard
          path: |
            scorecard.html
            dq_history.jsonl
```

To keep trends across runs, commit `dq_history.jsonl` back to the repo (or store it in S3)
instead of only uploading the artifact.

## Scheduled estate scan (cron)

```bash
# /etc/cron.d/dq-scorecard — weekdays 06:30, email the one-pager
30 6 * * 1-5 datauser cd /opt/dq && \
  dq-scorecard profiles/ --config scorecard_config.json \
    --history /var/lib/dq/dq_history.jsonl \
    --format html --output /tmp/scorecard.html && \
  mail -a "Content-Type: text/html" -s "DQ Scorecard $(date +\%F)" \
    data-governance@example.com < /tmp/scorecard.html
```

## Docker

```dockerfile
FROM python:3.12-slim
COPY utilities/dq-scorecard-generator /app
RUN pip install --no-cache-dir /app
ENTRYPOINT ["dq-scorecard"]
```

```bash
docker build -t dq-scorecard .
docker run --rm -v "$PWD/profiles:/data" -v "$PWD/state:/state" dq-scorecard \
  /data --history /state/dq_history.jsonl --fail-under 80
```

## Snowflake / warehouse data

Export profile JSONs wherever DEA-004 runs (e.g. unload a table sample to CSV, profile it in
the pipeline container, drop the JSON into the `profiles/` prefix in S3, sync locally before
scoring). The scorecard itself never touches the warehouse — it only reads profile metadata.

## GenAI commentary in CI

Set `ANTHROPIC_API_KEY` as a repository secret and add `--ai`; install with
`pip install "./utilities/dq-scorecard-generator[genai]"`. Omitting the secret is safe — the
run degrades to the deterministic template and still succeeds.

## Operational notes

- **History file locking:** appends are line-atomic on POSIX for these small lines, but avoid
  two concurrent scorecard runs against the same history file.
- **Exit codes:** 0 OK · 1 config/profile error · 2 gate breached — map 2 to "unstable/failed"
  in your orchestrator.
- **Retention:** JSONL grows ~120 bytes per dataset per run; rotate yearly if desired
  (trends only read the last 10 snapshots per dataset).
