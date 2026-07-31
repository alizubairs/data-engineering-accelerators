"""Pure scoring functions: profile summary + config -> dimension scores, dataset score, portfolio."""
from __future__ import annotations

from .config import ScorecardConfig
from .models import DatasetScore, DimensionScore, ProfileSummary


def _clamp(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 2)


def score_completeness(profile: ProfileSummary, config: ScorecardConfig) -> DimensionScore:
    cols = [c for c in profile.columns if c.name not in config.exclude_columns]
    if not cols:
        return DimensionScore("completeness", 100.0, "no scored columns")
    mean_null = sum(c.null_pct for c in cols) / len(cols)
    worst = max(cols, key=lambda c: c.null_pct)
    detail = f"mean null {mean_null:.2f}% across {len(cols)} columns; worst: {worst.name} ({worst.null_pct:.2f}%)"
    return DimensionScore("completeness", _clamp(100.0 - mean_null), detail)


def score_uniqueness(profile: ProfileSummary, config: ScorecardConfig) -> DimensionScore:
    key_names = config.key_columns_for(profile.source)
    if key_names:
        ratios: list[float] = []
        missing: list[str] = []
        overflowed: list[str] = []
        for name in key_names:
            col = profile.column(name)
            if col is None:
                missing.append(name)
                continue
            if col.distinct_overflow:
                overflowed.append(name)
                continue
            non_null = col.total_count - col.null_count
            ratios.append(100.0 if non_null == 0 else 100.0 * col.distinct_count / non_null)
        if missing:
            return DimensionScore("uniqueness", 0.0, f"configured key column(s) missing: {', '.join(missing)}")
        if not ratios:
            return DimensionScore(
                "uniqueness", None, f"distinct overflow on: {', '.join(overflowed)} — uniqueness unknown"
            )
        detail = f"key columns: {', '.join(key_names)}"
        if overflowed:
            detail += f" (overflowed, skipped: {', '.join(overflowed)})"
        return DimensionScore("uniqueness", _clamp(sum(ratios) / len(ratios)), detail)

    candidates = [c.name for c in profile.columns if c.is_candidate_key]
    if candidates:
        return DimensionScore(
            "uniqueness", 100.0, f"candidate key(s) detected: {', '.join(candidates)}"
        )
    return DimensionScore("uniqueness", None, "no key columns configured and none detected")


def score_validity(profile: ProfileSummary, config: ScorecardConfig) -> DimensionScore:
    if profile.violation_count is None:
        return DimensionScore("validity", None, "DQ checks not run for this profile")
    if profile.violation_count == 0:
        return DimensionScore("validity", 100.0, "all DQ checks passed")
    score = _clamp(100.0 - config.penalty_per_violation * profile.violation_count)
    return DimensionScore(
        "validity",
        score,
        f"{profile.violation_count} violation(s) × {config.penalty_per_violation:g} penalty",
    )


def score_conformity(profile: ProfileSummary, config: ScorecardConfig) -> DimensionScore:  # noqa: ARG001
    total = profile.row_count + profile.malformed_row_count
    if total == 0:
        return DimensionScore("conformity", 100.0, "empty file (no rows to malform)")
    score = _clamp(100.0 * profile.row_count / total)
    return DimensionScore(
        "conformity", score, f"{profile.malformed_row_count} malformed of {total} physical rows"
    )


def score_freshness(profile: ProfileSummary, config: ScorecardConfig) -> DimensionScore:
    if config.max_age_hours is None:
        return DimensionScore("freshness", None, "max_age_hours not configured")
    if profile.profile_age_hours is None:
        return DimensionScore("freshness", None, "profile file age unavailable")
    ratio = profile.profile_age_hours / config.max_age_hours
    score = _clamp(100.0 * (1.0 - ratio))
    return DimensionScore(
        "freshness",
        score,
        f"profile age {profile.profile_age_hours:.1f}h of {config.max_age_hours:g}h budget",
    )


_SCORERS = (
    score_completeness,
    score_uniqueness,
    score_validity,
    score_conformity,
    score_freshness,
)


def grade_for(score: float, config: ScorecardConfig) -> str:
    for threshold, grade in config.grade_bands:
        if score >= threshold:
            return grade
    return config.grade_bands[-1][1]


def weighted_overall(dimensions: list[DimensionScore], config: ScorecardConfig) -> float:
    available = [d for d in dimensions if d.available and config.weights.get(d.dimension, 0) > 0]
    if not available:
        return 0.0
    total_weight = sum(config.weights[d.dimension] for d in available)
    value = sum(config.weights[d.dimension] * d.score for d in available) / total_weight
    return round(value, 2)


def score_dataset(profile: ProfileSummary, config: ScorecardConfig) -> DatasetScore:
    dimensions = [scorer(profile, config) for scorer in _SCORERS]
    overall = weighted_overall(dimensions, config)
    return DatasetScore(
        source=profile.source,
        row_count=profile.row_count,
        overall=overall,
        grade=grade_for(overall, config),
        dimensions=dimensions,
    )


def score_portfolio(datasets: list[DatasetScore], config: ScorecardConfig) -> tuple[float, str]:
    """Row-weighted portfolio score (empty datasets count with weight 1 so they are not invisible)."""
    if not datasets:
        return 0.0, grade_for(0.0, config)
    total_rows = sum(max(d.row_count, 1) for d in datasets)
    value = sum(d.overall * max(d.row_count, 1) for d in datasets) / total_rows
    score = round(value, 2)
    return score, grade_for(score, config)
