"""Tests for Markdown, HTML, and JSON renderers."""
from __future__ import annotations

import json

from dq_scorecard.history import PORTFOLIO_KEY
from dq_scorecard.models import DatasetScore, DimensionScore, Scorecard, Trend
from dq_scorecard.report import to_html, to_json, to_markdown


def make_card(narrative: str | None = "All healthy.") -> Scorecard:
    ds = DatasetScore(
        source="customers.csv",
        row_count=1234,
        overall=91.25,
        grade="B",
        dimensions=[
            DimensionScore("completeness", 97.5, "mean null 2.50%"),
            DimensionScore("uniqueness", 100.0, "candidate key: id"),
            DimensionScore("validity", None, "DQ checks not run"),
            DimensionScore("conformity", 100.0, "0 malformed"),
            DimensionScore("freshness", None, "not configured"),
        ],
    )
    trends = {
        "customers.csv": Trend("customers.csv", 89.0, 91.25, [89.0, 91.25]),
        PORTFOLIO_KEY: Trend(PORTFOLIO_KEY, 89.0, 91.25, [89.0, 91.25]),
    }
    return Scorecard(
        generated_at="2026-07-31T10:00:00+00:00",
        portfolio_score=91.25,
        portfolio_grade="B",
        datasets=[ds],
        trends=trends,
        narrative=narrative,
    )


class TestMarkdown:
    def test_contains_portfolio_and_dataset(self):
        md = to_markdown(make_card())
        assert "91.25 / 100 (Grade B)" in md
        assert "customers.csv" in md
        assert "1,234" in md

    def test_shows_trend_arrow_and_delta(self):
        md = to_markdown(make_card())
        assert "▲" in md
        assert "+2.25" in md

    def test_na_dimensions_rendered(self):
        md = to_markdown(make_card())
        assert "| validity | N/A |" in md

    def test_narrative_section(self):
        assert "All healthy." in to_markdown(make_card())
        assert "Executive Summary" not in to_markdown(make_card(narrative=None))

    def test_pipes_in_source_escaped(self):
        card = make_card()
        card.datasets[0].source = "weird|name.csv"
        assert "weird\\|name.csv" in to_markdown(card)


class TestHtml:
    def test_self_contained_document(self):
        html_out = to_html(make_card())
        assert html_out.startswith("<!DOCTYPE html>")
        assert "<script" not in html_out  # email-safe: no JS
        assert "http://" not in html_out and "https://" not in html_out  # no CDN

    def test_escapes_dataset_names(self):
        card = make_card()
        card.datasets[0].source = "<script>alert(1)</script>.csv"
        html_out = to_html(card)
        assert "<script>alert(1)</script>" not in html_out
        assert "&lt;script&gt;" in html_out

    def test_grade_and_score_present(self):
        html_out = to_html(make_card())
        assert "91.25" in html_out
        assert ">B</b>" in html_out


class TestJson:
    def test_round_trips(self):
        data = json.loads(to_json(make_card()))
        assert data["portfolio_score"] == 91.25
        assert data["datasets"][0]["source"] == "customers.csv"
        assert data["trends"][PORTFOLIO_KEY]["delta"] == 2.25
        assert data["datasets"][0]["dimensions"][2]["score"] is None

    def test_narrative_included(self):
        assert json.loads(to_json(make_card()))["narrative"] == "All healthy."
