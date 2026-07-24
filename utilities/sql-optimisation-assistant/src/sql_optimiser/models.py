"""Domain models for the SQL Optimisation Assistant."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Severity(str, Enum):
    """Finding severity, ordered for CI gating."""

    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

    @property
    def rank(self) -> int:
        return {"INFO": 0, "WARNING": 1, "CRITICAL": 2}[self.value]


@dataclass(frozen=True)
class Finding:
    """A single rule violation located in a SQL source."""

    rule_id: str
    rule_name: str
    severity: Severity
    line: int
    snippet: str
    explanation: str
    suggestion: str
    source: str = "<stdin>"


@dataclass
class AnalysisResult:
    """Aggregated result for one SQL source."""

    source: str
    findings: list[Finding] = field(default_factory=list)
    statements_analysed: int = 0

    @property
    def score(self) -> int:
        """Quality score 0-100. Deductions weighted by severity."""
        deduction = sum(
            {Severity.INFO: 2, Severity.WARNING: 5, Severity.CRITICAL: 15}[f.severity]
            for f in self.findings
        )
        return max(0, 100 - deduction)

    def max_severity(self) -> Severity | None:
        if not self.findings:
            return None
        return max((f.severity for f in self.findings), key=lambda s: s.rank)
