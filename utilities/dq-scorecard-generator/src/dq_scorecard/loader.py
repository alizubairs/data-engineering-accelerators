"""Load and validate DEA-004 profile JSON files into ProfileSummary objects."""
from __future__ import annotations

import json
import time
from pathlib import Path

from .models import ColumnSummary, ProfileSummary


class ProfileLoadError(ValueError):
    """Raised when a file is not a valid DEA-004 profile JSON."""


_REQUIRED_TABLE_KEYS = {"source", "row_count", "column_count", "malformed_row_count", "columns"}
_REQUIRED_COLUMN_KEYS = {"name", "null_pct", "total_count", "null_count", "distinct_count"}


def discover(paths: list[Path]) -> list[Path]:
    """Expand files and directories into a sorted list of *.json profile paths."""
    found: list[Path] = []
    for p in paths:
        if p.is_dir():
            found.extend(sorted(p.glob("*.json")))
        elif p.is_file():
            found.append(p)
        else:
            raise ProfileLoadError(f"path not found: {p}")
    if not found:
        raise ProfileLoadError("no profile JSON files found in the given paths")
    return found


def load_profile(path: Path, *, now: float | None = None) -> ProfileSummary:
    """Parse one profile JSON, raising ProfileLoadError with a precise message on bad shape."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProfileLoadError(f"{path}: cannot read/parse JSON ({exc})") from exc

    if not isinstance(raw, dict):
        raise ProfileLoadError(f"{path}: expected a JSON object at top level")
    missing = _REQUIRED_TABLE_KEYS - raw.keys()
    if missing:
        raise ProfileLoadError(
            f"{path}: not a DEA-004 profile (missing keys: {', '.join(sorted(missing))})"
        )

    columns: list[ColumnSummary] = []
    for i, col in enumerate(raw["columns"]):
        col_missing = _REQUIRED_COLUMN_KEYS - col.keys()
        if col_missing:
            raise ProfileLoadError(
                f"{path}: column #{i} missing keys: {', '.join(sorted(col_missing))}"
            )
        columns.append(
            ColumnSummary(
                name=str(col["name"]),
                null_pct=float(col["null_pct"]),
                total_count=int(col["total_count"]),
                null_count=int(col["null_count"]),
                distinct_count=int(col["distinct_count"]),
                distinct_overflow=bool(col.get("distinct_overflow", False)),
                is_candidate_key=bool(col.get("is_candidate_key", False)),
            )
        )

    violation_count: int | None = None
    if "violations" in raw:
        violation_count = len(raw["violations"])

    age_hours: float | None = None
    try:
        mtime = path.stat().st_mtime
        age_hours = max(0.0, ((now if now is not None else time.time()) - mtime) / 3600.0)
    except OSError:
        age_hours = None

    return ProfileSummary(
        path=str(path),
        source=str(raw["source"]),
        row_count=int(raw["row_count"]),
        malformed_row_count=int(raw["malformed_row_count"]),
        columns=columns,
        violation_count=violation_count,
        profile_age_hours=age_hours,
    )


def load_profiles(paths: list[Path], *, now: float | None = None) -> list[ProfileSummary]:
    return [load_profile(p, now=now) for p in discover(paths)]
