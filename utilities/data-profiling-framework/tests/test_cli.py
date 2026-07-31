import json

import pytest

from data_profiler.cli import EXIT_ERROR, EXIT_OK, EXIT_VIOLATIONS, main


@pytest.fixture()
def data_file(tmp_path):
    f = tmp_path / "data.csv"
    f.write_text(
        "id,name,amount\n1,Alice,10.5\n2,Bob,20\n3,,\n",
        encoding="utf-8",
    )
    return f


class TestBasicRuns:
    def test_markdown_to_stdout(self, data_file, capsys):
        assert main([str(data_file)]) == EXIT_OK
        out = capsys.readouterr().out
        assert "# Data Profile" in out
        assert "`id`" in out

    def test_json_format(self, data_file, capsys):
        assert main([str(data_file), "--format", "json"]) == EXIT_OK
        data = json.loads(capsys.readouterr().out)
        assert data["row_count"] == 3

    def test_csv_format(self, data_file, capsys):
        assert main([str(data_file), "--format", "csv"]) == EXIT_OK
        assert capsys.readouterr().out.startswith("name,")

    def test_output_file(self, data_file, tmp_path, capsys):
        out_file = tmp_path / "report" / "profile.md"
        assert main([str(data_file), "--output", str(out_file)]) == EXIT_OK
        assert out_file.is_file()
        assert "written to" in capsys.readouterr().out

    def test_no_samples(self, data_file, capsys):
        assert main([str(data_file), "--no-samples"]) == EXIT_OK
        assert "## Top Values" not in capsys.readouterr().out


class TestErrors:
    def test_missing_file(self, tmp_path, capsys):
        assert main([str(tmp_path / "nope.csv")]) == EXIT_ERROR
        assert "error:" in capsys.readouterr().err

    def test_invalid_checks_config(self, data_file, tmp_path, capsys):
        bad = tmp_path / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        assert main([str(data_file), "--checks", str(bad)]) == EXIT_ERROR
        assert "invalid checks config" in capsys.readouterr().err


class TestChecksGate:
    def _rules(self, tmp_path):
        f = tmp_path / "rules.json"
        f.write_text(
            json.dumps({"columns": {"name": {"not_null": True}}}),
            encoding="utf-8",
        )
        return f

    def test_violations_reported_but_exit_ok_without_flag(self, data_file, tmp_path, capsys):
        assert main([str(data_file), "--checks", str(self._rules(tmp_path))]) == EXIT_OK
        captured = capsys.readouterr()
        assert "violation" in captured.err

    def test_fail_on_violations_exit_code(self, data_file, tmp_path):
        code = main([str(data_file), "--checks", str(self._rules(tmp_path)), "--fail-on-violations"])
        assert code == EXIT_VIOLATIONS

    def test_clean_checks_exit_ok(self, data_file, tmp_path):
        f = tmp_path / "rules.json"
        f.write_text(json.dumps({"columns": {"id": {"not_null": True}}}), encoding="utf-8")
        assert main([str(data_file), "--checks", str(f), "--fail-on-violations"]) == EXIT_OK
