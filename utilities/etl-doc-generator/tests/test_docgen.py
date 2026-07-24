import json

from etl_doc_generator.docgen import default_narrative, render_json, render_markdown
from etl_doc_generator.models import ColumnMapping, JoinClause, Pipeline, SourceTable


def _sample_pipeline() -> Pipeline:
    return Pipeline(
        source_file="orders.sql",
        statement_type="CTAS",
        target="analytics.fact_orders",
        sources=[SourceTable(name="raw.orders", alias="o")],
        joins=[JoinClause(join_type="INNER JOIN",
                           table=SourceTable(name="raw.customers", alias="c"),
                           condition="o.customer_id = c.customer_id")],
        column_mappings=[ColumnMapping(target_column="total", expression="SUM(o.amount)")],
        filters=["o.status = 'COMPLETED'"],
        group_by=["o.customer_id"],
    )


def test_render_markdown_contains_all_sections():
    md = render_markdown([_sample_pipeline()])
    assert "# Pipeline Documentation: analytics.fact_orders" in md
    assert "## Lineage" in md
    assert "```mermaid" in md
    assert "## Sources" in md
    assert "raw.orders" in md
    assert "## Join Logic" in md
    assert "INNER JOIN" in md
    assert "## Column Mapping" in md
    assert "SUM(o.amount)" in md
    assert "## Business Rules / Filters" in md
    assert "COMPLETED" in md
    assert "## Aggregation" in md
    assert "o.customer_id" in md


def test_render_markdown_empty():
    md = render_markdown([])
    assert "No pipelines detected" in md


def test_render_markdown_multiple_pipelines_separated():
    md = render_markdown([_sample_pipeline(), _sample_pipeline()])
    assert md.count("# Pipeline Documentation:") == 2
    assert "\n---\n" in md


def test_default_narrative_mentions_sources_and_target():
    narrative = default_narrative(_sample_pipeline())
    assert "raw.orders" in narrative
    assert "analytics.fact_orders" in narrative
    assert "join" in narrative.lower()


def test_render_json_round_trips():
    payload = json.loads(render_json([_sample_pipeline()]))
    assert len(payload) == 1
    assert payload[0]["target"] == "analytics.fact_orders"
    assert payload[0]["sources"][0]["name"] == "raw.orders"
    assert payload[0]["column_mappings"][0]["target_column"] == "total"
