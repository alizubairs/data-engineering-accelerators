"""Tests for the pure scoring functions."""
from __future__ import annotations

import pytest
from conftest import make_summary

from dq_scorecard.config import ScorecardConfig
from dq_scorecard.models import ColumnSummary, DimensionScore
from dq_scorecard.scoring import (
    grade_for,
    score_completeness,
    score_conformity,
    score_dataset,
    score_freshness,
    score_portfolio,
    score_uniqueness,
    score_validity,
    weighted_overall,
)

CFG = ScorecardConfig()


class TestCompleteness:
    def test_mean_null_pct(self):
        profile = make_summary()  # nulls: 0% and 5% -> mean 2.5
        result = score_completeness(profile, CFG)
        assert result.score == 97.5
        assert "email" in result.detail  # worst column named

    def test_excluded_columns_ignored(self):
        cfg = ScorecardConfig(exclude_columns=["email"])
        assert score_completeness(make_summary(), cfg).score == 100.0

    def test_all_columns_excluded_scores_100(self):
        cfg = ScorecardConfig(exclude_columns=["id", "email"])
        result = score_completeness(make_summary(), cfg)
        assert result.score == 100.0
        assert "no scored columns" in result.detail


class TestUniqueness:
    def test_configured_key_fully_unique(self):
        cfg = ScorecardConfig(datasets={"customers.csv": {"key_columns": ["id"]}})
        assert score_uniqueness(make_summary(), cfg).score == 100.0

    def test_configured_key_with_duplicates(self):
        cols = [ColumnSummary("id", 0.0, 100, 0, 80, False, False)]
        cfg = ScorecardConfig(datasets={"t.csv": {"key_columns": ["id"]}})
        result = score_uniqueness(make_summary(source="t.csv", columns=cols), cfg)
        assert result.score == 80.0

    def test_missing_configured_key_scores_zero(self):
        cfg = ScorecardConfig(datasets={"customers.csv": {"key_columns": ["ghost"]}})
        result = score_uniqueness(make_summary(), cfg)
        assert result.score == 0.0
        assert "missing" in result.detail

    def test_overflowed_key_is_na(self):
        cols = [ColumnSummary("id", 0.0, 100, 0, 50, True, False)]
        cfg = ScorecardConfig(datasets={"t.csv": {"key_columns": ["id"]}})
        result = score_uniqueness(make_summary(source="t.csv", columns=cols), cfg)
        assert result.score is None

    def test_candidate_key_fallback(self):
        assert score_uniqueness(make_summary(), CFG).score == 100.0  # id is candidate key

    def test_no_keys_at_all_is_na(self):
        cols = [ColumnSummary("email", 5.0, 100, 5, 95, False, False)]
        result = score_uniqueness(make_summary(columns=cols), CFG)
        assert result.score is None

    def test_null_only_key_column_counts_as_unique(self):
        cols = [ColumnSummary("id", 100.0, 100, 100, 0, False, False)]
        cfg = ScorecardConfig(datasets={"t.csv": {"key_columns": ["id"]}})
        assert score_uniqueness(make_summary(source="t.csv", columns=cols), cfg).score == 100.0


class TestValidity:
    def test_checks_not_run_is_na(self):
        assert score_validity(make_summary(violation_count=None), CFG).score is None

    def test_zero_violations_scores_100(self):
        assert score_validity(make_summary(violation_count=0), CFG).score == 100.0

    def test_penalty_deduction(self):
        assert score_validity(make_summary(violation_count=3), CFG).score == 85.0

    def test_floor_at_zero(self):
        assert score_validity(make_summary(violation_count=50), CFG).score == 0.0

    def test_custom_penalty(self):
        cfg = ScorecardConfig(penalty_per_violation=10.0)
        assert score_validity(make_summary(violation_count=2), cfg).score == 80.0


class TestConformity:
    def test_no_malformed_scores_100(self):
        assert score_conformity(make_summary(), CFG).score == 100.0

    def test_malformed_ratio(self):
        result = score_conformity(make_summary(row_count=90, malformed_row_count=10), CFG)
        assert result.score == 90.0

    def test_empty_file_scores_100(self):
        assert score_conformity(make_summary(row_count=0, malformed_row_count=0), CFG).score == 100.0


class TestFreshness:
    def test_unconfigured_is_na(self):
        assert score_freshness(make_summary(profile_age_hours=1.0), CFG).score is None

    def test_fresh_profile_scores_high(self):
        cfg = ScorecardConfig(max_age_hours=24.0)
        result = score_freshness(make_summary(profile_age_hours=0.0), cfg)
        assert result.score == 100.0

    def test_linear_decay(self):
        cfg = ScorecardConfig(max_age_hours=24.0)
        assert score_freshness(make_summary(profile_age_hours=12.0), cfg).score == 50.0

    def test_stale_beyond_budget_floors_at_zero(self):
        cfg = ScorecardConfig(max_age_hours=24.0)
        assert score_freshness(make_summary(profile_age_hours=48.0), cfg).score == 0.0

    def test_unknown_age_is_na(self):
        cfg = ScorecardConfig(max_age_hours=24.0)
        assert score_freshness(make_summary(profile_age_hours=None), cfg).score is None


class TestGradesAndWeighting:
    @pytest.mark.parametrize(
        "score,grade",
        [(100, "A"), (95, "A"), (94.99, "B"), (85, "B"), (70, "C"), (50, "D"), (0, "F")],
    )
    def test_default_grade_bands(self, score, grade):
        assert grade_for(score, CFG) == grade

    def test_na_dimensions_renormalise_weights(self):
        dims = [
            DimensionScore("completeness", 90.0),
            DimensionScore("uniqueness", None),
            DimensionScore("validity", None),
            DimensionScore("conformity", 100.0),
            DimensionScore("freshness", None),
        ]
        # weights 0.30 and 0.15 renormalised: (0.3*90 + 0.15*100) / 0.45
        assert weighted_overall(dims, CFG) == pytest.approx(93.33, abs=0.01)

    def test_all_na_scores_zero(self):
        dims = [DimensionScore(d, None) for d in ("completeness", "validity")]
        assert weighted_overall(dims, CFG) == 0.0

    def test_zero_weight_dimension_ignored(self):
        cfg = ScorecardConfig()
        cfg.weights = {**cfg.weights, "conformity": 0.0}
        dims = [DimensionScore("completeness", 80.0), DimensionScore("conformity", 0.0)]
        assert weighted_overall(dims, cfg) == 80.0


class TestScoreDataset:
    def test_produces_all_five_dimensions(self):
        ds = score_dataset(make_summary(), CFG)
        assert [d.dimension for d in ds.dimensions] == [
            "completeness", "uniqueness", "validity", "conformity", "freshness",
        ]
        assert ds.source == "customers.csv"
        assert 0 <= ds.overall <= 100
        assert ds.grade in "ABCDF"

    def test_clean_profile_grades_a(self):
        cols = [ColumnSummary("id", 0.0, 100, 0, 100, False, True)]
        ds = score_dataset(make_summary(columns=cols, violation_count=0), CFG)
        assert ds.overall == 100.0
        assert ds.grade == "A"


class TestScorePortfolio:
    def test_row_weighted(self):
        big = score_dataset(make_summary(source="big.csv", row_count=900), CFG)
        small = score_dataset(make_summary(source="small.csv", row_count=100), CFG)
        big.overall, small.overall = 100.0, 0.0
        score, _ = score_portfolio([big, small], CFG)
        assert score == 90.0

    def test_empty_portfolio(self):
        score, grade = score_portfolio([], CFG)
        assert score == 0.0
        assert grade == "F"

    def test_zero_row_dataset_still_counts(self):
        empty = score_dataset(make_summary(source="empty.csv", row_count=0), CFG)
        empty.overall = 0.0
        full = score_dataset(make_summary(source="full.csv", row_count=1), CFG)
        full.overall = 100.0
        score, _ = score_portfolio([empty, full], CFG)
        assert score == 50.0
