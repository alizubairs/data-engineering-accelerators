"""Renderers: Mermaid flowchart, Markdown report, JSON document."""
from __future__ import annotations

import json
import re

from .graph import LineageGraph
from .models import ImpactResult

_KIND_ORDER = {"source": 0, "transform": 1, "sink": 2, "isolated": 3}


def _mermaid_id(name: str) -> str:
    return re.sub(r"\W", "_", name)


def _mermaid_label(name: str) -> str:
    return name.replace('"', "'")


def render_mermaid(graph: LineageGraph) -> str:
    lines = ["flowchart LR"]
    for node in sorted(graph.nodes.values(), key=lambda n: (_KIND_ORDER[n.kind], n.name.lower())):
        nid = _mermaid_id(node.name)
        label = _mermaid_label(node.name)
        if node.kind == "source":
            lines.append(f'    {nid}[("{label}")]:::source')
        elif node.kind == "sink":
            lines.append(f'    {nid}[["{label}"]]:::sink')
        else:
            lines.append(f'    {nid}["{label}"]:::transform')
    for e in sorted(graph.edges, key=lambda e: (e.source.lower(), e.target.lower())):
        lines.append(f"    {_mermaid_id(e.source)} -->|{e.statement_type}| {_mermaid_id(e.target)}")
    lines += [
        "    classDef source fill:#e8f4e8,stroke:#2e7d32",
        "    classDef transform fill:#e3f2fd,stroke:#1565c0",
        "    classDef sink fill:#fff3e0,stroke:#ef6c00",
    ]
    return "\n".join(lines) + "\n"


def default_narrative(graph: LineageGraph) -> str:
    s = graph.summary()
    cycles = graph.cycle_nodes()
    multi = graph.multi_writers()
    parts = [
        f"The estate contains {s['nodes']} tables/views connected by {s['edges']} lineage edges: "
        f"{s['sources']} external source(s), {s['transforms']} intermediate transform(s), and "
        f"{s['sinks']} final sink(s)."
    ]
    if cycles:
        parts.append(f"{len(cycles)} node(s) participate in circular dependencies — review required.")
    if multi:
        parts.append(f"{len(multi)} table(s) are written by more than one file (multi-writer risk).")
    if not cycles and not multi:
        parts.append("No circular dependencies or multi-writer conflicts detected.")
    return " ".join(parts)


def render_markdown(
    graph: LineageGraph,
    scan_root: str,
    files_scanned: int,
    warnings: list[str],
    impact: ImpactResult | None = None,
    narrative: str | None = None,
) -> str:
    s = graph.summary()
    out: list[str] = ["# ETL Lineage Report", ""]
    out.append(f"Scanned `{scan_root}` — {files_scanned} SQL file(s).")
    out.append("")
    out.append("## Summary")
    out.append("")
    out.append(narrative or default_narrative(graph))
    out.append("")
    out.append("| Metric | Value |")
    out.append("|--------|-------|")
    out.append(f"| Tables/views | {s['nodes']} |")
    out.append(f"| Lineage edges | {s['edges']} |")
    out.append(f"| External sources | {s['sources']} |")
    out.append(f"| Transforms | {s['transforms']} |")
    out.append(f"| Final sinks | {s['sinks']} |")
    out.append("")

    out.append("## Diagram")
    out.append("")
    out.append("```mermaid")
    out.append(render_mermaid(graph).rstrip())
    out.append("```")
    out.append("")

    out.append("## Node Inventory")
    out.append("")
    out.append("| Table/View | Kind | Written by | Read by |")
    out.append("|------------|------|-----------|---------|")
    for node in sorted(graph.nodes.values(), key=lambda n: (_KIND_ORDER[n.kind], n.name.lower())):
        out.append(
            f"| {node.name} | {node.kind} | {', '.join(sorted(node.written_by)) or '—'} "
            f"| {', '.join(sorted(node.read_by)) or '—'} |"
        )
    out.append("")

    out.append("## Edges")
    out.append("")
    out.append("| Source | Target | Statement | File |")
    out.append("|--------|--------|-----------|------|")
    for e in sorted(graph.edges, key=lambda e: (e.source.lower(), e.target.lower(), e.file)):
        out.append(f"| {e.source} | {e.target} | {e.statement_type} | {e.file} |")
    out.append("")

    if impact is not None:
        out.append(f"## Impact Analysis — {impact.table}")
        out.append("")
        out.append(f"**Upstream (depends on, {len(impact.upstream)}):** "
                   + (", ".join(impact.upstream) or "none"))
        out.append("")
        out.append(f"**Downstream (impacted by changes, {len(impact.downstream)}):** "
                   + (", ".join(impact.downstream) or "none"))
        out.append("")

    cycles = graph.cycle_nodes()
    multi = graph.multi_writers()
    out.append("## Warnings")
    out.append("")
    if cycles:
        out.append(f"- **Circular dependencies** involving: {', '.join(cycles)}")
    for table, files in sorted(multi.items()):
        out.append(f"- **Multi-writer**: `{table}` written by {len(files)} files: {', '.join(files)}")
    for w in warnings:
        out.append(f"- {w}")
    if not cycles and not multi and not warnings:
        out.append("None.")
    out.append("")
    return "\n".join(out)


def render_json(
    graph: LineageGraph,
    scan_root: str,
    files_scanned: int,
    warnings: list[str],
    impact: ImpactResult | None = None,
) -> str:
    doc = {
        "tool": "etl-lineage-graph-builder",
        "version": "0.1.0",
        "scan_root": scan_root,
        "files_scanned": files_scanned,
        "summary": graph.summary(),
        "nodes": [
            {
                "name": n.name,
                "kind": n.kind,
                "written_by": sorted(n.written_by),
                "read_by": sorted(n.read_by),
            }
            for n in sorted(graph.nodes.values(), key=lambda n: n.name.lower())
        ],
        "edges": [
            {
                "source": e.source,
                "target": e.target,
                "statement_type": e.statement_type,
                "file": e.file,
            }
            for e in sorted(graph.edges, key=lambda e: (e.source.lower(), e.target.lower(), e.file))
        ],
        "cycles": graph.cycle_nodes(),
        "multi_writers": graph.multi_writers(),
        "warnings": warnings,
    }
    if impact is not None:
        doc["impact"] = {
            "table": impact.table,
            "upstream": impact.upstream,
            "downstream": impact.downstream,
        }
    return json.dumps(doc, indent=2, sort_keys=False) + "\n"
