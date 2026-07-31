"""CLI entry point.

Usage:
    data-profile data.csv
    data-profile data.tsv --format json --output profile.json
    data-profile data.csv --checks dq_rules.json --fail-on-violations
    data-profile data.csv --ai            # GenAI narrative (needs ANTHROPIC_API_KEY)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .checks import evaluate, load_config
from .genai import narrate
from .profiler import DEFAULT_MAX_DISTINCT_TRACKED, DEFAULT_TOP_N, profile_file
from .report import to_csv, to_json, to_markdown

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_VIOLATIONS = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="data-profile",
        description="Single-pass CSV/TSV data profiler with configurable DQ checks and CI gate.",
    )
    parser.add_argument("file", type=Path, help="CSV/TSV file to profile")
    parser.add_argument("--delimiter", default=None, help="Field delimiter (default: from extension)")
    parser.add_argument("--encoding", default="utf-8", help="File encoding (default utf-8)")
    parser.add_argument("--format", choices=["markdown", "json", "csv"], default="markdown")
    parser.add_argument("--output", type=Path, default=None, help="Write report to file instead of stdout")
    parser.add_argument("--checks", type=Path, default=None, help="JSON checks config to evaluate")
    parser.add_argument(
        "--fail-on-violations", action="store_true",
        help=f"Exit {EXIT_VIOLATIONS} if any check fails (CI gate)",
    )
    parser.add_argument("--top-n", type=int, default=DEFAULT_TOP_N, help="Frequent values per column")
    parser.add_argument(
        "--max-distinct", type=int, default=DEFAULT_MAX_DISTINCT_TRACKED,
        help="Cap on tracked distinct values per column (memory bound)",
    )
    parser.add_argument(
        "--no-samples", action="store_true",
        help="Suppress raw top values in the report (sensitive data)",
    )
    parser.add_argument(
        "--ai", action="store_true",
        help="Use Claude for an executive narrative (requires ANTHROPIC_API_KEY); "
             "degrades to a deterministic template summary without it",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        profile = profile_file(
            args.file,
            delimiter=args.delimiter,
            encoding=args.encoding,
            max_distinct_tracked=args.max_distinct,
            top_n=args.top_n,
        )
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    violations = None
    if args.checks:
        try:
            config = load_config(args.checks)
        except (OSError, ValueError) as exc:
            print(f"error: invalid checks config: {exc}", file=sys.stderr)
            return EXIT_ERROR
        violations = evaluate(profile, config)

    narrative = narrate(profile, use_ai=args.ai)

    include_samples = not args.no_samples
    if args.format == "markdown":
        report = to_markdown(profile, violations, narrative, include_samples=include_samples)
    elif args.format == "json":
        report = to_json(profile, violations, narrative, include_samples=include_samples)
    else:
        report = to_csv(profile)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"Report written to {args.output}")
    else:
        print(report)

    if violations:
        print(f"\n{len(violations)} check violation(s) found.", file=sys.stderr)
        if args.fail_on_violations:
            return EXIT_VIOLATIONS
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
