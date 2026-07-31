"""Renderers: Markdown, HTML (self-contained, email-able), JSON. Pure functions of Scorecard."""
from __future__ import annotations

import html
import json

from .history import PORTFOLIO_KEY, sparkline
from .models import Scorecard

_GRADE_COLOURS = {
    "A": "#1a7f37",
    "B": "#4c9a2a",
    "C": "#b58900",
    "D": "#d9730d",
    "F": "#c0392b",
}


def _delta_text(delta: float | None) -> str:
    if delta is None:
        return "first run"
    sign = "+" if delta >= 0 else ""
    return f"{sign}{delta:.2f}"


def to_markdown(card: Scorecard) -> str:
    lines: list[str] = []
    portfolio_trend = card.trends.get(PORTFOLIO_KEY)
    lines.append("# Data Quality Scorecard")
    lines.append("")
    lines.append(f"_Generated: {card.generated_at}_")
    lines.append("")
    trend_bit = ""
    if portfolio_trend:
        trend_bit = (
            f" {portfolio_trend.arrow} {_delta_text(portfolio_trend.delta)}"
            f" `{sparkline(portfolio_trend.history)}`"
        )
    lines.append(
        f"## Portfolio: **{card.portfolio_score:.2f} / 100 (Grade {card.portfolio_grade})**{trend_bit}"
    )
    lines.append("")
    if card.narrative:
        lines.append("## Executive Summary")
        lines.append("")
        lines.append(card.narrative)
        lines.append("")
    lines.append("## Datasets")
    lines.append("")
    lines.append("| Dataset | Rows | Score | Grade | Trend | Δ | History |")
    lines.append("|---------|-----:|------:|:-----:|:-----:|---:|---------|")
    for ds in sorted(card.datasets, key=lambda d: d.overall):
        trend = card.trends.get(ds.source)
        arrow = trend.arrow if trend else "•"
        delta = _delta_text(trend.delta) if trend else "first run"
        spark = f"`{sparkline(trend.history)}`" if trend and trend.history else ""
        name = ds.source.replace("|", "\\|")
        lines.append(
            f"| {name} | {ds.row_count:,} | {ds.overall:.2f} | {ds.grade} | {arrow} | {delta} | {spark} |"
        )
    lines.append("")
    lines.append("## Dimension Detail")
    lines.append("")
    for ds in sorted(card.datasets, key=lambda d: d.overall):
        lines.append(f"### {ds.source} — {ds.overall:.2f} ({ds.grade})")
        lines.append("")
        lines.append("| Dimension | Score | Detail |")
        lines.append("|-----------|------:|--------|")
        for dim in ds.dimensions:
            score = f"{dim.score:.2f}" if dim.available else "N/A"
            detail = dim.detail.replace("|", "\\|")
            lines.append(f"| {dim.dimension} | {score} | {detail} |")
        lines.append("")
    return "\n".join(lines)


def to_html(card: Scorecard) -> str:
    esc = html.escape
    colour = _GRADE_COLOURS.get(card.portfolio_grade, "#333")
    portfolio_trend = card.trends.get(PORTFOLIO_KEY)
    trend_html = ""
    if portfolio_trend:
        trend_html = (
            f" <span style='font-size:0.6em;color:#555'>{esc(portfolio_trend.arrow)} "
            f"{esc(_delta_text(portfolio_trend.delta))} "
            f"<code>{esc(sparkline(portfolio_trend.history))}</code></span>"
        )

    rows: list[str] = []
    for ds in sorted(card.datasets, key=lambda d: d.overall):
        trend = card.trends.get(ds.source)
        arrow = esc(trend.arrow) if trend else "•"
        delta = esc(_delta_text(trend.delta)) if trend else "first run"
        spark = esc(sparkline(trend.history)) if trend and trend.history else ""
        grade_colour = _GRADE_COLOURS.get(ds.grade, "#333")
        dim_cells = []
        for dim in ds.dimensions:
            value = f"{dim.score:.0f}" if dim.available else "N/A"
            dim_cells.append(
                f"<td title='{esc(dim.detail)}' style='text-align:center;padding:6px 10px'>{value}</td>"
            )
        rows.append(
            "<tr>"
            f"<td style='padding:6px 10px'>{esc(ds.source)}</td>"
            f"<td style='text-align:right;padding:6px 10px'>{ds.row_count:,}</td>"
            f"<td style='text-align:right;padding:6px 10px;font-weight:bold'>{ds.overall:.2f}</td>"
            f"<td style='text-align:center;padding:6px 10px;color:{grade_colour};font-weight:bold'>"
            f"{esc(ds.grade)}</td>"
            f"<td style='text-align:center;padding:6px 10px'>{arrow} {delta}</td>"
            f"<td style='padding:6px 10px'><code>{spark}</code></td>"
            + "".join(dim_cells)
            + "</tr>"
        )

    dim_headers = "".join(
        f"<th style='padding:6px 10px'>{esc(d.dimension.title())}</th>"
        for d in (card.datasets[0].dimensions if card.datasets else [])
    )
    narrative_html = (
        f"<div style='background:#f6f8fa;border-radius:8px;padding:14px 18px;margin:16px 0'>"
        f"<h2 style='margin-top:0'>Executive Summary</h2><p>{esc(card.narrative)}</p></div>"
        if card.narrative
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Data Quality Scorecard</title></head>
<body style="font-family:Segoe UI,Arial,sans-serif;max-width:960px;margin:24px auto;color:#24292f">
<h1 style="margin-bottom:4px">Data Quality Scorecard</h1>
<p style="color:#57606a;margin-top:0">Generated: {esc(card.generated_at)}</p>
<p style="font-size:2em;margin:12px 0">
  <span style="color:{colour};font-weight:bold">{card.portfolio_score:.2f}</span>
  <span style="font-size:0.6em;color:#57606a">/ 100 — Grade
  <b style="color:{colour}">{esc(card.portfolio_grade)}</b></span>{trend_html}
</p>
{narrative_html}
<table style="border-collapse:collapse;width:100%" border="1" cellspacing="0"
       bordercolor="#d0d7de">
<thead style="background:#f6f8fa">
<tr><th style='padding:6px 10px'>Dataset</th><th style='padding:6px 10px'>Rows</th>
<th style='padding:6px 10px'>Score</th><th style='padding:6px 10px'>Grade</th>
<th style='padding:6px 10px'>Trend</th><th style='padding:6px 10px'>History</th>{dim_headers}</tr>
</thead>
<tbody>
{''.join(rows)}
</tbody>
</table>
<p style="color:#57606a;font-size:0.85em">Hover a dimension cell for detail. N/A dimensions are
excluded from weighting. Generated by dq-scorecard (DEA-005).</p>
</body>
</html>
"""


def to_json(card: Scorecard) -> str:
    return json.dumps(card.to_dict(), indent=2, ensure_ascii=False)
