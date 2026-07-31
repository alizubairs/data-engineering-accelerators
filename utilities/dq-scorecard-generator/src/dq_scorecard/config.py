"""Scorecard configuration: weights, grade bands, key columns, freshness, validity penalty.

Config file is optional JSON:

{
  "weights": {"completeness": 0.3, "uniqueness": 0.2, "validity": 0.25,
              "conformity": 0.15, "freshness": 0.1},
  "grade_bands": [[95, "A"], [85, "B"], [70, "C"], [50, "D"], [0, "F"]],
  "penalty_per_violation": 5.0,
  "max_age_hours": 26,
  "exclude_columns": ["_etl_loaded_at"],
  "datasets": {
    "customers.csv": {"key_columns": ["customer_id"]}
  }
}
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .models import DEFAULT_GRADE_BANDS, DEFAULT_WEIGHTS, DIMENSIONS


class ConfigError(ValueError):
    """Raised for an invalid scorecard config file."""


@dataclass
class ScorecardConfig:
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    grade_bands: list[tuple[float, str]] = field(default_factory=lambda: list(DEFAULT_GRADE_BANDS))
    penalty_per_violation: float = 5.0
    max_age_hours: float | None = None
    exclude_columns: list[str] = field(default_factory=list)
    datasets: dict[str, dict[str, Any]] = field(default_factory=dict)

    def key_columns_for(self, source: str) -> list[str]:
        entry = self.datasets.get(source, {})
        keys = entry.get("key_columns", [])
        return [str(k) for k in keys]


def load_config(path: Path | None) -> ScorecardConfig:
    if path is None:
        return ScorecardConfig()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"{path}: cannot read/parse config ({exc})") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: config must be a JSON object")

    cfg = ScorecardConfig()

    if "weights" in raw:
        weights = raw["weights"]
        if not isinstance(weights, dict):
            raise ConfigError(f"{path}: 'weights' must be an object")
        unknown = set(weights) - set(DIMENSIONS)
        if unknown:
            raise ConfigError(f"{path}: unknown weight dimensions: {', '.join(sorted(unknown))}")
        merged = dict(DEFAULT_WEIGHTS)
        for k, v in weights.items():
            value = float(v)
            if value < 0:
                raise ConfigError(f"{path}: weight for '{k}' must be >= 0")
            merged[k] = value
        if sum(merged.values()) <= 0:
            raise ConfigError(f"{path}: at least one weight must be positive")
        cfg.weights = merged

    if "grade_bands" in raw:
        bands = raw["grade_bands"]
        if not isinstance(bands, list) or not bands:
            raise ConfigError(f"{path}: 'grade_bands' must be a non-empty list")
        parsed: list[tuple[float, str]] = []
        for band in bands:
            if not (isinstance(band, list) and len(band) == 2):
                raise ConfigError(f"{path}: each grade band must be [threshold, grade]")
            parsed.append((float(band[0]), str(band[1])))
        cfg.grade_bands = sorted(parsed, key=lambda b: -b[0])

    if "penalty_per_violation" in raw:
        cfg.penalty_per_violation = float(raw["penalty_per_violation"])
        if cfg.penalty_per_violation < 0:
            raise ConfigError(f"{path}: 'penalty_per_violation' must be >= 0")

    if "max_age_hours" in raw and raw["max_age_hours"] is not None:
        cfg.max_age_hours = float(raw["max_age_hours"])
        if cfg.max_age_hours <= 0:
            raise ConfigError(f"{path}: 'max_age_hours' must be > 0")

    if "exclude_columns" in raw:
        if not isinstance(raw["exclude_columns"], list):
            raise ConfigError(f"{path}: 'exclude_columns' must be a list")
        cfg.exclude_columns = [str(c) for c in raw["exclude_columns"]]

    if "datasets" in raw:
        if not isinstance(raw["datasets"], dict):
            raise ConfigError(f"{path}: 'datasets' must be an object")
        cfg.datasets = raw["datasets"]

    return cfg
