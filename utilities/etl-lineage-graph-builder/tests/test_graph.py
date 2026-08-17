from etl_lineage.graph import LineageGraph
from etl_lineage.models import LineageEdge


def E(src, tgt, stmt="INSERT", file="f.sql"):
    return LineageEdge(target=tgt, source=src, statement_type=stmt, file=file)


class TestBuild:
    def test_classification(self):
        g = LineageGraph([E("raw", "stg"), E("stg", "mart")])
        assert g.nodes["raw"].kind == "source"
        assert g.nodes["stg"].kind == "transform"
        assert g.nodes["mart"].kind == "sink"

    def test_case_insensitive_merge_keeps_first_spelling(self):
        g = LineageGraph([E("Raw_Orders", "stg"), E("RAW_ORDERS", "other")])
        assert len(g.nodes) == 3
        assert g.nodes["raw_orders"].name == "Raw_Orders"

    def test_dedupe_identical_edges(self):
        g = LineageGraph([E("a", "b"), E("a", "b")])
        assert len(g.edges) == 1

    def test_same_pair_different_files_kept(self):
        g = LineageGraph([E("a", "b", file="one.sql"), E("a", "b", file="two.sql")])
        assert len(g.edges) == 2

    def test_written_and_read_by(self):
        g = LineageGraph([E("raw", "stg", file="load.sql")])
        assert g.nodes["stg"].written_by == ["load.sql"]
        assert g.nodes["raw"].read_by == ["load.sql"]

    def test_summary(self):
        g = LineageGraph([E("raw", "stg"), E("stg", "mart")])
        assert g.summary() == {"nodes": 3, "edges": 2, "sources": 1, "transforms": 1, "sinks": 1}


class TestImpact:
    def _chain(self):
        return LineageGraph([E("raw", "stg"), E("stg", "mart"), E("mart", "rpt"), E("dim", "mart")])

    def test_downstream_closure(self):
        impact = self._chain().impact("stg")
        assert impact.downstream == ["mart", "rpt"]

    def test_upstream_closure(self):
        impact = self._chain().impact("mart")
        assert impact.upstream == ["dim", "raw", "stg"]

    def test_case_insensitive_lookup(self):
        impact = self._chain().impact("STG")
        assert impact is not None and impact.table == "stg"

    def test_unknown_table_returns_none(self):
        assert self._chain().impact("nope") is None

    def test_source_has_no_upstream(self):
        impact = self._chain().impact("raw")
        assert impact.upstream == []
        assert impact.downstream == ["mart", "rpt", "stg"]


class TestCycles:
    def test_acyclic_graph_no_cycles(self):
        g = LineageGraph([E("a", "b"), E("b", "c")])
        assert g.cycle_nodes() == []

    def test_two_node_cycle_detected(self):
        g = LineageGraph([E("a", "b"), E("b", "a")])
        assert g.cycle_nodes() == ["a", "b"]

    def test_cycle_plus_acyclic_branch(self):
        g = LineageGraph([E("a", "b"), E("b", "a"), E("x", "y")])
        assert g.cycle_nodes() == ["a", "b"]


class TestMultiWriters:
    def test_single_writer_not_flagged(self):
        g = LineageGraph([E("a", "t", file="one.sql")])
        assert g.multi_writers() == {}

    def test_multi_writer_flagged(self):
        g = LineageGraph([E("a", "t", file="one.sql"), E("b", "t", file="two.sql")])
        assert g.multi_writers() == {"t": ["one.sql", "two.sql"]}
