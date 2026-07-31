import csv
import io
import json

import pytest

from data_profiler.checks import Violation
from data_profiler.profiler import profile_rows
from data_profiler.report import to_csv, to_json, to_markdown

HEADER = ["id", "name"]
ROWS = [["1", "Alice"], ["2", "Bob"]]


@pytest.fixture()
def profile():
    return profile_rows(HEADER, ROWS, source="test.csv")


class TestMarkdown:
    def test_contains_header_and_stats(self, profile):
        md = to_markdown(profile)
        assert "# Data Profile: `test.csv`" in md
        assert "Rows: **2**" in md
        assert "`id`" in md and "`name`" in md

    def test_candidate_key_shown(self, profile):
        assert "Candidate key column(s): **id, name**" in to_markdown(profile)

    def test_no_samples_hides_top_values(self, profile):
        md = to_markdown(profile, include_samples=False)
        assert "## Top Values" not in md

    def test_violations_section(self, profile):
        v = [Violation("id", "not_null", "0 nulls", "2 nulls")]
        md = to_markdown(profile, violations=v)
        assert "1 violation(s)" in md
        assert "not_null" in md

    def test_all_checks_passed(self, profile):
        assert "All checks passed" in to_markdown(profile, violations=[])

    def test_narrative_included(self, profile):
        assert "hello summary" in to_markdown(profile, narrative="hello summary")


class TestJson:
    def test_round_trip(self, profile):
        data = json.loads(to_json(profile))
        assert data["row_count"] == 2
        assert len(data["columns"]) == 2

    def test_violations_and_flag(self, profile):
        v = [Violation("id", "not_null", "0", "2")]
        data = json.loads(to_json(profile, violations=v))
        assert data["checks_passed"] is False
        assert data["violations"][0]["rule"] == "not_null"

    def test_checks_passed_true_when_clean(self, profile):
        data = json.loads(to_json(profile, violations=[]))
        assert data["checks_passed"] is True

    def test_no_samples_strips_top_values(self, profile):
        data = json.loads(to_json(profile, include_samples=False))
        assert all(col["top_values"] == [] for col in data["columns"])

    def test_narrative_field(self, profile):
        data = json.loads(to_json(profile, narrative="note"))
        assert data["narrative"] == "note"


class TestCsv:
    def test_header_and_rows(self, profile):
        rows = list(csv.reader(io.StringIO(to_csv(profile))))
        assert rows[0][0] == "name"
        assert len(rows) == 3  # header + 2 columns
        assert rows[1][0] == "id"
