"""Optional GenAI executive commentary. Degrades gracefully to a deterministic template.

Only dataset names, scores, grades, and trend deltas are sent to the API — never raw data
values or column-level statistics.
"""
from __future__ import annotations

import json
import os

from .history import PORTFOLIO_KEY
from .models import DatasetScore, Trend

_MODEL = os.environ.get("DQ_SCORECARD_MODEL", "claude-sonnet-5")
_MAX_TOKENS = 500


def template_narrative(
    datasets: list[DatasetScore],
    portfolio_score: float,
    portfolio_grade: str,
    trends: dict[str, Trend],
) -> str:
    """Deterministic summary used when GenAI is unavailable."""
    if not datasets:
        return "No datasets were scored."
    parts: list[str] = [
        f"Portfolio health is {portfolio_score:.1f}/100 (grade {portfolio_grade}) "
        f"across {len(datasets)} dataset(s)."
    ]
    portfolio_trend = trends.get(PORTFOLIO_KEY)
    if portfolio_trend and portfolio_trend.delta is not None:
        direction = (
            "improved" if portfolio_trend.delta > 0.05
            else "declined" if portfolio_trend.delta < -0.05
            else "held steady"
        )
        parts.append(f"The portfolio {direction} by {abs(portfolio_trend.delta):.2f} points since the last run.")
    worst = min(datasets, key=lambda d: d.overall)
    best = max(datasets, key=lambda d: d.overall)
    parts.append(f"Weakest dataset: {worst.source} ({worst.overall:.1f}, grade {worst.grade}).")
    if best.source != worst.source:
        parts.append(f"Strongest dataset: {best.source} ({best.overall:.1f}, grade {best.grade}).")
    movers = [
        t for t in trends.values()
        if t.source != PORTFOLIO_KEY and t.delta is not None and abs(t.delta) >= 1.0
    ]
    if movers:
        biggest = max(movers, key=lambda t: abs(t.delta))
        parts.append(f"Biggest mover: {biggest.source} ({biggest.arrow} {biggest.delta:+.2f}).")
    return " ".join(parts)


def _payload(datasets: list[DatasetScore], trends: dict[str, Trend]) -> str:
    return json.dumps(
        {
            "datasets": [
                {"source": d.source, "overall": d.overall, "grade": d.grade} for d in datasets
            ],
            "trends": {k: {"delta": t.delta, "arrow": t.arrow} for k, t in trends.items()},
        }
    )


def narrate(
    datasets: list[DatasetScore],
    portfolio_score: float,
    portfolio_grade: str,
    trends: dict[str, Trend],
    use_ai: bool = False,
) -> str:
    """Return executive commentary; uses Claude only if use_ai and an API key is set."""
    fallback = template_narrative(datasets, portfolio_score, portfolio_grade, trends)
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
                        "You are a data governance lead writing for executives. Below are data "
                        "quality scores and trends (no raw data). Write a concise executive summary "
                        "(max 5 sentences): overall health, direction of travel, and where "
                        "remediation effort should go first.\n\n"
                        f"Portfolio: {portfolio_score:.2f}/100 grade {portfolio_grade}\n"
                        + _payload(datasets, trends)
                    ),
                }
            ],
        )
        text = "".join(block.text for block in response.content if hasattr(block, "text")).strip()
        return text or fallback
    except Exception:  # noqa: BLE001 — any API failure degrades gracefully
        return fallback
