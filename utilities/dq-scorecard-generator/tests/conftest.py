"""Shared fixtures: builders for DEA-004-shaped profile JSON and ProfileSummary objects."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from dq_scorecard.models import ColumnSummary, ProfileSummary


def make_column_dict(name: str = "id", **overrides: Any) -> dict[str, Any]:
    col = {
        "name": name,
        "position": 0,
        "inferred_type": "int",
        "total_count": 100,
        "null_count": 0,
        "null_pct": 0.0,
        "distinct_count": 100,
        "distinct_overflow": False,
        "min_value": "1",
        "max_value": "100",
        "mean": 50.5,
        "std_dev": 29.0,
        "min_length": 1,
        "max_length": 3,
        "avg_length": 2.0,
        "top_values": [],
        "is_candidate_key": True,
    }
    col.update(overrides)
    return col


def make_profile_dict(source: str = "customers.csv", **overrides: Any) -> dict[str, Any]:
    profile = {
        "source": source,
        "row_count": 100,
        "column_count": 2,
        "malformed_row_count": 0,
        "columns": [
            make_column_dict("id"),
            make_column_dict(
                "email", position=1, inferred_type="string", null_count=5, null_pct=5.0,
                distinct_count=95, is_candidate_key=False,
            ),
        ],
    }
    profile.update(overrides)
    return profile


def write_profile(directory: Path, filename: str, data: dict[str, Any]) -> Path:
    path = directory / filename
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def make_summary(
    source: str = "customers.csv",
    columns: list[ColumnSummary] | None = None,
    **overrides: Any,
) -> ProfileSummary:
    if columns is None:
        columns = [
            ColumnSummary("id", 0.0, 100, 0, 100, False, True),
            ColumnSummary("email", 5.0, 100, 5, 95, False, False),
        ]
    defaults: dict[str, Any] = {
        "path": f"/tmp/{source}.profile.json",
        "source": source,
        "row_count": 100,
        "malformed_row_count": 0,
        "columns": columns,
        "violation_count": None,
        "profile_age_hours": None,
    }
    defaults.update(overrides)
    return ProfileSummary(**defaults)


@pytest.fixture
def profile_dir(tmp_path: Path) -> Path:
    d = tmp_path / "profiles"
    d.mkdir()
    return d
