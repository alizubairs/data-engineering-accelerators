import json

import pytest

from data_profiler.checks import evaluate, load_config
from data_profiler.profiler import profile_rows

HEADER = ["id", "email", "status"]
ROWS = [
    ["1", "a@x.com", "ACTIVE"],
    ["2", "b@x.com", "ACTIVE"],
    ["3", "", "CLOSED"],
    ["3", "c@x.com", "PENDING"],
]


@pytest.fixture()
def profile():
    return profile_rows(HEADER, ROWS)


class TestTableRules:
    def test_min_rows_pass(self, profile):
        assert evaluate(profile, {"table": {"min_rows": 4}}) == []

    def test_min_rows_fail(self, profile):
        v = evaluate(profile, {"table": {"min_rows": 100}})
        assert len(v) == 1 and v[0].rule == "min_rows"

    def test_max_rows_fail(self, profile):
        v = evaluate(profile, {"table": {"max_rows": 2}})
        assert v[0].rule == "max_rows"

    def test_max_malformed_rows(self):
        p = profile_rows(["a", "b"], [["1"]])
        v = evaluate(p, {"table": {"max_malformed_rows": 0}})
        assert v[0].rule == "max_malformed_rows"

    def test_require_columns_missing(self, profile):
        v = evaluate(profile, {"require_columns": ["id", "created_at"]})
        assert len(v) == 1
        assert v[0].rule == "require_columns" and v[0].expected == "created_at"


class TestColumnRules:
    def test_not_null_fail(self, profile):
        v = evaluate(profile, {"columns": {"email": {"not_null": True}}})
        assert v[0].rule == "not_null"

    def test_not_null_pass(self, profile):
        assert evaluate(profile, {"columns": {"id": {"not_null": True}}}) == []

    def test_unique_fail_on_duplicate(self, profile):
        v = evaluate(profile, {"columns": {"id": {"unique": True}}})
        assert v[0].rule == "unique"  # id "3" appears twice

    def test_unique_pass(self):
        p = profile_rows(["k"], [["a"], ["b"], ["c"]])
        assert evaluate(p, {"columns": {"k": {"unique": True}}}) == []

    def test_expected_type_fail(self, profile):
        v = evaluate(profile, {"columns": {"status": {"expected_type": "int"}}})
        assert v[0].rule == "expected_type" and v[0].actual == "string"

    def test_max_null_pct(self, profile):
        v = evaluate(profile, {"columns": {"email": {"max_null_pct": 10.0}}})
        assert v[0].rule == "max_null_pct"

    def test_min_distinct(self, profile):
        v = evaluate(profile, {"columns": {"status": {"min_distinct": 5}}})
        assert v[0].rule == "min_distinct"

    def test_max_distinct(self, profile):
        v = evaluate(profile, {"columns": {"status": {"max_distinct": 2}}})
        assert v[0].rule == "max_distinct"

    def test_allowed_values_fail(self, profile):
        v = evaluate(profile, {"columns": {"status": {"allowed_values": ["ACTIVE", "CLOSED"]}}})
        assert v[0].rule == "allowed_values"
        assert "PENDING" in v[0].actual

    def test_allowed_values_pass(self, profile):
        rules = {"columns": {"status": {"allowed_values": ["ACTIVE", "CLOSED", "PENDING"]}}}
        assert evaluate(profile, rules) == []

    def test_missing_column_reported(self, profile):
        v = evaluate(profile, {"columns": {"ghost": {"not_null": True}}})
        assert v[0].rule == "column_exists"


class TestLoadConfig:
    def test_load_valid(self, tmp_path):
        f = tmp_path / "rules.json"
        f.write_text(json.dumps({"table": {"min_rows": 1}}), encoding="utf-8")
        assert load_config(f)["table"]["min_rows"] == 1

    def test_unknown_table_rule_rejected(self, tmp_path):
        f = tmp_path / "rules.json"
        f.write_text(json.dumps({"table": {"min_rowz": 1}}), encoding="utf-8")
        with pytest.raises(ValueError):
            load_config(f)

    def test_unknown_column_rule_rejected(self, tmp_path):
        f = tmp_path / "rules.json"
        f.write_text(json.dumps({"columns": {"x": {"nott_null": True}}}), encoding="utf-8")
        with pytest.raises(ValueError):
            load_config(f)

    def test_non_object_rejected(self, tmp_path):
        f = tmp_path / "rules.json"
        f.write_text("[1,2]", encoding="utf-8")
        with pytest.raises(ValueError):
            load_config(f)
