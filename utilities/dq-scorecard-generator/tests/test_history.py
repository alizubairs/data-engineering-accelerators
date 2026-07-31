"""Tests for JSONL history, trend computation, and sparklines."""
from __future__ import annotations

import json
from pathlib import Path

from dq_scorecard.history import (
    PORTFOLIO_KEY,
    SPARKLINE_POINTS,
    append_snapshots,
    compute_trends,
    read_history,
    sparkline,
)
from dq_scorecard.models import DatasetScore


def make_ds(source: str = "a.csv", overall: float = 90.0, grade: str = "B") -> DatasetScore:
    return DatasetScore(source=source, row_count=10, overall=overall, grade=grade)


class TestReadHistory:
    def test_missing_file_returns_empty(self, tmp_path: Path):
        assert read_history(tmp_path / "none.jsonl") == {}

    def test_reads_grouped_by_source(self, tmp_path: Path):
        p = tmp_path / "h.jsonl"
        lines = [
            {"ts": "t1", "source": "a.csv", "score": 80.0, "grade": "C"},
            {"ts": "t2", "source": "a.csv", "score": 85.0, "grade": "B"},
            {"ts": "t1", "source": PORTFOLIO_KEY, "score": 80.0, "grade": "C"},
        ]
        p.write_text("\n".join(json.dumps(entry) for entry in lines), encoding="utf-8")
        history = read_history(p)
        assert history["a.csv"] == [("t1", 80.0), ("t2", 85.0)]
        assert history[PORTFOLIO_KEY] == [("t1", 80.0)]

    def test_corrupt_lines_skipped(self, tmp_path: Path):
        p = tmp_path / "h.jsonl"
        p.write_text(
            'not json\n{"ts": "t1", "source": "a.csv", "score": 70.0}\n{"missing": true}\n',
            encoding="utf-8",
        )
        assert read_history(p) == {"a.csv": [("t1", 70.0)]}


class TestAppendSnapshots:
    def test_appends_datasets_and_portfolio(self, tmp_path: Path):
        p = tmp_path / "h.jsonl"
        append_snapshots(p, [make_ds("a.csv", 91.5, "B")], 91.5, "B", timestamp="T0")
        rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines()]
        assert len(rows) == 2
        assert rows[0] == {"ts": "T0", "source": "a.csv", "score": 91.5, "grade": "B"}
        assert rows[1]["source"] == PORTFOLIO_KEY

    def test_append_is_additive(self, tmp_path: Path):
        p = tmp_path / "h.jsonl"
        append_snapshots(p, [make_ds()], 90.0, "B", timestamp="T0")
        append_snapshots(p, [make_ds()], 92.0, "B", timestamp="T1")
        assert len(p.read_text(encoding="utf-8").splitlines()) == 4

    def test_creates_parent_dirs(self, tmp_path: Path):
        p = tmp_path / "deep" / "nested" / "h.jsonl"
        append_snapshots(p, [], 0.0, "F", timestamp="T0")
        assert p.exists()


class TestComputeTrends:
    def test_first_run_has_no_previous(self):
        trends = compute_trends([make_ds("a.csv", 88.0)], 88.0, {})
        assert trends["a.csv"].previous is None
        assert trends["a.csv"].delta is None
        assert trends["a.csv"].arrow == "•"
        assert trends["a.csv"].history == [88.0]

    def test_improvement_arrow(self):
        prior = {"a.csv": [("t1", 80.0)], PORTFOLIO_KEY: [("t1", 80.0)]}
        trends = compute_trends([make_ds("a.csv", 85.0)], 85.0, prior)
        assert trends["a.csv"].delta == 5.0
        assert trends["a.csv"].arrow == "▲"
        assert trends[PORTFOLIO_KEY].arrow == "▲"

    def test_decline_arrow(self):
        prior = {"a.csv": [("t1", 90.0)]}
        trends = compute_trends([make_ds("a.csv", 85.0)], 85.0, prior)
        assert trends["a.csv"].arrow == "▼"

    def test_steady_arrow_within_tolerance(self):
        prior = {"a.csv": [("t1", 85.0)]}
        trends = compute_trends([make_ds("a.csv", 85.01)], 85.01, prior)
        assert trends["a.csv"].arrow == "─"

    def test_history_capped_at_sparkline_points(self):
        prior = {"a.csv": [(f"t{i}", float(i)) for i in range(20)]}
        trends = compute_trends([make_ds("a.csv", 99.0)], 99.0, prior)
        assert len(trends["a.csv"].history) == SPARKLINE_POINTS
        assert trends["a.csv"].history[-1] == 99.0


class TestSparkline:
    def test_empty(self):
        assert sparkline([]) == ""

    def test_monotone_ramp(self):
        line = sparkline([0.0, 50.0, 100.0])
        assert line[0] == "▁"
        assert line[-1] == "█"
        assert len(line) == 3

    def test_bounds_are_safe(self):
        assert sparkline([100.0]) == "█"
        assert sparkline([0.0]) == "▁"
