"""Tests for graceful GenAI degradation and the deterministic template."""
from __future__ import annotations

from dq_scorecard.genai import narrate, template_narrative
from dq_scorecard.history import PORTFOLIO_KEY
from dq_scorecard.models import DatasetScore, Trend


def make_ds(source: str, overall: float, grade: str) -> DatasetScore:
    return DatasetScore(source=source, row_count=100, overall=overall, grade=grade)


class TestTemplateNarrative:
    def test_empty_portfolio(self):
        assert template_narrative([], 0.0, "F", {}) == "No datasets were scored."

    def test_names_best_and_worst(self):
        datasets = [make_ds("good.csv", 95.0, "A"), make_ds("bad.csv", 40.0, "F")]
        text = template_narrative(datasets, 67.5, "D", {})
        assert "bad.csv" in text
        assert "good.csv" in text
        assert "67.5" in text

    def test_single_dataset_no_duplicate_mention(self):
        datasets = [make_ds("only.csv", 88.0, "B")]
        text = template_narrative(datasets, 88.0, "B", {})
        assert text.count("only.csv") == 1

    def test_portfolio_trend_direction(self):
        datasets = [make_ds("a.csv", 90.0, "B")]
        trends = {PORTFOLIO_KEY: Trend(PORTFOLIO_KEY, 85.0, 90.0, [85.0, 90.0])}
        assert "improved" in template_narrative(datasets, 90.0, "B", trends)
        trends = {PORTFOLIO_KEY: Trend(PORTFOLIO_KEY, 95.0, 90.0, [95.0, 90.0])}
        assert "declined" in template_narrative(datasets, 90.0, "B", trends)

    def test_biggest_mover_called_out(self):
        datasets = [make_ds("a.csv", 90.0, "B"), make_ds("b.csv", 70.0, "C")]
        trends = {
            "a.csv": Trend("a.csv", 89.5, 90.0, [89.5, 90.0]),
            "b.csv": Trend("b.csv", 80.0, 70.0, [80.0, 70.0]),
        }
        text = template_narrative(datasets, 80.0, "C", trends)
        assert "Biggest mover: b.csv" in text


class TestGracefulDegradation:
    def test_no_ai_flag_uses_template(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-fake")
        datasets = [make_ds("a.csv", 90.0, "B")]
        text = narrate(datasets, 90.0, "B", {}, use_ai=False)
        assert text == template_narrative(datasets, 90.0, "B", {})

    def test_no_api_key_uses_template(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        datasets = [make_ds("a.csv", 90.0, "B")]
        text = narrate(datasets, 90.0, "B", {}, use_ai=True)
        assert text == template_narrative(datasets, 90.0, "B", {})

    def test_api_failure_falls_back(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-fake-key-that-will-fail")
        datasets = [make_ds("a.csv", 90.0, "B")]
        # anthropic not installed in test env, or the call fails -> fallback either way
        text = narrate(datasets, 90.0, "B", {}, use_ai=True)
        assert text == template_narrative(datasets, 90.0, "B", {})
