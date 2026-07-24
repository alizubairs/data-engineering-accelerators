"""Analyzer: orchestrates rule evaluation over files or raw SQL text."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .models import AnalysisResult, Severity
from .rules import Rule, RuleEngine, DEFAULT_RULES


def load_config(path: Path | None) -> dict:
    """Load optional JSON config: {"disabled_rules": [...], "severity_overrides": {id: sev}}."""
    if path is None or not Path(path).exists():
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_engine(config: dict | None = None) -> RuleEngine:
    config = config or {}
    overrides = {k: Severity(v) for k, v in config.get("severity_overrides", {}).items()}
    rules = [
        Rule(r.rule_id, r.name, overrides.get(r.rule_id, r.severity),
             r.pattern, r.explanation, r.suggestion, r.flags)
        for r in DEFAULT_RULES
    ]
    return RuleEngine(rules, disabled=set(config.get("disabled_rules", [])))


class Analyzer:
    def __init__(self, engine: RuleEngine | None = None) -> None:
        self.engine = engine or RuleEngine()

    def analyse_text(self, sql: str, source: str = "<stdin>") -> AnalysisResult:
        result = AnalysisResult(source=source)
        result.findings = self.engine.evaluate(sql, source)
        result.statements_analysed = max(1, sql.count(";"))
        return result

    def analyse_file(self, path: Path) -> AnalysisResult:
        return self.analyse_text(Path(path).read_text(encoding="utf-8"), source=str(path))

    def analyse_paths(self, paths: Iterable[Path]) -> list[AnalysisResult]:
        results: list[AnalysisResult] = []
        for p in paths:
            p = Path(p)
            if p.is_dir():
                results.extend(self.analyse_file(f) for f in sorted(p.rglob("*.sql")))
            else:
                results.append(self.analyse_file(p))
        return results
