"""Tests for loader: discovery, validation, and ProfileSummary mapping."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from conftest import make_column_dict, make_profile_dict, write_profile

from dq_scorecard.loader import ProfileLoadError, discover, load_profile, load_profiles


class TestDiscover:
    def test_directory_globs_json_sorted(self, profile_dir: Path):
        write_profile(profile_dir, "b.json", make_profile_dict())
        write_profile(profile_dir, "a.json", make_profile_dict())
        (profile_dir / "notes.txt").write_text("ignore me")
        found = discover([profile_dir])
        assert [p.name for p in found] == ["a.json", "b.json"]

    def test_explicit_file(self, profile_dir: Path):
        p = write_profile(profile_dir, "one.json", make_profile_dict())
        assert discover([p]) == [p]

    def test_mixed_files_and_dirs(self, profile_dir: Path, tmp_path: Path):
        extra = write_profile(tmp_path, "extra.json", make_profile_dict())
        inside = write_profile(profile_dir, "inside.json", make_profile_dict())
        assert discover([profile_dir, extra]) == [inside, extra]

    def test_missing_path_raises(self, tmp_path: Path):
        with pytest.raises(ProfileLoadError, match="not found"):
            discover([tmp_path / "ghost.json"])

    def test_empty_directory_raises(self, profile_dir: Path):
        with pytest.raises(ProfileLoadError, match="no profile JSON"):
            discover([profile_dir])


class TestLoadProfile:
    def test_valid_profile_maps_fields(self, profile_dir: Path):
        p = write_profile(profile_dir, "c.json", make_profile_dict(row_count=250, malformed_row_count=3))
        summary = load_profile(p)
        assert summary.source == "customers.csv"
        assert summary.row_count == 250
        assert summary.malformed_row_count == 3
        assert [c.name for c in summary.columns] == ["id", "email"]
        assert summary.columns[0].is_candidate_key is True
        assert summary.columns[1].null_pct == 5.0

    def test_violations_key_counted(self, profile_dir: Path):
        data = make_profile_dict()
        data["violations"] = [{"a": 1}, {"b": 2}]
        p = write_profile(profile_dir, "v.json", data)
        assert load_profile(p).violation_count == 2

    def test_no_violations_key_means_none(self, profile_dir: Path):
        p = write_profile(profile_dir, "nv.json", make_profile_dict())
        assert load_profile(p).violation_count is None

    def test_empty_violations_list_is_zero(self, profile_dir: Path):
        data = make_profile_dict()
        data["violations"] = []
        p = write_profile(profile_dir, "zero.json", data)
        assert load_profile(p).violation_count == 0

    def test_age_hours_from_mtime(self, profile_dir: Path):
        p = write_profile(profile_dir, "aged.json", make_profile_dict())
        now = time.time() + 7200  # pretend 2h in the future
        summary = load_profile(p, now=now)
        assert summary.profile_age_hours == pytest.approx(2.0, abs=0.1)

    def test_invalid_json_raises(self, profile_dir: Path):
        p = profile_dir / "bad.json"
        p.write_text("{not json", encoding="utf-8")
        with pytest.raises(ProfileLoadError, match="cannot read/parse"):
            load_profile(p)

    def test_non_object_top_level_raises(self, profile_dir: Path):
        p = profile_dir / "list.json"
        p.write_text("[1,2,3]", encoding="utf-8")
        with pytest.raises(ProfileLoadError, match="JSON object"):
            load_profile(p)

    def test_missing_table_keys_raises_with_names(self, profile_dir: Path):
        p = write_profile(profile_dir, "notprofile.json", {"source": "x", "columns": []})
        with pytest.raises(ProfileLoadError, match="malformed_row_count"):
            load_profile(p)

    def test_missing_column_keys_raises(self, profile_dir: Path):
        data = make_profile_dict()
        del data["columns"][1]["null_pct"]
        p = write_profile(profile_dir, "badcol.json", data)
        with pytest.raises(ProfileLoadError, match="column #1"):
            load_profile(p)

    def test_column_defaults_for_optional_keys(self, profile_dir: Path):
        col = make_column_dict("plain")
        del col["distinct_overflow"]
        del col["is_candidate_key"]
        data = make_profile_dict(columns=[col], column_count=1)
        p = write_profile(profile_dir, "opt.json", data)
        summary = load_profile(p)
        assert summary.columns[0].distinct_overflow is False
        assert summary.columns[0].is_candidate_key is False


class TestLoadProfiles:
    def test_loads_all(self, profile_dir: Path):
        write_profile(profile_dir, "a.json", make_profile_dict(source="a.csv"))
        write_profile(profile_dir, "b.json", make_profile_dict(source="b.csv"))
        summaries = load_profiles([profile_dir])
        assert [s.source for s in summaries] == ["a.csv", "b.csv"]

    def test_first_bad_file_fails_fast(self, profile_dir: Path):
        (profile_dir / "a.json").write_text("nope", encoding="utf-8")
        write_profile(profile_dir, "b.json", make_profile_dict())
        with pytest.raises(ProfileLoadError):
            load_profiles([profile_dir])
