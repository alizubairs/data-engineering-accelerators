"""End-to-end CLI tests."""
import json

import pytest

from stm_generator.cli import main

SOURCE_DDL = """
CREATE TABLE customer (
    customer_id NUMBER(10,0) NOT NULL,
    full_name VARCHAR(100),
    legacy_flag VARCHAR(1)
);
"""

TARGET_DDL = """
CREATE TABLE dim_customer (
    customer_id NUMBER(10,0) NOT NULL,
    full_name VARCHAR(100),
    load_ts TIMESTAMP_NTZ(9)
);
"""


@pytest.fixture
def ddl_files(tmp_path):
    src = tmp_path / "source.sql"
    tgt = tmp_path / "target.sql"
    src.write_text(SOURCE_DDL, encoding="utf-8")
    tgt.write_text(TARGET_DDL, encoding="utf-8")
    return src, tgt


def test_cli_markdown_output(ddl_files, capsys):
    src, tgt = ddl_files
    exit_code = main(["--source", str(src), "--target", str(tgt)])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "customer" in captured.out
    assert "dim_customer" in captured.out


def test_cli_json_output_is_valid(ddl_files, capsys):
    src, tgt = ddl_files
    main(["--source", str(src), "--target", str(tgt), "--format", "json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["summary"]["unmapped_source"] == 1
    assert payload["summary"]["unmapped_target"] == 1


def test_cli_writes_to_output_file(ddl_files, tmp_path):
    src, tgt = ddl_files
    out_file = tmp_path / "stm.csv"
    exit_code = main(["--source", str(src), "--target", str(tgt), "--format", "csv", "--output", str(out_file)])
    assert exit_code == 0
    assert out_file.exists()
    assert "source_column" in out_file.read_text(encoding="utf-8")


def test_cli_fail_on_gaps_returns_nonzero(ddl_files, capsys):
    src, tgt = ddl_files
    exit_code = main(["--source", str(src), "--target", str(tgt), "--fail-on-gaps"])
    capsys.readouterr()
    assert exit_code == 1


def test_cli_missing_file_returns_error(tmp_path, capsys):
    exit_code = main(["--source", str(tmp_path / "missing.sql"), "--target", str(tmp_path / "missing2.sql")])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "error" in captured.err
