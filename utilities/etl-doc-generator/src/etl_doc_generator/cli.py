"""CLI entry point.

Usage:
    etl-doc path/to/pipeline.sql [more paths ...] [--format markdown|json]
            [--output-dir docs_out] [--ai]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .docgen import RENDERERS, render_markdown
from .genai import suggest_narrative
from .parser import parse_file, parse_paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="etl-doc",
        description="Static ETL SQL parser and documentation generator.",
    )
    parser.add_argument("paths", nargs="+", help="SQL files or directories")
    parser.add_argument("--format", choices=list(RENDERERS), default="markdown")
    parser.add_argument("--output-dir", type=Path, default=None,
                         help="Write one file per input SQL file into this directory "
                              "(default: print combined output to stdout)")
    parser.add_argument("--ai", action="store_true",
                         help="Use GenAI narrative summaries (requires ANTHROPIC_API_KEY); "
                              "falls back to a deterministic summary otherwise")
    args = parser.parse_args(argv)

    input_paths = [Path(p) for p in args.paths]

    if not args.output_dir:
        pipelines = parse_paths(input_paths)
        if not pipelines:
            print("No ETL pipelines detected in the given input.", file=sys.stderr)
            return 1
        if args.format == "markdown":
            narratives = _build_narratives(pipelines, args.ai)
            print(render_markdown(pipelines, narratives))
        else:
            print(RENDERERS[args.format](pipelines))
        return 0

    args.output_dir.mkdir(parents=True, exist_ok=True)
    total = 0
    for path in input_paths:
        files = sorted(path.rglob("*.sql")) if path.is_dir() else [path]
        for f in files:
            pipelines = parse_file(f)
            if not pipelines:
                continue
            total += len(pipelines)
            if args.format == "markdown":
                narratives = _build_narratives(pipelines, args.ai)
                content = render_markdown(pipelines, narratives)
                out_path = args.output_dir / f"{f.stem}.md"
            else:
                content = RENDERERS[args.format](pipelines)
                out_path = args.output_dir / f"{f.stem}.json"
            out_path.write_text(content, encoding="utf-8")
            print(f"Wrote {out_path}")

    if total == 0:
        print("No ETL pipelines detected in the given input.", file=sys.stderr)
        return 1
    return 0


def _build_narratives(pipelines, use_ai: bool) -> dict[int, str]:
    narratives: dict[int, str] = {}
    if not use_ai:
        return narratives
    for i, p in enumerate(pipelines):
        narrative = suggest_narrative(p)
        if narrative:
            narratives[i] = narrative
    return narratives


if __name__ == "__main__":
    sys.exit(main())
