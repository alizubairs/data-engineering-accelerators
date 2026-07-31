"""CLI entry point.

Usage:
    dq-scorecard profiles/                       # score every *.json profile in a directory
    dq-scorecard a.json b.json --format html --output scorecard.html
    dq-scorecard profiles/ --config scorecard_config.json --history dq_history.jsonl
    dq-scorecard profiles/ --fail-under 80       # CI gate: exit 2 if portfolio < 80
    dq-scorecard profiles/ --ai                  # GenAI commentary (needs ANTHROPIC_API_KEY)
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from .config import ConfigError, load_config
from .genai import narrate
from .history import append_snapshots, compute_trends, read_history
from .loader import ProfileLoadError, load_profiles
from .models import Scorecard
from .report import to_html, to_json, to_markdown
from .scoring import score_dataset, score_portfolio

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_FAIL_UNDER = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dq-scorecard",
        description=(
            "Executive data quality scorecard with trends, built from DEA-004 profile JSON baselines."
        ),
    )
    parser.add_argument(
        "paths", type=Path, nargs="+",
        help="Profile JSON files and/or directories containing them",
    )
    parser.add_argument("--config", type=Path, default=None, help="Scorecard config JSON")
    parser.add_argument("--format", choices=["markdown", "html", "json"], default="markdown")
    parser.add_argument("--output", type=Path, default=None, help="Write report to file instead of stdout")
    parser.add_argument(
        "--history", type=Path, default=None,
        help="JSONL history file for trend tracking (read for trends, appended after scoring)",
    )
    parser.add_argument(
        "--no-append", action="store_true",
        help="Read history for trends but do not append this run (dry run)",
    )
    parser.add_argument(
        "--fail-under", type=float, default=None, metavar="SCORE",
        help=f"Exit {EXIT_FAIL_UNDER} if the portfolio score is below SCORE (CI gate)",
    )
    parser.add_argument(
        "--ai", action="store_true",
        help="Use Claude for executive commentary (requires ANTHROPIC_API_KEY); "
             "degrades to a deterministic summary without it",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
        profiles = load_profiles(args.paths)
    except (ConfigError, ProfileLoadError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    datasets = [score_dataset(p, config) for p in profiles]
    portfolio_score, portfolio_grade = score_portfolio(datasets, config)

    prior = read_history(args.history) if args.history else {}
    trends = compute_trends(datasets, portfolio_score, prior)

    narrative = narrate(datasets, portfolio_score, portfolio_grade, trends, use_ai=args.ai)

    card = Scorecard(
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        portfolio_score=portfolio_score,
        portfolio_grade=portfolio_grade,
        datasets=datasets,
        trends=trends,
        narrative=narrative,
    )

    renderers = {"markdown": to_markdown, "html": to_html, "json": to_json}
    report = renderers[args.format](card)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"scorecard written to {args.output}", file=sys.stderr)
    else:
        print(report)

    if args.history and not args.no_append:
        append_snapshots(args.history, datasets, portfolio_score, portfolio_grade)

    if args.fail_under is not None and portfolio_score < args.fail_under:
        print(
            f"FAIL: portfolio score {portfolio_score:.2f} is below threshold {args.fail_under:g}",
            file=sys.stderr,
        )
        return EXIT_FAIL_UNDER
    return EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
