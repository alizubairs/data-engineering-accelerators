"""CLI entry point for the ETL lineage graph builder.

Exit codes: 0 success, 1 usage/scan error, 2 --fail-on-cycles triggered.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .genai import suggest_narrative
from .graph import LineageGraph
from .parser import scan_directory
from .render import render_json, render_markdown, render_mermaid


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="etl-lineage",
        description="Build a repo-wide ETL lineage graph from a directory of SQL files.",
    )
    p.add_argument("path", help="Directory containing .sql files (scanned recursively)")
    p.add_argument(
        "--format",
        choices=["markdown", "mermaid", "json"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    p.add_argument("-o", "--output", help="Write output to this file instead of stdout")
    p.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="Exclude files matching this glob (relative path, repeatable)",
    )
    p.add_argument("--impact", metavar="TABLE", help="Include upstream/downstream closure of TABLE")
    p.add_argument(
        "--fail-on-cycles",
        action="store_true",
        help="Exit 2 if any circular dependency is detected (CI gate)",
    )
    p.add_argument(
        "--ai",
        action="store_true",
        help="Use Claude for the estate narrative (needs ANTHROPIC_API_KEY; degrades gracefully)",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    root = Path(args.path)
    if not root.is_dir():
        print(f"error: {args.path} is not a directory", file=sys.stderr)
        return 1

    edges, warnings, files_scanned = scan_directory(root, args.exclude)
    if files_scanned == 0:
        print(f"error: no .sql files found under {args.path}", file=sys.stderr)
        return 1

    graph = LineageGraph(edges)

    impact = None
    if args.impact:
        impact = graph.impact(args.impact)
        if impact is None:
            known = ", ".join(sorted(n.name for n in graph.nodes.values())) or "none"
            print(f"error: table '{args.impact}' not found in graph. Known: {known}", file=sys.stderr)
            return 1

    narrative = None
    if args.ai:
        narrative = suggest_narrative(graph)
        if narrative is None:
            print("note: GenAI layer unavailable, using deterministic narrative", file=sys.stderr)

    if args.format == "mermaid":
        output = render_mermaid(graph)
    elif args.format == "json":
        output = render_json(graph, str(root), files_scanned, warnings, impact)
    else:
        output = render_markdown(graph, str(root), files_scanned, warnings, impact, narrative)

    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"wrote {args.output}", file=sys.stderr)
    else:
        print(output, end="")

    cycles = graph.cycle_nodes()
    if args.fail_on_cycles and cycles:
        print(f"FAIL: circular dependencies involving {', '.join(cycles)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
