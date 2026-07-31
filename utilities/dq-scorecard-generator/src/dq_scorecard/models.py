"""Dataclasses for scorecard results. Pure data, no I/O."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

DIMENSIONS = ("completeness", "uniqueness", "validity", "conformity", "freshness")

DEFAULT_WEIGHTS: dict[str, float] = {
    "completeness": 0.30,
    "uniqueness": 0.20,
    "validity": 0.25,
    "conformity": 0.15,
    "freshness": 0.10,
}

DEFAULT_GRADE_BANDS: list[tuple[float, str]] = [
    (95.0, "A"),
    (85.0, "B"),
    (70.0, "C"),
    (50.0, "D"),
    (0.0, "F"),
]


@dataclass
class ColumnSummary:
    """The subset of DEA-004 column stats the scorer needs."""

    name: str
    null_pct: float
    total_count: int
    null_count: int
    distinct_count: int
    distinct_overflow: bool
    is_candidate_key: bool


@dataclass
class ProfileSummary:
    """Validated, minimal view of one DEA-004 profile JSON."""

    path: str
    source: str
    row_count: int
    malformed_row_count: int
    columns: list[ColumnSummary] = field(default_factory=list)
    violation_count: int | None = None  # None => checks were not run
    profile_age_hours: float | None = None  # None => file mtime unavailable

    def column(self, name: str) -> ColumnSummary | None:
        for col in self.columns:
            if col.name == name:
                return col
        return None


@dataclass
class DimensionScore:
    """Score for one DQ dimension. score=None means N/A (excluded from weighting)."""

    dimension: str
    score: float | None
    detail: str = ""

    @property
    def available(self) -> bool:
        return self.score is not None

    def to_dict(self) -> dict[str, Any]:
        return {"dimension": self.dimension, "score": self.score, "detail": self.detail}


@dataclass
class DatasetScore:
    """Weighted scorecard entry for one dataset."""

    source: str
    row_count: int
    overall: float
    grade: str
    dimensions: list[DimensionScore] = field(default_factory=list)

    def dimension(self, name: str) -> DimensionScore | None:
        for d in self.dimensions:
            if d.dimension == name:
                return d
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "row_count": self.row_count,
            "overall": self.overall,
            "grade": self.grade,
            "dimensions": [d.to_dict() for d in self.dimensions],
        }


@dataclass
class Trend:
    """Run-over-run movement for one dataset (or the portfolio)."""

    source: str
    previous: float | None
    current: float
    history: list[float] = field(default_factory=list)  # oldest → newest, incl. current

    @property
    def delta(self) -> float | None:
        if self.previous is None:
            return None
        return round(self.current - self.previous, 2)

    @property
    def arrow(self) -> str:
        d = self.delta
        if d is None:
            return "•"  # first observation
        if d > 0.05:
            return "▲"
        if d < -0.05:
            return "▼"
        return "─"

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "previous": self.previous,
            "current": self.current,
            "delta": self.delta,
            "arrow": self.arrow,
            "history": self.history,
        }


@dataclass
class Scorecard:
    """The full portfolio scorecard."""

    generated_at: str
    portfolio_score: float
    portfolio_grade: str
    datasets: list[DatasetScore] = field(default_factory=list)
    trends: dict[str, Trend] = field(default_factory=dict)  # keyed by source; "__portfolio__" too
    narrative: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "portfolio_score": self.portfolio_score,
            "portfolio_grade": self.portfolio_grade,
            "datasets": [d.to_dict() for d in self.datasets],
            "trends": {k: t.to_dict() for k, t in self.trends.items()},
            "narrative": self.narrative,
        }
