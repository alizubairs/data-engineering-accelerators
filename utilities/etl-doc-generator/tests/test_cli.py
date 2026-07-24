import json

from etl_doc_generator.cli import main

SQL = "CREATE TABLE t AS SELECT a AS a, SUM(b) AS total FROM s WHERE a > 1"


def test_cli_markdown_stdout(tmp_path, capsys):
    sql_file = tmp_path / "p.sql"
    sql_file.write_text(SQL)
    rc = main([str(sql_file)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "# Pipeline Documentation: t" in out


def test_cli_json_stdout(tmp_path, capsys):
    sql_file = tmp_path / "p.sql"
    sql_file.write_text(SQL)
    rc = main([str(sql_file), "--format", "json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload[0]["target"] == "t"


def test_cli_output_dir_writes_file(tmp_path, capsys):
    sql_file = tmp_path / "p.sql"
    sql_file.write_text(SQL)
    out_dir = tmp_path / "out"
    rc = main([str(sql_file), "--output-dir", str(out_dir)])
    assert rc == 0
    written = out_dir / "p.md"
    assert written.exists()
    assert "Pipeline Documentation" in written.read_text()


def test_cli_no_pipelines_found_returns_1(tmp_path, capsys):
    sql_file = tmp_path / "p.sql"
    sql_file.write_text("DROP TABLE t")
    rc = main([str(sql_file)])
    assert rc == 1


def test_cli_ai_flag_falls_back_without_api_key(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    sql_file = tmp_path / "p.sql"
    sql_file.write_text(SQL)
    rc = main([str(sql_file), "--ai"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Pipeline Documentation" in out
