"""Matching engine: builds a column-level source-to-target mapping.

Exact normalised-name matches are taken first, then fuzzy name matches
(stdlib ``difflib``) for renamed columns, assigned greedily by descending
score so no column on either side is claimed twice. Every source column
without a target match is reported as ``unmapped_source`` (potential
data-loss risk); every target column without a source match is reported as
``unmapped_target`` (needs a default value or derivation rule). Matched pairs
whose type families differ are flagged ``type_mismatch``.
"""
from __future__ import annotations

import difflib

from .models import ColumnDef, MappingRow, TableSchema

DEFAULT_FUZZY_CUTOFF = 0.6

_UNMAPPED_SOURCE_NOTE = (
    "No target column found — potential data-loss risk; confirm decommission "
    "or add an explicit mapping."
)
_UNMAPPED_TARGET_NOTE = (
    "No source column found — target needs a default value or a derivation rule."
)


def match_schemas(
    source: TableSchema,
    target: TableSchema,
    fuzzy_cutoff: float = DEFAULT_FUZZY_CUTOFF,
) -> list[MappingRow]:
    """Return a best-effort list of MappingRow covering every column on both sides."""
    candidates: list[tuple[float, str, ColumnDef, ColumnDef]] = []
    for s in source.columns:
        for t in target.columns:
            if s.normalized_name and s.normalized_name == t.normalized_name:
                candidates.append((1.0, "exact", s, t))
            else:
                ratio = difflib.SequenceMatcher(None, s.normalized_name, t.normalized_name).ratio()
                if ratio >= fuzzy_cutoff:
                    candidates.append((ratio, "fuzzy", s, t))

    # Highest score first; stable sort keeps original candidate order as tiebreak.
    candidates.sort(key=lambda c: c[0], reverse=True)

    assigned: dict[str, tuple[ColumnDef, str, float]] = {}
    used_targets: set[str] = set()
    for score, method, s, t in candidates:
        if s.name in assigned or t.name in used_targets:
            continue
        assigned[s.name] = (t, method, score)
        used_targets.add(t.name)

    rows: list[MappingRow] = []
    for s in source.columns:
        if s.name in assigned:
            t, method, score = assigned[s.name]
            status = "matched" if s.family == t.family else "type_mismatch"
            rows.append(
                MappingRow(
                    source_column=s.name,
                    source_type=s.raw_type,
                    target_column=t.name,
                    target_type=t.raw_type,
                    match_method=method,
                    confidence=round(score, 2),
                    status=status,
                    note=_match_note(status, method, s, t),
                )
            )
        else:
            rows.append(
                MappingRow(
                    source_column=s.name,
                    source_type=s.raw_type,
                    target_column=None,
                    target_type=None,
                    match_method="none",
                    confidence=0.0,
                    status="unmapped_source",
                    note=_UNMAPPED_SOURCE_NOTE,
                )
            )

    for t in target.columns:
        if t.name not in used_targets:
            rows.append(
                MappingRow(
                    source_column=None,
                    source_type=None,
                    target_column=t.name,
                    target_type=t.raw_type,
                    match_method="none",
                    confidence=0.0,
                    status="unmapped_target",
                    note=_UNMAPPED_TARGET_NOTE,
                )
            )

    return rows


def _match_note(status: str, method: str, s: ColumnDef, t: ColumnDef) -> str:
    if status == "type_mismatch":
        return (
            f"Type family mismatch: source {s.family} ({s.raw_type}) -> "
            f"target {t.family} ({t.raw_type}); explicit CAST/transformation required."
        )
    if method == "exact":
        return "Exact name match, compatible types."
    return "Fuzzy name match, compatible types — confirm this is the intended pairing."
