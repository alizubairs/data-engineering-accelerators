"""Dataclasses describing a profiling result."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ColumnProfile:
    """Aggregate statistics for a single column."""

    name: str
    position: int
    inferred_type: str  # int | float | bool | date | datetime | string | empty
    total_count: int = 0
    null_count: int = 0
    distinct_count: int = 0
    distinct_overflow: bool = False  # True if distinct tracking cap was hit
    min_value: str | None = None
    max_value: str | None = None
    mean: float | None = None
    std_dev: float | None = None
    min_length: int | None = None
    max_length: int | None = None
    avg_length: float | None = None
    top_values: list[tuple[str, int]] = field(default_factory=list)
    is_candidate_key: bool = False

    @property
    def null_pct(self) -> float:
        if self.total_count == 0:
            return 0.0
        return round(100.0 * self.null_count / self.total_count, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "position": self.position,
            "inferred_type": self.inferred_type,
            "total_count": self.total_count,
            "null_count": self.null_count,
            "null_pct": self.null_pct,
            "distinct_count": self.distinct_count,
            "distinct_overflow": self.distinct_overflow,
            "min_value": self.min_value,
            "max_value": self.max_value,
            "mean": self.mean,
            "std_dev": self.std_dev,
            "min_length": self.min_length,
            "max_length": self.max_length,
            "avg_length": self.avg_length,
            "top_values": [{"value": v, "count": c} for v, c in self.top_values],
            "is_candidate_key": self.is_candidate_key,
        }


@dataclass
class TableProfile:
    """Profile of a whole file/table."""

    source: str
    row_count: int
    column_count: int
    malformed_row_count: int
    columns: list[ColumnProfile] = field(default_factory=list)

    def column(self, name: str) -> ColumnProfile | None:
        for col in self.columns:
            if col.name == name:
                return col
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "row_count": self.row_count,
            "column_count": self.column_count,
            "malformed_row_count": self.malformed_row_count,
            "columns": [c.to_dict() for c in self.columns],
        }
