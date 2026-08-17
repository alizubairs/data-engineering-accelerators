"""Optional GenAI narrative layer. Activates only when ANTHROPIC_API_KEY is set
and the `anthropic` package is installed. Only table names and aggregate counts
are sent — never SQL bodies. The core utility never requires this module;
`render.default_narrative` is used otherwise.
"""
from __future__ import annotations

import os

from .graph import LineageGraph

_PROMPT = """You are a senior data engineer summarising an ETL estate for a delivery lead.
Write one concise paragraph (plain English) describing the topology below: where data
enters, how it flows, where it lands, and any governance risks worth attention.

Node/edge counts: {summary}
External sources: {sources}
Final sinks: {sinks}
Nodes in circular dependencies: {cycles}
Tables written by multiple files: {multi}
"""


def genai_available() -> bool:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return False
    try:
        import anthropic  # noqa: F401
        return True
    except ImportError:
        return False


def suggest_narrative(graph: LineageGraph, model: str = "claude-sonnet-5") -> str | None:
    """Return an AI-written estate narrative, or None if the GenAI layer is unavailable."""
    if not genai_available():
        return None
    import anthropic

    names = {kind: [n.name for n in graph.nodes.values() if n.kind == kind] for kind in ("source", "sink")}
    prompt = _PROMPT.format(
        summary=graph.summary(),
        sources=", ".join(sorted(names["source"])) or "none",
        sinks=", ".join(sorted(names["sink"])) or "none",
        cycles=", ".join(graph.cycle_nodes()) or "none",
        multi=", ".join(sorted(graph.multi_writers())) or "none",
    )
    client = anthropic.Anthropic()
    message = client.messages.create(
        model=model,
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in message.content if hasattr(block, "text"))
