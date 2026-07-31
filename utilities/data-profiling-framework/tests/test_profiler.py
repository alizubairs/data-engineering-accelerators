import pytest

from data_profiler.profiler import profile_file, profile_rows

HEADER = ["id", "name", "amount", "signup_date", "status"]
ROWS = [
    ["1", "Alice", "10.5", "2026-01-01", "ACTIVE"],
    ["2", "Bob", "20", "2026-01-02", "ACTIVE"],
    ["3", "Cara", "", "2026-01-03", "CLOSED"],
    ["4", "Dan", "40.25", "NULL", "ACTIVE"],
]


@pytest.fixture()
def profile():
    return profile_rows(HEADER, ROWS)


class TestBasicProfile:
    def test_row_and_column_counts(self, profile):
        assert profile.row_count == 4
        assert profile.column_count == 5
        assert profile.malformed_row_count == 0

    def test_candidate_key_detected(self, profile):
        assert profile.column("id").is_candidate_key
        assert not profile.column("status").is_candidate_key

    def test_null_counting(self, profile):
        assert profile.column("amount").null_count == 1
        assert profile.column("amount").null_pct == 25.0
        assert profile.column("signup_date").null_count == 1

    def test_type_inference_int(self, profile):
        assert profile.column("id").inferred_type == "int"

    def test_type_inference_widened_float(self, profile):
        # 10.5, 20, 40.25 → int+float widens to float
        assert profile.column("amount").inferred_type == "float"

    def test_type_inference_date(self, profile):
        assert profile.column("signup_date").inferred_type == "date"

    def test_numeric_stats(self, profile):
        col = profile.column("amount")
        assert col.min_value == "10.5"
        assert col.max_value == "40.25"
        assert col.mean == pytest.approx(23.5833, abs=1e-3)
        assert col.std_dev is not None and col.std_dev > 0

    def test_int_min_max_formatted_without_decimal(self, profile):
        col = profile.column("id")
        assert col.min_value == "1"
        assert col.max_value == "4"

    def test_string_lengths(self, profile):
        col = profile.column("name")
        assert col.min_length == 3
        assert col.max_length == 5

    def test_top_values(self, profile):
        col = profile.column("status")
        assert col.top_values[0] == ("ACTIVE", 3)

    def test_distinct_count(self, profile):
        assert profile.column("status").distinct_count == 2


class TestEdgeCases:
    def test_malformed_rows_counted_and_padded(self):
        p = profile_rows(["a", "b"], [["1", "2"], ["only-one"], ["1", "2", "extra"]])
        assert p.row_count == 3
        assert p.malformed_row_count == 2

    def test_all_null_column_is_empty_type(self):
        p = profile_rows(["x"], [[""], ["NULL"], ["N/A"]])
        col = p.column("x")
        assert col.inferred_type == "empty"
        assert col.null_count == 3
        assert col.null_pct == 100.0

    def test_zero_rows(self):
        p = profile_rows(["a"], [])
        assert p.row_count == 0
        assert p.column("a").null_pct == 0.0
        assert not p.column("a").is_candidate_key

    def test_distinct_cap_sets_overflow_flag(self):
        rows = [[str(i)] for i in range(50)]
        p = profile_rows(["v"], rows, max_distinct_tracked=10)
        col = p.column("v")
        assert col.distinct_overflow
        assert col.distinct_count == 10
        assert not col.is_candidate_key  # overflow disqualifies key claim

    def test_mixed_types_degrade_to_string(self):
        p = profile_rows(["v"], [["1"], ["abc"], ["2026-01-01"]])
        assert p.column("v").inferred_type == "string"


class TestProfileFile:
    def test_csv_file(self, tmp_path):
        f = tmp_path / "data.csv"
        f.write_text("id,name\n1,Alice\n2,Bob\n", encoding="utf-8")
        p = profile_file(f)
        assert p.row_count == 2
        assert [c.name for c in p.columns] == ["id", "name"]

    def test_tsv_delimiter_from_extension(self, tmp_path):
        f = tmp_path / "data.tsv"
        f.write_text("id\tname\n1\tAlice\n", encoding="utf-8")
        p = profile_file(f)
        assert p.column_count == 2
        assert p.row_count == 1

    def test_explicit_delimiter(self, tmp_path):
        f = tmp_path / "data.txt"
        f.write_text("id|name\n1|Alice\n", encoding="utf-8")
        p = profile_file(f, delimiter="|")
        assert p.column_count == 2

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            profile_file(tmp_path / "nope.csv")

    def test_empty_file_raises(self, tmp_path):
        f = tmp_path / "empty.csv"
        f.write_text("", encoding="utf-8")
        with pytest.raises(ValueError):
            profile_file(f)

    def test_blank_header_names_are_filled(self, tmp_path):
        f = tmp_path / "data.csv"
        f.write_text("id,,name\n1,x,Alice\n", encoding="utf-8")
        p = profile_file(f)
        assert p.columns[1].name == "column_1"
