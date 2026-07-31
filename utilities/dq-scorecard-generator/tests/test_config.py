"""Tests for scorecard config loading and validation."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from dq_scorecard.config import ConfigError, ScorecardConfig, load_config
from dq_scorecard.models import DEFAULT_WEIGHTS


def write_config(tmp_path: Path, data: dict) -> Path:
    p = tmp_path / "config.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


class TestDefaults:
    def test_none_path_gives_defaults(self):
        cfg = load_config(None)
        assert cfg.weights == DEFAULT_WEIGHTS
        assert cfg.penalty_per_violation == 5.0
        assert cfg.max_age_hours is None
        assert cfg.exclude_columns == []

    def test_key_columns_for_unknown_source_empty(self):
        assert ScorecardConfig().key_columns_for("anything.csv") == []


class TestLoadConfig:
    def test_partial_weights_merge_with_defaults(self, tmp_path: Path):
        cfg = load_config(write_config(tmp_path, {"weights": {"completeness": 0.5}}))
        assert cfg.weights["completeness"] == 0.5
        assert cfg.weights["validity"] == DEFAULT_WEIGHTS["validity"]

    def test_unknown_weight_dimension_raises(self, tmp_path: Path):
        with pytest.raises(ConfigError, match="unknown weight"):
            load_config(write_config(tmp_path, {"weights": {"sparkle": 1.0}}))

    def test_negative_weight_raises(self, tmp_path: Path):
        with pytest.raises(ConfigError, match=">= 0"):
            load_config(write_config(tmp_path, {"weights": {"validity": -1}}))

    def test_all_zero_weights_raises(self, tmp_path: Path):
        zeros = {k: 0 for k in DEFAULT_WEIGHTS}
        with pytest.raises(ConfigError, match="positive"):
            load_config(write_config(tmp_path, {"weights": zeros}))

    def test_grade_bands_sorted_descending(self, tmp_path: Path):
        cfg = load_config(
            write_config(tmp_path, {"grade_bands": [[0, "Red"], [90, "Green"], [60, "Amber"]]})
        )
        assert cfg.grade_bands == [(90.0, "Green"), (60.0, "Amber"), (0.0, "Red")]

    def test_bad_grade_band_shape_raises(self, tmp_path: Path):
        with pytest.raises(ConfigError, match="threshold, grade"):
            load_config(write_config(tmp_path, {"grade_bands": [[90]]}))

    def test_dataset_key_columns(self, tmp_path: Path):
        cfg = load_config(
            write_config(tmp_path, {"datasets": {"orders.csv": {"key_columns": ["order_id"]}}})
        )
        assert cfg.key_columns_for("orders.csv") == ["order_id"]
        assert cfg.key_columns_for("other.csv") == []

    def test_invalid_max_age_raises(self, tmp_path: Path):
        with pytest.raises(ConfigError, match="max_age_hours"):
            load_config(write_config(tmp_path, {"max_age_hours": 0}))

    def test_unreadable_file_raises(self, tmp_path: Path):
        with pytest.raises(ConfigError, match="cannot read/parse"):
            load_config(tmp_path / "missing.json")

    def test_non_object_config_raises(self, tmp_path: Path):
        p = tmp_path / "config.json"
        p.write_text("[]", encoding="utf-8")
        with pytest.raises(ConfigError, match="JSON object"):
            load_config(p)
