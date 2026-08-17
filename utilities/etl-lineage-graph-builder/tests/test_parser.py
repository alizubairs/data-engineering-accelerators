from pathlib import Path

from etl_lineage.parser import clean_ident, discover_files, parse_sql, scan_directory


def edge_pairs(edges):
    return {(e.source, e.target) for e in edges}


class TestWriterDetection:
    def test_ctas(self):
        edges, _ = parse_sql("CREATE TABLE stg.orders AS SELECT * FROM raw.orders", "f.sql")
        assert edge_pairs(edges) == {("raw.orders", "stg.orders")}
        assert edges[0].statement_type == "CTAS"

    def test_create_or_replace_transient_table(self):
        sql = "CREATE OR REPLACE TRANSIENT TABLE t AS SELECT a FROM s"
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("s", "t")}

    def test_view(self):
        edges, _ = parse_sql("CREATE OR REPLACE VIEW v_sales AS SELECT * FROM fact_sales", "f.sql")
        assert edges[0].statement_type == "VIEW"
        assert edge_pairs(edges) == {("fact_sales", "v_sales")}

    def test_view_with_column_list(self):
        sql = "CREATE VIEW v (a, b) AS SELECT x, y FROM src"
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("src", "v")}

    def test_insert_select(self):
        sql = "INSERT INTO tgt (a, b) SELECT a, b FROM src_a JOIN src_b ON src_a.id = src_b.id"
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("src_a", "tgt"), ("src_b", "tgt")}
        assert all(e.statement_type == "INSERT" for e in edges)

    def test_insert_values_ignored(self):
        edges, _ = parse_sql("INSERT INTO t (a) VALUES (1)", "f.sql")
        assert edges == []

    def test_merge_with_plain_using(self):
        sql = "MERGE INTO dim_cust d USING stg_cust s ON d.id = s.id WHEN MATCHED THEN UPDATE SET d.n = s.n"
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("stg_cust", "dim_cust")}
        assert edges[0].statement_type == "MERGE"

    def test_merge_with_subquery_using(self):
        sql = (
            "MERGE INTO dim_prod d USING (SELECT * FROM stg_prod WHERE rn = 1) s "
            "ON d.id = s.id WHEN MATCHED THEN UPDATE SET d.n = s.n"
        )
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("stg_prod", "dim_prod")}

    def test_plain_ddl_ignored(self):
        edges, _ = parse_sql("CREATE TABLE t (id INT, name VARCHAR)", "f.sql")
        assert edges == []

    def test_plain_select_ignored(self):
        edges, _ = parse_sql("SELECT * FROM t", "f.sql")
        assert edges == []


class TestSourceExtraction:
    def test_comma_separated_from_list(self):
        edges, _ = parse_sql("CREATE TABLE t AS SELECT * FROM a, b WHERE a.id = b.id", "f.sql")
        assert edge_pairs(edges) == {("a", "t"), ("b", "t")}

    def test_subquery_sources_captured(self):
        sql = "CREATE TABLE t AS SELECT * FROM (SELECT * FROM inner_tbl) sub"
        edges, _ = parse_sql(sql, "f.sql")
        assert ("inner_tbl", "t") in edge_pairs(edges)

    def test_cte_names_excluded(self):
        sql = (
            "CREATE TABLE t AS WITH recent AS (SELECT * FROM raw_events), "
            "agg AS (SELECT * FROM recent) SELECT * FROM agg"
        )
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("raw_events", "t")}

    def test_extract_from_not_a_source(self):
        sql = "CREATE TABLE t AS SELECT EXTRACT(YEAR FROM order_date) y FROM orders"
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("orders", "t")}

    def test_join_variants(self):
        sql = (
            "CREATE TABLE t AS SELECT * FROM a "
            "LEFT OUTER JOIN b ON a.i = b.i INNER JOIN c ON a.i = c.i"
        )
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("a", "t"), ("b", "t"), ("c", "t")}

    def test_quoted_identifiers_cleaned(self):
        edges, _ = parse_sql('CREATE TABLE "Tgt Tbl" AS SELECT * FROM "Src Tbl"', "f.sql")
        assert edge_pairs(edges) == {("Src Tbl", "Tgt Tbl")}
        assert clean_ident('"x"') == "x"

    def test_self_reference_skipped_with_warning(self):
        edges, warnings = parse_sql("INSERT INTO t SELECT * FROM t WHERE d > 1", "f.sql")
        assert edges == []
        assert any("self-reference" in w for w in warnings)

    def test_from_in_string_literal_ignored(self):
        sql = "CREATE TABLE t AS SELECT 'FROM fake_tbl' AS c FROM real_tbl"
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("real_tbl", "t")}

    def test_from_in_comment_ignored(self):
        sql = "CREATE TABLE t AS SELECT * -- FROM ghost\nFROM real"
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("real", "t")}

    def test_no_sources_warning(self):
        _, warnings = parse_sql("CREATE TABLE t AS SELECT 1 AS one", "f.sql")
        assert any("no detectable sources" in w for w in warnings)


class TestMultiStatementFiles:
    def test_two_statements_two_targets(self):
        sql = (
            "CREATE TABLE stg AS SELECT * FROM raw;\n"
            "INSERT INTO mart SELECT * FROM stg;"
        )
        edges, _ = parse_sql(sql, "f.sql")
        assert edge_pairs(edges) == {("raw", "stg"), ("stg", "mart")}


class TestScanDirectory:
    def _write(self, root: Path, rel: str, text: str):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def test_recursive_scan(self, tmp_path):
        self._write(tmp_path, "a/stage.sql", "CREATE TABLE stg AS SELECT * FROM raw")
        self._write(tmp_path, "b/mart.sql", "INSERT INTO mart SELECT * FROM stg")
        edges, _, n = scan_directory(tmp_path)
        assert n == 2
        assert edge_pairs(edges) == {("raw", "stg"), ("stg", "mart")}
        files = {e.file for e in edges}
        assert files == {"a/stage.sql", "b/mart.sql"}

    def test_exclude_glob(self, tmp_path):
        self._write(tmp_path, "keep.sql", "CREATE TABLE t AS SELECT * FROM s")
        self._write(tmp_path, "archive/old.sql", "CREATE TABLE o AS SELECT * FROM s")
        edges, _, n = scan_directory(tmp_path, exclude=["archive/*"])
        assert n == 1
        assert {e.target for e in edges} == {"t"}

    def test_non_sql_files_ignored(self, tmp_path):
        self._write(tmp_path, "readme.txt", "CREATE TABLE t AS SELECT * FROM s")
        assert discover_files(tmp_path) == []
