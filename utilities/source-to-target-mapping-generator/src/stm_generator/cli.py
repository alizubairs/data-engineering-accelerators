"""CLI entry point.

Usage:
    stm-generate --source src_ddl.sql --target tgt_ddl.sql
                 [--source-table NAME] [--target-table NAME]
                 [--format markdown|csv|json] [--output path]
                 [--fuzzy-cutoff 0.6] [--ai]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .ddl_parser import parse_single_table
from .genai import enrich_with_rationale
from .matcher import DEFAULT_FUZZY_CUTOFF, match_schemas
from .report import to_csv, to_json, to_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stm-generate",
        description="Generate a best-effort source-to-target column mapping from two CREATE TABLE DDL files.",
    )
    parser.add_argument("--source", required=True, type=Path, help="Path to source CREATE TABLE DDL file")
    parser.add_argument("--target", required=True, type=Path, help="Path to target CREATE TABLE DDL file")
    parser.add_argument("--source-table", default=None, help="Table name to select if the source file has multiple tables")
    parser.add_argument("--target-table", default=None, help="Table name to select if the target file has multiple tables")
    parser.add_argument("--format", choices=["markdown", "csv", "json"], default="markdown")
    parser.add_argument("--output", type=Path, default=None, help="Write to file instead of stdout")
    parser.add_argument(
        "--fuzzy-cutoff", type=float, default=DEFAULT_FUZZY_CUTOFF,
        help=f"Minimum difflib similarity ratio (0-1) for a fuzzy name match (default {DEFAULT_FUZZY_CUTOFF})",
    )
    parser.add_argument(
        "--ai", action="store_true",
        help="Use Claude for per-row rationale on non-trivial rows (requires ANTHROPIC_API_KEY); "
             "degrades to deterministic template notes without it",
    )
    parser.add_argument(
        "--fail-on-gaps", action="store_true",
        help="Exit non-zero if any type mismatch or unmapped column is found (CI gate)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        source_schema = parse_single_table(args.source, args.source_table)
        target_schema = parse_single_table(args.target, args.target_table)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    rows = match_schemas(source_schema, target_schema, fuzzy_cutoff=args.fuzzy_cutoff)
    rows = enrich_with_rationale(rows, use_ai=args.ai)

    if args.format == "markdown":
        output = to_markdown(rows, source_schema.table_name, target_schema.table_name)
    elif args.format == "csv":
        output = to_csv(rows)
    else:
        output = to_json(rows, source_schema.table_name, target_schema.table_name)

    if args.output:
        args.output.write_text(output, encoding="utf-8")
        print(f"Written to {args.output}")
    else:
        print(output)

    if args.fail_on_gaps:
        has_gaps = any(r.status in ("unmapped_source", "unmapped_target", "type_mismatch") for r in rows)
        if has_gaps:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
