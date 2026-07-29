"""Tests for markdown/CSV/JSON report rendering."""
import csv
import io
import json

from stm_generator.models import MappingRow
from stm_generator.report import summarize, to_csv, to_json, to_markdown

ROWS = [
    MappingRow("id", "INT", "id", "INT", "exact", 1.0, "matched", "Exact name match, compatible types."),
    MappingRow("amt", "VARCHAR(10)", "amt", "NUMBER(10,2)", "exact", 1.0, "type_mismatch", "needs CAST"),
    MappingRow("legacy", "VARCHAR(1)", None, None, "none", 0.0, "unmapped_source", "risk"),
    MappingRow(None, None, "new_col", "NUMBER(10,0)", "none", 0.0, "unmapped_target", "needs default"),
]


def test_summarize_counts():
    summary = summarize(ROWS)
    assert summary["total_rows"] == 4
    assert summary["matched"] == 1
    assert summary["type_mismatch"] == 1
    assert summary["unmapped_source"] == 1
    assert summary["unmapped_target"] == 1


def test_markdown_contains_table_and_summary():
    md = to_markdown(ROWS, "src_customer", "dim_customer")
    assert "src_customer" in md
    assert "dim_customer" in md
    assert "| id | INT | id | INT |" in md
    assert "## Summary" in md
    assert "Total rows" in md


def test_csv_round_trips():
    text = to_csv(ROWS)
    reader = csv.DictReader(io.StringIO(text))
    records = list(reader)
    assert len(records) == 4
    assert records[0]["source_column"] == "id"
    assert records[2]["target_column"] == ""


def test_json_is_valid_and_structured():
    text = to_json(ROWS, "src_customer", "dim_customer")
    payload = json.loads(text)
    assert payload["source_table"] == "src_customer"
    assert payload["target_table"] == "dim_customer"
    assert len(payload["mappings"]) == 4
    assert payload["summary"]["matched"] == 1
