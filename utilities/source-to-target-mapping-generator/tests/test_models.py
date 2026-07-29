"""Tests for models: type-family classification and name normalisation."""
from stm_generator.models import ColumnDef, type_family


def test_type_family_numeric_variants():
    for t in ["NUMBER(10,2)", "INT", "BIGINT", "FLOAT8", "DECIMAL(5,0)"]:
        assert type_family(t) == "numeric"


def test_type_family_string_variants():
    for t in ["VARCHAR(50)", "VARCHAR2(100)", "CHAR(1)", "TEXT", "CLOB"]:
        assert type_family(t) == "string"


def test_type_family_datetime_and_boolean():
    assert type_family("TIMESTAMP_NTZ(9)") == "datetime"
    assert type_family("DATE") == "datetime"
    assert type_family("BOOLEAN") == "boolean"


def test_type_family_unknown_and_empty():
    assert type_family("GEOGRAPHY") == "other"
    assert type_family("") == "other"


def test_normalized_name_strips_case_and_punctuation():
    col = ColumnDef(name="Customer_ID", raw_type="NUMBER(10,0)")
    assert col.normalized_name == "customerid"


def test_column_family_property():
    col = ColumnDef(name="amount", raw_type="NUMBER(10,2)")
    assert col.family == "numeric"
