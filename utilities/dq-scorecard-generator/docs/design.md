# Design: Data Quality Scorecard Generator (DEA-005)

_Status: approved · Author: Zubair Ali · Date: 2026-07-31 · Category: Data quality (backlog priority 2)_

## Business Problem

Data quality work is invisible until it fails. Engineering teams run profilers and checks (DEA-004),
but the outputs are per-file technical reports that executives, data owners, and programme leads never
read. There is no single, trending, business-facing view that answers: *"How healthy is our data estate
this week, is it getting better or worse, and where should we spend remediation effort?"* Without it,
DQ investment is reactive — funded only after an incident.

## Target Users

- **Data Delivery Leads / DQ stewards** — need a weekly one-pager for governance forums.
- **Executives / data owners** — need a letter grade and a trend arrow, not null percentages.
- **Platform engineers** — need a CI gate on portfolio-level score regression.

## Pain Point

Today the trend view is hand-built: someone pastes profiler numbers into PowerPoint, invents an
ad-hoc score, and the method changes every month, so trends are not comparable. Nobody trusts the
chart, and the deck dies after two sprints.

## Solution

A zero-dependency CLI that ingests one or more **DEA-004 JSON profile files** (the diffable baselines
already produced in CI), scores each dataset across standard DQ dimensions, aggregates a weighted
overall score and letter grade, tracks run-over-run **trends** via a history file, and renders an
executive scorecard as Markdown, HTML (self-contained, email-able), or JSON. Optional GenAI executive
commentary via Claude degrades gracefully to a deterministic summary without an API key. A
`--fail-under` gate turns portfolio score regression into a failed build.

### DQ Dimensions (computed purely from DEA-004 output + config)

| Dimension | Formula | N/A when |
|-----------|---------|----------|
| Completeness | `100 − mean(null_pct)` across scored columns | never (always computable) |
| Uniqueness | `100 · distinct/(rows − nulls)` averaged over configured `key_columns`; falls back to detected candidate keys | no keys configured and none detected, or distinct overflow |
| Validity | `100 − penalty_per_violation · violation_count` (floor 0) | profile JSON has no `violations` key (checks not run) |
| Conformity | `100 · rows/(rows + malformed_rows)` | never |
| Freshness | linear decay from 100 to 0 between 0 and `max_age_hours` of profile-file age | `max_age_hours` not configured |

Overall score = weighted mean over **available** dimensions (weights renormalised, so an N/A
dimension never silently drags a score). Grades: A ≥ 95, B ≥ 85, C ≥ 70, D ≥ 50, F < 50
(config-overridable).

### Trend Tracking

Each run appends one snapshot line per dataset to a JSONL history file (`--history`). The scorecard
shows Δ vs the previous snapshot per dataset and portfolio (▲ / ▼ / ─) plus a text sparkline of the
last 10 runs. JSONL append-only keeps history merge-friendly in git.

## Architecture

```
profiles/*.json (DEA-004)          scorecard_config.json (optional)
        │                                   │
        ▼                                   ▼
   loader.py  ──validated ProfileSummary──▶ scoring.py ──DatasetScore──▶ models.py
                                              │
                         history.jsonl ◀── history.py (append + trends)
                                              │
                                              ▼
                                     report.py (md / html / json)
                                              │
                                     genai.py (optional narrative)
                                              │
                                              ▼
                                           cli.py (exit 0/1/2)
```

Clean separation: `loader` (I/O + validation) → `scoring` (pure functions) → `history` (state) →
`report` (pure renderers) → `cli` (orchestration + exit codes). No module imports `cli`.

## Tech Choices

- **Python 3.10+, stdlib only** (json, csv, argparse, dataclasses, pathlib, datetime, html). Matches
  repo standard; nothing to install on locked-down delivery laptops.
- **JSONL history** over SQLite: human-diffable, git-friendly, append-only; SQLite is roadmap if
  history grows beyond thousands of snapshots.
- **Self-contained HTML** (inline CSS, no JS/CDN): must render inside restrictive email clients.
- **Optional `anthropic` extra** for narrative, identical pattern to DEA-004: metadata only (scores,
  grades, trends) is sent — never raw data values.

## Data Flow

1. CLI globs/collects profile JSON paths; `loader` parses each into a `ProfileSummary`
   (source, rows, malformed, per-column stats, violation count, file mtime), rejecting files that
   are not DEA-004-shaped with a clear error.
2. `scoring.score_dataset` computes `DimensionScore[]` + weighted overall + grade per dataset;
   `scoring.score_portfolio` aggregates a row-weighted portfolio score.
3. `history.append` writes snapshots; `history.trends` reads prior snapshots and computes deltas.
4. `report` renders the chosen format; `genai.narrate` optionally prepends commentary.
5. Exit code: 0 OK · 1 usage/parse error · 2 `--fail-under` breached (CI gate).

## Security

- No network calls unless `--ai` is set; then only scores/grades/dataset names go to the API.
- No raw data values are read — input is already-aggregated profile metadata.
- History file contains only scores and timestamps.
- Paths are user-supplied; no shell interpolation; HTML output escapes all dataset-derived strings.

## Scalability

- Scoring is O(datasets × columns) on tiny JSON metadata — thousands of datasets in well under a second.
- History reads are streamed line-by-line; sparklines cap at last 10 snapshots per dataset.

## Roadmap

- Profile drift integration (pair with backlog item "profile drift detector") to score *stability* as
  a sixth dimension.
- SQLite history backend behind the same `history.py` interface.
- Power BI-friendly CSV export of history for estate-level dashboards.
- Scheduled weekly email via the deployment guide's cron recipe.
