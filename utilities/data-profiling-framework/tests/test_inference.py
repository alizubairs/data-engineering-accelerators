from data_profiler.inference import DEFAULT_NULL_TOKENS, infer_value_type, is_null, parse_numeric, reconcile


class TestIsNull:
    def test_empty_string(self):
        assert is_null("")

    def test_whitespace(self):
        assert is_null("   ")

    def test_null_tokens(self):
        for token in ("NULL", "null", "N/A", "NA", "None"):
            assert is_null(token), token

    def test_value_not_null(self):
        assert not is_null("0")
        assert not is_null("abc")


class TestInferValueType:
    def test_int(self):
        assert infer_value_type("42") == "int"
        assert infer_value_type("-7") == "int"

    def test_leading_zero_code_is_string(self):
        assert infer_value_type("007") == "string"

    def test_float(self):
        assert infer_value_type("3.14") == "float"
        assert infer_value_type("-0.5") == "float"
        assert infer_value_type("1e5") == "float"

    def test_bool_textual(self):
        for v in ("true", "False", "YES", "n"):
            assert infer_value_type(v) == "bool", v

    def test_zero_one_are_int(self):
        assert infer_value_type("0") == "int"
        assert infer_value_type("1") == "int"

    def test_date_iso(self):
        assert infer_value_type("2026-07-30") == "date"

    def test_date_uk(self):
        assert infer_value_type("30/07/2026") == "date"

    def test_datetime(self):
        assert infer_value_type("2026-07-30 12:00:00") == "datetime"
        assert infer_value_type("2026-07-30T12:00:00") == "datetime"

    def test_string(self):
        assert infer_value_type("hello world") == "string"


class TestReconcile:
    def test_single_type(self):
        assert reconcile({"int"}) == "int"

    def test_int_float_widens_to_float(self):
        assert reconcile({"int", "float"}) == "float"

    def test_date_datetime_widens_to_datetime(self):
        assert reconcile({"date", "datetime"}) == "datetime"

    def test_int_bool_widens_to_int(self):
        assert reconcile({"int", "bool"}) == "int"

    def test_mixed_degrades_to_string(self):
        assert reconcile({"int", "string"}) == "string"
        assert reconcile({"int", "float", "date"}) == "string"

    def test_empty_only(self):
        assert reconcile(set()) == "empty"
        assert reconcile({"empty"}) == "empty"

    def test_empty_ignored_alongside_real_type(self):
        assert reconcile({"empty", "int"}) == "int"


class TestParseNumeric:
    def test_valid(self):
        assert parse_numeric("2.5") == 2.5
        assert parse_numeric(" 10 ") == 10.0

    def test_invalid(self):
        assert parse_numeric("abc") is None


def test_default_null_tokens_frozen():
    assert "" in DEFAULT_NULL_TOKENS
    assert isinstance(DEFAULT_NULL_TOKENS, frozenset)
