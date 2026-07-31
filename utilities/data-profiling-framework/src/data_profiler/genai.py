"""Optional GenAI narrative layer. Degrades gracefully to a deterministic template.

Only column names, inferred types, and aggregate statistics are sent to the API —
never raw data values (top values are excluded from the API payload).
"""
from __future__ import annotations

import json
import os

from .models import TableProfile

_MODEL = os.environ.get("DATA_PROFILE_MODEL", "claude-sonnet-5")
_MAX_TOKENS = 600


def template_narrative(profile: TableProfile) -> str:
    """Deterministic summary used when GenAI is unavailable."""
    findings: list[str] = []
    worst_null = max(profile.columns, key=lambda c: c.null_pct, default=None)
    if worst_null and worst_null.null_pct > 0:
        findings.append(f"highest null rate is `{worst_null.name}` at {worst_null.null_pct}%")
    keys = [c.name for c in profile.columns if c.is_candidate_key]
    if keys:
        findings.append(f"candidate key(s): {', '.join(f'`{k}`' for k in keys)}")
    else:
        findings.append("no single-column candidate key detected")
    empty = [c.name for c in profile.columns if c.inferred_type == "empty"]
    if empty:
        findings.append(f"entirely empty column(s): {', '.join(f'`{e}`' for e in empty)}")
    if profile.malformed_row_count:
        findings.append(f"{profile.malformed_row_count:,} malformed row(s) detected")
    return (
        f"Profiled {profile.row_count:,} rows across {profile.column_count} columns; "
        + "; ".join(findings) + "."
    )


def _profile_payload(profile: TableProfile) -> str:
    data = profile.to_dict()
    for col in data["columns"]:
        col.pop("top_values", None)  # never send raw data values
    return json.dumps(data)


def narrate(profile: TableProfile, use_ai: bool = False) -> str:
    """Return a narrative summary; uses Claude only if use_ai and an API key is set."""
    fallback = template_narrative(profile)
    if not use_ai or not os.environ.get("ANTHROPIC_API_KEY"):
        return fallback
    try:
        from anthropic import Anthropic  # deferred import: optional dependency

        client = Anthropic()
        response = client.messages.create(
            model=_MODEL,
            max_tokens=_MAX_TOKENS,
            messages=[
                {
                    "role": "user",
                    "content": (
                        "You are a data quality analyst. Below is a JSON data profile of a file "
                        "(aggregate statistics only). Write a concise executive summary (max 5 sentences) "
                        "of the most important data quality findings a delivery team should act on:\n\n"
                        + _profile_payload(profile)
                    ),
                }
            ],
        )
        text = "".join(block.text for block in response.content if hasattr(block, "text")).strip()
        return text or fallback
    except Exception:  # noqa: BLE001 — any API failure degrades gracefully
        return fallback
