"""Renderers: Markdown, JSON, CSV. Pure functions of TableProfile (+ violations)."""
from __future__ import annotations

import csv
import io
import json

from .checks import Violation
from .models import TableProfile

_COLUMN_FIELDS = [
    "name", "inferred_type", "total_count", "null_count", "null_pct", "distinct_count",
    "min_value", "max_value", "mean", "std_dev", "min_length", "max_length", "avg_length",
    "is_candidate_key",
]


def to_markdown(
    profile: TableProfile,
    violations: list[Violation] | None = None,
    narrative: str | None = None,
    include_samples: bool = True,
) -> str:
    lines: list[str] = []
    lines.append(f"# Data Profile: `{profile.source}`")
    lines.append("")
    lines.append(f"- Rows: **{profile.row_count:,}**")
    lines.append(f"- Columns: **{profile.column_count}**")
    lines.append(f"- Malformed rows: **{profile.malformed_row_count:,}**")
    keys = [c.name for c in profile.columns if c.is_candidate_key]
    lines.append(f"- Candidate key column(s): **{', '.join(keys) if keys else 'none detected'}**")
    lines.append("")

    if narrative:
        lines.append("## Summary")
        lines.append("")
        lines.append(narrative)
        lines.append("")

    lines.append("## Column Profiles")
    lines.append("")
    lines.append("| # | Column | Type | Nulls | Null % | Distinct | Min | Max | Mean | Std Dev | Key? |")
    lines.append("|---|--------|------|-------|--------|----------|-----|-----|------|---------|------|")
    for c in profile.columns:
        distinct = f"{c.distinct_count:,}{'+' if c.distinct_overflow else ''}"
        lines.append(
            f"| {c.position} | `{c.name}` | {c.inferred_type} | {c.null_count:,} | {c.null_pct}% "
            f"| {distinct} | {_cell(c.min_value)} | {_cell(c.max_value)} "
            f"| {_cell(c.mean)} | {_cell(c.std_dev)} | {'✅' if c.is_candidate_key else ''} |"
        )
    lines.append("")

    if include_samples:
        lines.append("## Top Values")
        lines.append("")
        for c in profile.columns:
            if not c.top_values:
                continue
            tops = ", ".join(f"`{v}` ({n:,})" for v, n in c.top_values)
            lines.append(f"- **{c.name}**: {tops}")
        lines.append("")

    if violations is not None:
        lines.append("## Check Results")
        lines.append("")
        if not violations:
            lines.append("✅ All checks passed.")
        else:
            lines.append(f"❌ **{len(violations)} violation(s):**")
            lines.append("")
            for v in violations:
                lines.append(f"- `{v.scope}` — **{v.rule}**: expected {v.expected}, got {v.actual}")
        lines.append("")

    return "\n".join(lines)


def _cell(value: object) -> str:
    if value is None:
        return "—"
    text = str(value)
    if len(text) > 30:
        text = text[:27] + "..."
    return text.replace("|", "\\|")


def to_json(
    profile: TableProfile,
    violations: list[Violation] | None = None,
    narrative: str | None = None,
    include_samples: bool = True,
) -> str:
    data = profile.to_dict()
    if not include_samples:
        for col in data["columns"]:
            col["top_values"] = []
    if narrative:
        data["narrative"] = narrative
    if violations is not None:
        data["violations"] = [v.to_dict() for v in violations]
        data["checks_passed"] = not violations
    return json.dumps(data, indent=2, ensure_ascii=False)


def to_csv(profile: TableProfile) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(_COLUMN_FIELDS)
    for c in profile.columns:
        d = c.to_dict()
        writer.writerow([d[f] for f in _COLUMN_FIELDS])
    return buffer.getvalue()
