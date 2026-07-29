"""Tests for the optional GenAI rationale layer — must degrade gracefully
with zero configuration and never make a network call in that path.
"""
from stm_generator.genai import enrich_with_rationale, genai_available
from stm_generator.models import MappingRow


def test_genai_unavailable_without_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert genai_available() is False


def test_enrich_without_ai_flag_returns_rows_unchanged():
    rows = [MappingRow("a", "INT", "a", "INT", "exact", 1.0, "matched", "original note")]
    result = enrich_with_rationale(rows, use_ai=False)
    assert result[0].note == "original note"


def test_enrich_with_ai_flag_but_no_api_key_degrades_gracefully(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    rows = [MappingRow("a", "VARCHAR(10)", "a", "NUMBER", "exact", 1.0, "type_mismatch", "template note")]
    result = enrich_with_rationale(rows, use_ai=True)
    # No API key -> no network call attempted, deterministic note kept.
    assert result[0].note == "template note"
