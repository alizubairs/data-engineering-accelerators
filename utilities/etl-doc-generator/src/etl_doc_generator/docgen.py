"""Render parsed `Pipeline` models as Markdown or JSON documentation."""
from __future__ import annotations

import json

from .models import Pipeline

_STATEMENT_LABELS = {
    "CTAS": "CREATE TABLE ... AS SELECT",
    "CREATE_VIEW": "CREATE VIEW ... AS SELECT",
    "INSERT_SELECT": "INSERT INTO ... SELECT",
    "MERGE": "MERGE INTO ... USING ... ON",
}


def _mermaid_lineage(pipeline: Pipeline) -> str:
    lines = ["```mermaid", "graph LR"]
    sources = pipeline.all_source_names() or ["(no sources detected)"]
    target_node = pipeline.target.replace('"', "")
    for i, src in enumerate(sources):
        lines.append(f'    S{i}["{src}"] --> T["{target_node}"]')
    lines.append("```")
    return "\n".join(lines)


def _sources_table(pipeline: Pipeline) -> str:
    if not pipeline.sources:
        return "_No source tables detected._"
    rows = ["| Table | Alias |", "|---|---|"]
    for s in pipeline.sources:
        rows.append(f"| {s.name} | {s.alias or '-'} |")
    return "\n".join(rows)


def _joins_table(pipeline: Pipeline) -> str:
    if not pipeline.joins:
        return "_No joins detected (single-source pipeline)._"
    rows = ["| Join Type | Table | Condition |", "|---|---|---|"]
    for j in pipeline.joins:
        rows.append(f"| {j.join_type} | {j.table.display} | `{j.condition or '-'}` |")
    return "\n".join(rows)


def _columns_table(pipeline: Pipeline) -> str:
    if not pipeline.column_mappings:
        return "_No column mappings detected._"
    rows = ["| Target Column | Source Expression |", "|---|---|"]
    for c in pipeline.column_mappings:
        expr = c.expression.replace("\n", " ").replace("|", "\\|").strip()
        rows.append(f"| {c.target_column} | `{expr}` |")
    return "\n".join(rows)


def _filters_list(pipeline: Pipeline) -> str:
    if not pipeline.filters:
        return "_No filters (full source scan)._"
    return "\n".join(f"- `{f.strip()}`" for f in pipeline.filters)


def _group_by_list(pipeline: Pipeline) -> str:
    if not pipeline.group_by:
        return "_No aggregation (row-level pipeline)._"
    return "\n".join(f"- `{g.strip()}`" for g in pipeline.group_by)


def default_narrative(pipeline: Pipeline) -> str:
    """Deterministic fallback narrative, used when the GenAI layer is unavailable."""
    sources = ", ".join(pipeline.all_source_names()) or "no detected sources"
    label = _STATEMENT_LABELS.get(pipeline.statement_type, pipeline.statement_type)
    bits = [f"This {label} pipeline loads data from {sources} into **{pipeline.target}**."]
    if pipeline.joins:
        bits.append(f"It combines sources using {len(pipeline.joins)} join(s).")
    if pipeline.filters:
        bits.append(f"Rows are filtered by {len(pipeline.filters)} condition(s).")
    if pipeline.group_by:
        bits.append(f"Results are aggregated by {', '.join(pipeline.group_by)}.")
    bits.append(f"{len(pipeline.column_mappings)} target column(s) are populated.")
    return " ".join(bits)


def render_pipeline_markdown(pipeline: Pipeline, narrative: str | None = None) -> str:
    label = _STATEMENT_LABELS.get(pipeline.statement_type, pipeline.statement_type)
    sections = [
        f"# Pipeline Documentation: {pipeline.target}",
        "",
        f"**Source file:** `{pipeline.source_file}`  ",
        f"**Statement type:** {label}",
        "",
        "## Summary",
        "",
        narrative or default_narrative(pipeline),
        "",
        "## Lineage",
        "",
        _mermaid_lineage(pipeline),
        "",
        "## Sources",
        "",
        _sources_table(pipeline),
        "",
        "## Join Logic",
        "",
        _joins_table(pipeline),
        "",
        "## Column Mapping",
        "",
        _columns_table(pipeline),
        "",
        "## Business Rules / Filters",
        "",
        _filters_list(pipeline),
        "",
        "## Aggregation",
        "",
        _group_by_list(pipeline),
        "",
    ]
    return "\n".join(sections)


def render_markdown(pipelines: list[Pipeline], narratives: dict[int, str] | None = None) -> str:
    narratives = narratives or {}
    if not pipelines:
        return "# ETL Pipeline Documentation\n\n_No pipelines detected in the given input._\n"
    parts = [render_pipeline_markdown(p, narratives.get(i)) for i, p in enumerate(pipelines)]
    return "\n---\n\n".join(parts)


def render_json(pipelines: list[Pipeline]) -> str:
    return json.dumps([p.to_dict() for p in pipelines], indent=2)


RENDERERS = {
    "markdown": render_markdown,
    "json": render_json,
}
