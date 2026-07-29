"""Render a list of MappingRow as Markdown, CSV, or JSON."""
from __future__ import annotations

import csv
import io
import json

from .models import MappingRow

_STATUS_ICON = {
    "matched": "✅",
    "type_mismatch": "⚠️",
    "unmapped_source": "🔴",
    "unmapped_target": "🟡",
}

_CSV_HEADER = [
    "source_column", "source_type", "target_column", "target_type",
    "match_method", "confidence", "status", "note",
]


def summarize(rows: list[MappingRow]) -> dict[str, int]:
    summary = {
        "total_rows": len(rows),
        "matched": 0,
        "type_mismatch": 0,
        "unmapped_source": 0,
        "unmapped_target": 0,
    }
    for r in rows:
        summary[r.status] = summary.get(r.status, 0) + 1
    return summary


def to_markdown(rows: list[MappingRow], source_table: str, target_table: str) -> str:
    lines = [
        f"# Source-to-Target Mapping: `{source_table}` → `{target_table}`",
        "",
        "| Source Column | Source Type | Target Column | Target Type | Match | Confidence | Status | Note |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        icon = _STATUS_ICON.get(r.status, "")
        lines.append(
            "| {sc} | {st} | {tc} | {tt} | {m} | {conf:.2f} | {icon} {status} | {note} |".format(
                sc=r.source_column or "—",
                st=r.source_type or "—",
                tc=r.target_column or "—",
                tt=r.target_type or "—",
                m=r.match_method,
                conf=r.confidence,
                icon=icon,
                status=r.status,
                note=r.note or "",
            )
        )

    summary = summarize(rows)
    lines += ["", "## Summary", ""]
    lines.append(f"- **Total rows**: {summary['total_rows']}")
    lines.append(f"- **Matched**: {summary['matched']}")
    lines.append(f"- **Type mismatches**: {summary['type_mismatch']}")
    lines.append(f"- **Unmapped source columns (data-loss risk)**: {summary['unmapped_source']}")
    lines.append(f"- **Unmapped target columns (needs default/derivation)**: {summary['unmapped_target']}")
    return "\n".join(lines) + "\n"


def to_csv(rows: list[MappingRow]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_CSV_HEADER)
    for r in rows:
        writer.writerow([
            r.source_column or "", r.source_type or "",
            r.target_column or "", r.target_type or "",
            r.match_method, r.confidence, r.status, r.note,
        ])
    return buf.getvalue()


def to_json(rows: list[MappingRow], source_table: str, target_table: str) -> str:
    payload = {
        "source_table": source_table,
        "target_table": target_table,
        "summary": summarize(rows),
        "mappings": [
            {
                "source_column": r.source_column,
                "source_type": r.source_type,
                "target_column": r.target_column,
                "target_type": r.target_type,
                "match_method": r.match_method,
                "confidence": r.confidence,
                "status": r.status,
                "note": r.note,
            }
            for r in rows
        ],
    }
    return json.dumps(payload, indent=2)

