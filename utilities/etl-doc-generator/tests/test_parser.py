from etl_doc_generator.parser import parse_statement, parse_text

CTAS_SQL = """
CREATE OR REPLACE TABLE analytics.fact_customer_orders AS
SELECT
    o.customer_id AS customer_id,
    c.customer_name AS customer_name,
    SUM(o.order_amount) AS total_amount
FROM raw.orders o
INNER JOIN raw.customers c ON o.customer_id = c.customer_id
LEFT JOIN raw.regions r ON c.region_id = r.region_id
WHERE o.order_status = 'COMPLETED'
  AND o.order_date >= '2026-01-01'
GROUP BY o.customer_id, c.customer_name
"""

INSERT_SQL = """
INSERT INTO staging.customer_flags (customer_id, is_active)
SELECT customer_id, 1
FROM raw.customers
WHERE last_login_date > '2026-01-01'
"""

VIEW_SQL = """
CREATE OR REPLACE VIEW reporting.v_active_customers AS
SELECT customer_id, customer_name FROM raw.customers WHERE is_active = 1
"""

MERGE_SQL = """
MERGE INTO analytics.dim_customer AS tgt
USING staging.customer_updates src
ON tgt.customer_id = src.customer_id
WHEN MATCHED THEN UPDATE SET tgt.customer_name = src.customer_name, tgt.email = src.email
WHEN NOT MATCHED THEN INSERT (customer_id, customer_name, email)
    VALUES (src.customer_id, src.customer_name, src.email)
"""


def test_ctas_statement_type_and_target():
    p = parse_statement(CTAS_SQL)
    assert p is not None
    assert p.statement_type == "CTAS"
    assert p.target == "analytics.fact_customer_orders"


def test_ctas_sources_and_joins():
    p = parse_statement(CTAS_SQL)
    assert [s.name for s in p.sources] == ["raw.orders"]
    assert p.sources[0].alias == "o"
    assert [j.join_type for j in p.joins] == ["INNER JOIN", "LEFT JOIN"]
    assert p.joins[0].table.name == "raw.customers"
    assert p.joins[0].condition == "o.customer_id = c.customer_id"


def test_ctas_column_mappings():
    p = parse_statement(CTAS_SQL)
    names = [c.target_column for c in p.column_mappings]
    assert names == ["customer_id", "customer_name", "total_amount"]
    total_amount = next(c for c in p.column_mappings if c.target_column == "total_amount")
    assert total_amount.expression == "SUM(o.order_amount)"


def test_ctas_filters_and_group_by():
    p = parse_statement(CTAS_SQL)
    assert len(p.filters) == 2
    assert "order_status = 'COMPLETED'" in p.filters[0]
    assert p.group_by == ["o.customer_id", "c.customer_name"]


def test_insert_select():
    p = parse_statement(INSERT_SQL)
    assert p.statement_type == "INSERT_SELECT"
    assert p.target == "staging.customer_flags"
    assert p.sources[0].name == "raw.customers"
    assert len(p.filters) == 1


def test_create_view():
    p = parse_statement(VIEW_SQL)
    assert p.statement_type == "CREATE_VIEW"
    assert p.target == "reporting.v_active_customers"
    assert p.sources[0].name == "raw.customers"


def test_merge_statement():
    p = parse_statement(MERGE_SQL)
    assert p.statement_type == "MERGE"
    assert p.target == "analytics.dim_customer"
    assert p.sources[0].name == "staging.customer_updates"
    assert p.sources[0].alias == "src"
    assert p.joins[0].condition == "tgt.customer_id = src.customer_id"
    mapped = {c.target_column: c.expression for c in p.column_mappings}
    assert mapped["customer_name"] == "src.customer_name"
    assert mapped["email"] == "src.email"
    assert mapped["customer_id"] == "src.customer_id"


def test_parse_text_splits_multiple_statements():
    combined = CTAS_SQL + ";\n" + INSERT_SQL + ";\n" + MERGE_SQL + ";"
    pipelines = parse_text(combined, source_file="combined.sql")
    assert len(pipelines) == 3
    assert [p.statement_type for p in pipelines] == ["CTAS", "INSERT_SELECT", "MERGE"]
    assert all(p.source_file == "combined.sql" for p in pipelines)


def test_unrecognised_statement_returns_none():
    p = parse_statement("DROP TABLE foo")
    assert p is None


def test_semicolon_inside_string_literal_not_split():
    sql = "INSERT INTO t SELECT a FROM s WHERE a = 'x;y'"
    pipelines = parse_text(sql + ";")
    assert len(pipelines) == 1
    assert pipelines[0].filters == ["a = 'x;y'"]


def test_select_star():
    p = parse_statement("CREATE TABLE t AS SELECT * FROM s")
    assert p.column_mappings[0].target_column == "*"


def test_comments_are_ignored():
    sql = """
    -- header comment
    CREATE TABLE t AS
    SELECT a AS a /* inline */
    FROM s -- trailing
    WHERE a = 1
    """
    p = parse_statement(sql)
    assert p.statement_type == "CTAS"
    assert p.sources[0].name == "s"
    assert p.filters == ["a = 1"]
