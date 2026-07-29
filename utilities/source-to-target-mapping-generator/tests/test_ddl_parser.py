"""Tests for the stdlib-only CREATE TABLE DDL parser."""
import pytest

from stm_generator.ddl_parser import parse_ddl, parse_single_table

SIMPLE_DDL = """
CREATE TABLE customer (
    customer_id NUMBER(10,0) NOT NULL,
    full_name VARCHAR(100),
    email VARCHAR2(255) NOT NULL,
    created_at TIMESTAMP_NTZ(9)
);
"""

SNOWFLAKE_DDL_WITH_CONSTRAINTS = """
CREATE OR REPLACE TABLE analytics.dim_customer (
    customer_sk NUMBER(38,0) NOT NULL,
    customer_id VARCHAR(50),
    is_active BOOLEAN,
    CONSTRAINT pk_customer PRIMARY KEY (customer_sk)
);
"""

MULTI_TABLE_DDL = """
CREATE TABLE src_a (id INT, name VARCHAR(50));
CREATE TABLE src_b (id INT, value NUMBER(10,2));
"""


def test_parse_simple_table():
    tables = parse_ddl(SIMPLE_DDL)
    assert len(tables) == 1
    table = tables[0]
    assert table.table_name == "customer"
    assert [c.name for c in table.columns] == ["customer_id", "full_name", "email", "created_at"]


def test_nullability_detected():
    table = parse_ddl(SIMPLE_DDL)[0]
    by_name = {c.name: c for c in table.columns}
    assert by_name["customer_id"].nullable is False
    assert by_name["full_name"].nullable is True


def test_precision_scale_preserved():
    table = parse_ddl(SIMPLE_DDL)[0]
    by_name = {c.name: c for c in table.columns}
    assert by_name["customer_id"].raw_type == "NUMBER(10,0)"


def test_constraint_lines_skipped_not_parsed_as_columns():
    table = parse_ddl(SNOWFLAKE_DDL_WITH_CONSTRAINTS)[0]
    names = [c.name for c in table.columns]
    assert "pk_customer" not in names
    assert len(names) == 3


def test_schema_qualified_table_name():
    table = parse_ddl(SNOWFLAKE_DDL_WITH_CONSTRAINTS)[0]
    assert table.table_name == "analytics.dim_customer"


def test_comments_stripped():
    ddl = """
    CREATE TABLE t (
        id INT, -- primary key
        /* block comment */
        name VARCHAR(50)
    );
    """
    table = parse_ddl(ddl)[0]
    assert [c.name for c in table.columns] == ["id", "name"]


def test_multiple_tables_parsed():
    tables = parse_ddl(MULTI_TABLE_DDL)
    assert len(tables) == 2
    assert {t.table_name for t in tables} == {"src_a", "src_b"}


def test_parse_single_table_from_file(tmp_path):
    path = tmp_path / "t.sql"
    path.write_text(SIMPLE_DDL, encoding="utf-8")
    table = parse_single_table(path)
    assert table.table_name == "customer"


def test_parse_single_table_multiple_tables_requires_name(tmp_path):
    path = tmp_path / "t.sql"
    path.write_text(MULTI_TABLE_DDL, encoding="utf-8")
    with pytest.raises(ValueError):
        parse_single_table(path)
    table = parse_single_table(path, table_name="src_b")
    assert table.table_name == "src_b"


def test_parse_single_table_no_tables_raises(tmp_path):
    path = tmp_path / "empty.sql"
    path.write_text("-- nothing here\n", encoding="utf-8")
    with pytest.raises(ValueError):
        parse_single_table(path)
