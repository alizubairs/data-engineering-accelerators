"""Unit tests for the rule engine."""
import pytest

from sql_optimiser.models import Severity
from sql_optimiser.rules import RuleEngine, strip_noise


@pytest.fixture
def engine() -> RuleEngine:
    return RuleEngine()


def rule_ids(engine: RuleEngine, sql: str) -> set[str]:
    return {f.rule_id for f in engine.evaluate(sql)}


def test_select_star_detected(engine):
    assert "SQL001" in rule_ids(engine, "SELECT * FROM sales.orders;")


def test_explicit_columns_clean(engine):
    assert "SQL001" not in rule_ids(engine, "SELECT order_id, amount FROM sales.orders;")


def test_function_on_filter_column(engine):
    sql = "SELECT id FROM t WHERE UPPER(customer_name) = 'ACME';"
    assert "SQL002" in rule_ids(engine, sql)


def test_not_in_subquery(engine):
    sql = "SELECT id FROM a WHERE id NOT IN (SELECT id FROM b);"
    assert "SQL003" in rule_ids(engine, sql)


def test_implicit_cross_join(engine):
    sql = "SELECT a.x FROM tab_a a, tab_b b WHERE a.id = b.id;"
    assert "SQL004" in rule_ids(engine, sql)


def test_explicit_join_clean(engine):
    sql = "SELECT a.x FROM tab_a a JOIN tab_b b ON a.id = b.id;"
    assert "SQL004" not in rule_ids(engine, sql)


def test_leading_wildcard(engine):
    assert "SQL006" in rule_ids(engine, "SELECT c FROM t WHERE name LIKE '%smith';")


def test_union_vs_union_all(engine):
    assert "SQL007" in rule_ids(engine, "SELECT a FROM t1 UNION SELECT a FROM t2;")
    assert "SQL007" not in rule_ids(engine, "SELECT a FROM t1 UNION ALL SELECT a FROM t2;")


def test_delete_without_where(engine):
    assert "SQL009" in rule_ids(engine, "DELETE FROM staging.orders;")
    assert "SQL009" not in rule_ids(engine, "DELETE FROM staging.orders WHERE load_date < '2026-01-01';")


def test_comments_are_ignored(engine):
    sql = "-- SELECT * FROM commented_out\nSELECT id FROM t WHERE id = 1;"
    assert "SQL001" not in rule_ids(engine, sql)


def test_string_literals_are_ignored(engine):
    sql = "SELECT id FROM t WHERE note = 'DELETE FROM x';"
    assert "SQL009" not in rule_ids(engine, sql)


def test_disabled_rules_respected():
    engine = RuleEngine(disabled={"SQL001"})
    assert "SQL001" not in rule_ids(engine, "SELECT * FROM t;")


def test_finding_line_numbers(engine):
    sql = "SELECT id\nFROM t\nWHERE UPPER(name) = 'X';"
    f = [x for x in engine.evaluate(sql) if x.rule_id == "SQL002"][0]
    assert f.line == 3
    assert f.severity == Severity.CRITICAL


def test_strip_noise_preserves_lines():
    sql = "/* multi\nline\ncomment */ SELECT 1;"
    assert strip_noise(sql).count("\n") == sql.count("\n")
