import json

import pytest

from etl_lineage.cli import main


@pytest.fixture()
def sql_repo(tmp_path):
    (tmp_path / "01_stage.sql").write_text(
        "CREATE TABLE stg_orders AS SELECT * FROM raw_orders;", encoding="utf-8"
    )
    (tmp_path / "02_mart.sql").write_text(
        "INSERT INTO mart_sales SELECT * FROM stg_orders JOIN dim_date ON 1=1;", encoding="utf-8"
    )
    return tmp_path


@pytest.fixture()
def cyclic_repo(tmp_path):
    (tmp_path / "a.sql").write_text("INSERT INTO a SELECT * FROM b;", encoding="utf-8")
    (tmp_path / "b.sql").write_text("INSERT INTO b SELECT * FROM a;", encoding="utf-8")
    return tmp_path


class TestHappyPath:
    def test_markdown_default(self, sql_repo, capsys):
        assert main([str(sql_repo)]) == 0
        out = capsys.readouterr().out
        assert "# ETL Lineage Report" in out
        assert "mart_sales" in out

    def test_mermaid_format(self, sql_repo, capsys):
        assert main([str(sql_repo), "--format", "mermaid"]) == 0
        assert capsys.readouterr().out.startswith("flowchart LR")

    def test_json_format(self, sql_repo, capsys):
        assert main([str(sql_repo), "--format", "json"]) == 0
        doc = json.loads(capsys.readouterr().out)
        assert doc["files_scanned"] == 2

    def test_output_file(self, sql_repo, tmp_path, capsys):
        dest = tmp_path / "report.md"
        assert main([str(sql_repo), "-o", str(dest)]) == 0
        assert "# ETL Lineage Report" in dest.read_text(encoding="utf-8")
        assert capsys.readouterr().out == ""

    def test_impact_flag(self, sql_repo, capsys):
        assert main([str(sql_repo), "--impact", "stg_orders"]) == 0
        assert "## Impact Analysis — stg_orders" in capsys.readouterr().out

    def test_exclude(self, sql_repo, capsys):
        assert main([str(sql_repo), "--format", "json", "--exclude", "02_*.sql"]) == 0
        doc = json.loads(capsys.readouterr().out)
        assert doc["files_scanned"] == 1


class TestErrors:
    def test_missing_directory(self, tmp_path):
        assert main([str(tmp_path / "nope")]) == 1

    def test_no_sql_files(self, tmp_path):
        assert main([str(tmp_path)]) == 1

    def test_unknown_impact_table(self, sql_repo):
        assert main([str(sql_repo), "--impact", "ghost_table"]) == 1


class TestCiGate:
    def test_fail_on_cycles_exits_2(self, cyclic_repo):
        assert main([str(cyclic_repo), "--fail-on-cycles"]) == 2

    def test_cycles_without_flag_exit_0(self, cyclic_repo):
        assert main([str(cyclic_repo)]) == 0

    def test_acyclic_with_flag_exit_0(self, sql_repo):
        assert main([str(sql_repo), "--fail-on-cycles"]) == 0


class TestAiDegradation:
    def test_ai_flag_degrades_gracefully_without_key(self, sql_repo, capsys, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        assert main([str(sql_repo), "--ai"]) == 0
        captured = capsys.readouterr()
        assert "# ETL Lineage Report" in captured.out
        assert "GenAI layer unavailable" in captured.err
