"""Optional GenAI narrative layer. Activates only when ANTHROPIC_API_KEY is set
and the `anthropic` package is installed. The core utility never requires it;
`docgen.default_narrative` is used otherwise.
"""
from __future__ import annotations

import os

from .models import Pipeline

_PROMPT = """You are a senior data engineer writing documentation for a colleague.
Given this parsed ETL pipeline metadata, write one concise paragraph (plain English,
no jargon dump) explaining what the pipeline does: what it loads, from where, any
filtering/joins/aggregation, and what it produces.

Target table: {target}
Statement type: {statement_type}
Sources: {sources}
Joins: {joins}
Filters: {filters}
Group by: {group_by}
Column mappings: {columns}
"""


def genai_available() -> bool:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return False
    try:
        import anthropic  # noqa: F401
        return True
    except ImportError:
        return False


def suggest_narrative(pipeline: Pipeline, model: str = "claude-sonnet-5") -> str | None:
    """Return an AI-written narrative, or None if the GenAI layer is unavailable."""
    if not genai_available():
        return None
    import anthropic

    client = anthropic.Anthropic()
    prompt = _PROMPT.format(
        target=pipeline.target,
        statement_type=pipeline.statement_type,
        sources=", ".join(pipeline.all_source_names()) or "none detected",
        joins="; ".join(f"{j.join_type} {j.table.display} ON {j.condition}" for j in pipeline.joins) or "none",
        filters="; ".join(pipeline.filters) or "none",
        group_by=", ".join(pipeline.group_by) or "none",
        columns="; ".join(f"{c.target_column} = {c.expression}" for c in pipeline.column_mappings) or "none",
    )
    message = client.messages.create(
        model=model,
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in message.content if hasattr(block, "text"))
