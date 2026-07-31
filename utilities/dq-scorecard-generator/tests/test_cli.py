"""End-to-end CLI tests including the --fail-under CI gate and history round-trip."""
from __future__ import annotations

import json
from pathlib import Path

from conftest import make_column_dict, make_profile_dict, write_profile

from dq_scorecard.cli import EXIT_ERROR, EXIT_FAIL_UNDER, EXIT_OK, main


class TestBasicRuns:
    def test_markdown_to_stdout(self, profile_dir: Path, capsys):
        write_profile(profile_dir, "c.json", make_profile_dict())
        assert main([str(profile_dir)]) == EXIT_OK
        out = capsys.readouterr().out
        assert "# Data Quality Scorecard" in out
        assert "customers.csv" in out

    def test_json_format(self, profile_dir: Path, capsys):
        write_profile(profile_dir, "c.json", make_profile_dict())
        assert main([str(profile_dir), "--format", "json"]) == EXIT_OK
        data = json.loads(capsys.readouterr().out)
        assert data["datasets"][0]["source"] == "customers.csv"

    def test_html_output_file(self, profile_dir: Path, tmp_path: Path):
        write_profile(profile_dir, "c.json", make_profile_dict())
        out_file = tmp_path / "card.html"
        assert main([str(profile_dir), "--format", "html", "--output", str(out_file)]) == EXIT_OK
        assert out_file.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")

    def test_multiple_profiles(self, profile_dir: Path, capsys):
        write_profile(profile_dir, "a.json", make_profile_dict(source="a.csv"))
        write_profile(profile_dir, "b.json", make_profile_dict(source="b.csv"))
        assert main([str(profile_dir)]) == EXIT_OK
        out = capsys.readouterr().out
        assert "a.csv" in out and "b.csv" in out


class TestErrors:
    def test_missing_path_exits_1(self, tmp_path: Path, capsys):
        assert main([str(tmp_path / "ghost")]) == EXIT_ERROR
        assert "error:" in capsys.readouterr().err

    def test_invalid_profile_exits_1(self, profile_dir: Path, capsys):
        (profile_dir / "bad.json").write_text("nope", encoding="utf-8")
        assert main([str(profile_dir)]) == EXIT_ERROR
        assert "error:" in capsys.readouterr().err

    def test_invalid_config_exits_1(self, profile_dir: Path, tmp_path: Path, capsys):
        write_profile(profile_dir, "c.json", make_profile_dict())
        bad_config = tmp_path / "cfg.json"
        bad_config.write_text('{"weights": {"nope": 1}}', encoding="utf-8")
        assert main([str(profile_dir), "--config", str(bad_config)]) == EXIT_ERROR


class TestFailUnderGate:
    def test_pass_when_above(self, profile_dir: Path, capsys):
        write_profile(profile_dir, "c.json", make_profile_dict())
        assert main([str(profile_dir), "--fail-under", "50"]) == EXIT_OK

    def test_fail_when_below(self, profile_dir: Path, capsys):
        bad_col = make_column_dict(
            "everything_null", null_count=100, null_pct=100.0, distinct_count=0,
            is_candidate_key=False,
        )
        data = make_profile_dict(columns=[bad_col], column_count=1)
        data["violations"] = [{"rule": "not_null"}] * 20
        write_profile(profile_dir, "bad.json", data)
        assert main([str(profile_dir), "--fail-under", "99"]) == EXIT_FAIL_UNDER
        assert "FAIL" in capsys.readouterr().err


class TestHistoryIntegration:
    def test_history_written_and_trended(self, profile_dir: Path, tmp_path: Path, capsys):
        write_profile(profile_dir, "c.json", make_profile_dict())
        history = tmp_path / "h.jsonl"
        assert main([str(profile_dir), "--history", str(history)]) == EXIT_OK
        assert history.exists()
        first_lines = history.read_text(encoding="utf-8").splitlines()
        assert len(first_lines) == 2  # dataset + portfolio
        capsys.readouterr()

        # second run sees the first as "previous"
        assert main([str(profile_dir), "--history", str(history), "--format", "json"]) == EXIT_OK
        data = json.loads(capsys.readouterr().out)
        assert data["trends"]["customers.csv"]["previous"] is not None
        assert len(history.read_text(encoding="utf-8").splitlines()) == 4

    def test_no_append_dry_run(self, profile_dir: Path, tmp_path: Path, capsys):
        write_profile(profile_dir, "c.json", make_profile_dict())
        history = tmp_path / "h.jsonl"
        assert main([str(profile_dir), "--history", str(history), "--no-append"]) == EXIT_OK
        assert not history.exists()

    def test_narrative_always_present(self, profile_dir: Path, capsys):
        write_profile(profile_dir, "c.json", make_profile_dict())
        assert main([str(profile_dir), "--format", "json"]) == EXIT_OK
        data = json.loads(capsys.readouterr().out)
        assert data["narrative"]  # deterministic template without API key
