"""Tests for analyzer, config, scoring, reports and CLI."""
import json
from pathlib import Path

import pytest

from sql_optimiser.analyzer import Analyzer, build_engine
from sql_optimiser.cli import main
from sql_optimiser.report import render_json, render_markdown

BAD_SQL = "SELECT * FROM a, b WHERE UPPER(a.name) = 'X';"
CLEAN_SQL = "SELECT id, name FROM customers WHERE id = 1;"


def test_score_penalises_findings():
    a = Analyzer()
    assert a.analyse_text(CLEAN_SQL).score == 100
    assert a.analyse_text(BAD_SQL).score < 100


def test_analyse_directory(tmp_path: Path):
    (tmp_path / "one.sql").write_text(BAD_SQL)
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "two.sql").write_text(CLEAN_SQL)
    results = Analyzer().analyse_paths([tmp_path])
    assert len(results) == 2


def test_severity_override(tmp_path: Path):
    cfg = {"severity_overrides": {"SQL001": "CRITICAL"}}
    engine = build_engine(cfg)
    f = [x for x in engine.evaluate("SELECT * FROM t;") if x.rule_id == "SQL001"][0]
    assert f.severity.value == "CRITICAL"


def test_json_report_is_valid():
    results = [Analyzer().analyse_text(BAD_SQL, source="x.sql")]
    payload = json.loads(render_json(results))
    assert payload[0]["source"] == "x.sql"
    assert payload[0]["findings"]


def test_markdown_report_contains_table():
    results = [Analyzer().analyse_text(BAD_SQL, source="x.sql")]
    assert "| Line |" in render_markdown(results)


def test_cli_exit_codes(tmp_path: Path, capsys):
    bad = tmp_path / "bad.sql"
    bad.write_text(BAD_SQL)
    good = tmp_path / "good.sql"
    good.write_text(CLEAN_SQL)

    assert main([str(good), "--fail-on", "CRITICAL"]) == 0
    assert main([str(bad), "--fail-on", "CRITICAL"]) == 1
    assert main([str(bad)]) == 0  # no gate, informational run


def test_cli_json_format(tmp_path: Path, capsys):
    f = tmp_path / "q.sql"
    f.write_text(BAD_SQL)
    main([str(f), "--format", "json"])
    out = capsys.readouterr().out
    assert json.loads(out)
