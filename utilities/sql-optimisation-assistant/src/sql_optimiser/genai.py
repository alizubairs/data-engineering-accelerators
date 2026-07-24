"""Optional GenAI advisor. Activates only when ANTHROPIC_API_KEY is set
and the `anthropic` package is installed. The core utility never requires it.
"""
from __future__ import annotations

import os

from .models import AnalysisResult

_PROMPT = """You are a senior Snowflake/ANSI SQL performance engineer.
Given this SQL and the static-analysis findings, produce an optimised rewrite.
Preserve semantics exactly; explain each change in one line.

SQL:
{sql}

Findings:
{findings}
"""


def genai_available() -> bool:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return False
    try:
        import anthropic  # noqa: F401
        return True
    except ImportError:
        return False


def suggest_rewrite(sql: str, result: AnalysisResult, model: str = "claude-sonnet-5") -> str:
    """Return a GenAI rewrite proposal, or a clear message if unavailable."""
    if not genai_available():
        return ("GenAI layer inactive: set ANTHROPIC_API_KEY and `pip install "
                "sql-optimisation-assistant[genai]` to enable AI rewrites.")
    import anthropic

    client = anthropic.Anthropic()
    findings_text = "\n".join(
        f"- line {f.line} [{f.severity.value}] {f.rule_name}: {f.explanation}"
        for f in result.findings
    ) or "- none"
    message = client.messages.create(
        model=model,
        max_tokens=2000,
        messages=[{"role": "user",
                   "content": _PROMPT.format(sql=sql, findings=findings_text)}],
    )
    return "".join(block.text for block in message.content if hasattr(block, "text"))
