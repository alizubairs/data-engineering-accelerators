import json

from etl_lineage.graph import LineageGraph
from etl_lineage.models import LineageEdge
from etl_lineage.render import default_narrative, render_json, render_markdown, render_mermaid


def E(src, tgt, stmt="INSERT", file="f.sql"):
    return LineageEdge(target=tgt, source=src, statement_type=stmt, file=file)


def graph():
    return LineageGraph([E("raw.orders", "stg_orders", "CTAS"), E("stg_orders", "mart_sales")])


class TestMermaid:
    def test_flowchart_header_and_edges(self):
        out = render_mermaid(graph())
        assert out.startswith("flowchart LR")
        assert "raw_orders -->|CTAS| stg_orders" in out
        assert "stg_orders -->|INSERT| mart_sales" in out

    def test_ids_sanitised_labels_original(self):
        out = render_mermaid(graph())
        assert '[("raw.orders")]' in out  # label keeps the dot
        assert "raw_orders" in out  # id does not

    def test_kind_classes_present(self):
        out = render_mermaid(graph())
        assert ":::source" in out and ":::transform" in out and ":::sink" in out
        assert "classDef sink" in out


class TestMarkdown:
    def test_sections_present(self):
        out = render_markdown(graph(), "sql/", 2, [])
        for heading in ("# ETL Lineage Report", "## Summary", "## Diagram",
                        "## Node Inventory", "## Edges", "## Warnings"):
            assert heading in out

    def test_impact_section(self):
        g = graph()
        out = render_markdown(g, "sql/", 2, [], impact=g.impact("stg_orders"))
        assert "## Impact Analysis — stg_orders" in out
        assert "mart_sales" in out

    def test_warnings_rendered(self):
        out = render_markdown(graph(), "sql/", 2, ["f.sql: something odd"])
        assert "something odd" in out

    def test_clean_graph_says_none(self):
        assert "None." in render_markdown(graph(), "sql/", 2, [])

    def test_multi_writer_warning(self):
        g = LineageGraph([E("a", "t", file="one.sql"), E("b", "t", file="two.sql")])
        out = render_markdown(g, "sql/", 2, [])
        assert "Multi-writer" in out

    def test_custom_narrative_used(self):
        out = render_markdown(graph(), "sql/", 2, [], narrative="CUSTOM NARRATIVE")
        assert "CUSTOM NARRATIVE" in out


class TestJson:
    def test_valid_json_with_expected_keys(self):
        doc = json.loads(render_json(graph(), "sql/", 2, []))
        assert doc["tool"] == "etl-lineage-graph-builder"
        assert doc["files_scanned"] == 2
        assert {n["name"] for n in doc["nodes"]} == {"raw.orders", "stg_orders", "mart_sales"}
        assert len(doc["edges"]) == 2
        assert doc["cycles"] == []

    def test_impact_included_when_given(self):
        g = graph()
        doc = json.loads(render_json(g, "sql/", 2, [], impact=g.impact("raw.orders")))
        assert doc["impact"]["downstream"] == ["mart_sales", "stg_orders"]


class TestNarrative:
    def test_counts_in_narrative(self):
        text = default_narrative(graph())
        assert "3 tables/views" in text
        assert "No circular dependencies" in text

    def test_cycle_mentioned(self):
        g = LineageGraph([E("a", "b"), E("b", "a")])
        assert "circular" in default_narrative(g)
