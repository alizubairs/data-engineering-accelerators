from data_profiler.genai import narrate, template_narrative
from data_profiler.profiler import profile_rows


def make_profile():
    return profile_rows(
        ["id", "email"],
        [["1", "a@x.com"], ["2", ""], ["3", "c@x.com"]],
        source="t.csv",
    )


class TestTemplateNarrative:
    def test_mentions_rows_and_columns(self):
        text = template_narrative(make_profile())
        assert "3 rows" in text and "2 columns" in text

    def test_mentions_worst_null_column(self):
        assert "`email`" in template_narrative(make_profile())

    def test_mentions_candidate_key(self):
        assert "`id`" in template_narrative(make_profile())

    def test_flags_empty_columns(self):
        p = profile_rows(["x"], [[""], [""]])
        assert "entirely empty" in template_narrative(p)

    def test_flags_malformed_rows(self):
        p = profile_rows(["a", "b"], [["1"]])
        assert "malformed" in template_narrative(p)


class TestNarrateDegradation:
    def test_without_ai_flag_uses_template(self):
        p = make_profile()
        assert narrate(p, use_ai=False) == template_narrative(p)

    def test_ai_flag_without_key_falls_back(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        p = make_profile()
        assert narrate(p, use_ai=True) == template_narrative(p)

    def test_ai_error_falls_back(self, monkeypatch):
        # key present but anthropic import/call will fail in test env → graceful fallback
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
        p = make_profile()
        assert narrate(p, use_ai=True) == template_narrative(p)
