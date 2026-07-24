"""Report renderers: console, JSON, and Markdown outputs."""
from __future__ import annotations

import json
from dataclasses import asdict

from .models import AnalysisResult, Severity

_SEV_ICON = {Severity.INFO: "ℹ", Severity.WARNING: "⚠", Severity.CRITICAL: "✖"}


def render_console(results: list[AnalysisResult]) -> str:
    lines: list[str] = []
    for r in results:
        lines.append(f"\n=== {r.source}  (score: {r.score}/100, findings: {len(r.findings)}) ===")
        if not r.findings:
            lines.append("  ✔ no anti-patterns detected")
        for f in r.findings:
            lines.append(f"  {_SEV_ICON[f.severity]} [{f.severity.value}] {f.rule_id} {f.rule_name} (line {f.line})")
            lines.append(f"      {f.snippet}")
            lines.append(f"      why: {f.explanation}")
            lines.append(f"      fix: {f.suggestion}")
    total = sum(len(r.findings) for r in results)
    lines.append(f"\n{len(results)} source(s) analysed, {total} finding(s).")
    return "\n".join(lines)


def render_json(results: list[AnalysisResult]) -> str:
    payload = [
        {
            "source": r.source,
            "score": r.score,
            "statements_analysed": r.statements_analysed,
            "findings": [asdict(f) for f in r.findings],
        }
        for r in results
    ]
    return json.dumps(payload, indent=2, default=str)


def render_markdown(results: list[AnalysisResult]) -> str:
    out = ["# SQL Optimisation Report", ""]
    for r in results:
        out.append(f"## `{r.source}` — score {r.score}/100")
        if not r.findings:
            out.append("No anti-patterns detected.")
            out.append("")
            continue
        out.append("| Line | Rule | Severity | Issue | Suggested fix |")
        out.append("|-----:|------|----------|-------|---------------|")
        for f in r.findings:
            out.append(f"| {f.line} | {f.rule_id} {f.rule_name} | {f.severity.value} "
                       f"| {f.explanation} | {f.suggestion} |")
        out.append("")
    return "\n".join(out)


RENDERERS = {"console": render_console, "json": render_json, "markdown": render_markdown}
