"""Optional GenAI layer. Activates only when ANTHROPIC_API_KEY is set and the
`anthropic` package is installed. The core matching/report pipeline never
requires it — every row already carries a deterministic templated note from
the matcher, so the AI layer only *upgrades* non-trivial rows in place.
"""
from __future__ import annotations

import os

from .models import MappingRow

_MODEL = "claude-sonnet-5"

_PROMPT = """You are a senior data migration engineer writing a Source-to-Target \
Mapping document. In one short plain-English sentence, explain the \
transformation rationale or risk an ETL developer should know for this row.

Source column: {source_column} ({source_type})
Target column: {target_column} ({target_type})
Match method: {match_method}
Status: {status}
"""


def genai_available() -> bool:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return False
    try:
        import anthropic  # noqa: F401

        return True
    except ImportError:
        return False


def enrich_with_rationale(rows: list[MappingRow], use_ai: bool = False) -> list[MappingRow]:
    """Replace the templated note on non-trivial rows with a Claude-generated
    rationale. Degrades to the existing deterministic note for every row when
    `use_ai` is False, or when GenAI is unavailable (no key / no package /
    API error) — the utility is fully useful with zero configuration.
    """
    if not use_ai or not genai_available():
        return rows

    import anthropic

    client = anthropic.Anthropic()
    for row in rows:
        if row.status == "matched" and row.match_method == "exact":
            continue  # trivial row, template note is already sufficient
        try:
            rationale = _ask_claude(client, row)
            if rationale:
                row.note = rationale
        except Exception:
            # Any API/network failure: keep the existing deterministic note.
            continue
    return rows


def _ask_claude(client, row: MappingRow) -> str:
    prompt = _PROMPT.format(
        source_column=row.source_column or "(none)",
        source_type=row.source_type or "(none)",
        target_column=row.target_column or "(none)",
        target_type=row.target_type or "(none)",
        match_method=row.match_method,
        status=row.status,
    )
    message = client.messages.create(
        model=_MODEL,
        max_tokens=120,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in message.content if hasattr(block, "text")).strip()
