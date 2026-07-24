"""CLI entry point.

Usage:
    sql-optimise path/to/file.sql [more paths ...] [--format console|json|markdown]
                 [--config rules.json] [--fail-on WARNING|CRITICAL] [--ai]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analyzer import Analyzer, build_engine, load_config
from .genai import suggest_rewrite
from .models import Severity
from .report import RENDERERS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sql-optimise",
                                     description="Static SQL anti-pattern analyser and optimisation assistant.")
    parser.add_argument("paths", nargs="+", help="SQL files or directories")
    parser.add_argument("--format", choices=RENDERERS, default="console")
    parser.add_argument("--config", type=Path, default=None,
                        help="JSON config with disabled_rules / severity_overrides")
    parser.add_argument("--fail-on", choices=["WARNING", "CRITICAL"], default=None,
                        help="Exit non-zero if any finding at or above this severity (CI gate)")
    parser.add_argument("--ai", action="store_true",
                        help="Append GenAI rewrite suggestions (requires ANTHROPIC_API_KEY)")
    args = parser.parse_args(argv)

    engine = build_engine(load_config(args.config))
    analyzer = Analyzer(engine)
    results = analyzer.analyse_paths([Path(p) for p in args.paths])

    print(RENDERERS[args.format](results))

    if args.ai:
        for r in results:
            sql = Path(r.source).read_text(encoding="utf-8") if Path(r.source).exists() else ""
            print(f"\n--- GenAI rewrite proposal: {r.source} ---")
            print(suggest_rewrite(sql, r))

    if args.fail_on:
        threshold = Severity(args.fail_on)
        worst = [r.max_severity() for r in results if r.max_severity() is not None]
        if any(s.rank >= threshold.rank for s in worst):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
