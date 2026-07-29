"""Tests for the matching engine."""
from stm_generator.matcher import match_schemas
from stm_generator.models import ColumnDef, TableSchema


def schema(name, cols):
    return TableSchema(table_name=name, columns=[ColumnDef(n, t) for n, t in cols])


def test_exact_match():
    source = schema("src", [("customer_id", "NUMBER(10,0)")])
    target = schema("tgt", [("customer_id", "NUMBER(10,0)")])
    rows = match_schemas(source, target)
    assert len(rows) == 1
    row = rows[0]
    assert row.match_method == "exact"
    assert row.confidence == 1.0
    assert row.status == "matched"


def test_fuzzy_match_for_renamed_column():
    source = schema("src", [("cust_nm", "VARCHAR(100)")])
    target = schema("tgt", [("customer_name", "VARCHAR(100)")])
    rows = match_schemas(source, target, fuzzy_cutoff=0.5)
    row = rows[0]
    assert row.match_method == "fuzzy"
    assert row.target_column == "customer_name"
    assert row.status == "matched"


def test_type_mismatch_flagged():
    source = schema("src", [("amount", "VARCHAR(20)")])
    target = schema("tgt", [("amount", "NUMBER(10,2)")])
    rows = match_schemas(source, target)
    assert rows[0].status == "type_mismatch"
    assert "CAST" in rows[0].note


def test_unmapped_source_column():
    source = schema("src", [("legacy_flag", "VARCHAR(1)")])
    target = schema("tgt", [])
    rows = match_schemas(source, target)
    assert len(rows) == 1
    assert rows[0].status == "unmapped_source"
    assert rows[0].target_column is None


def test_unmapped_target_column():
    source = schema("src", [])
    target = schema("tgt", [("new_col", "NUMBER(10,0)")])
    rows = match_schemas(source, target)
    assert len(rows) == 1
    assert rows[0].status == "unmapped_target"
    assert rows[0].source_column is None


def test_no_target_column_claimed_twice():
    # Two source columns that could both fuzzy-match the same target;
    # only the higher-scoring one should win, the other must be unmapped.
    source = schema("src", [("customer_name", "VARCHAR(100)"), ("cust_name", "VARCHAR(100)")])
    target = schema("tgt", [("customer_name", "VARCHAR(100)")])
    rows = match_schemas(source, target, fuzzy_cutoff=0.5)
    matched = [r for r in rows if r.target_column == "customer_name"]
    assert len(matched) == 1
    unmapped = [r for r in rows if r.status == "unmapped_source"]
    assert len(unmapped) == 1


def test_full_coverage_every_column_reported():
    source = schema("src", [("id", "INT"), ("foo", "VARCHAR(10)")])
    target = schema("tgt", [("id", "INT"), ("baz", "VARCHAR(10)")])
    rows = match_schemas(source, target)
    statuses = {r.status for r in rows}
    assert statuses == {"matched", "unmapped_source", "unmapped_target"}
    assert len(rows) == 3
