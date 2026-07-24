"""Rule engine: configurable, regex-based SQL anti-pattern rules.

Rules are deliberately dialect-tolerant (Snowflake / Oracle / ANSI) and run
fully offline. Each rule is data, not code, so teams can tune severity or
disable rules via config without touching the engine.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from .models import Finding, Severity

_COMMENT_RE = re.compile(r"(--[^\n]*|/\*.*?\*/)", re.DOTALL)
_STRING_RE = re.compile(r"'(?:[^']|'')*'")


@dataclass(frozen=True)
class Rule:
    rule_id: str
    name: str
    severity: Severity
    pattern: str
    explanation: str
    suggestion: str
    flags: int = re.IGNORECASE

    def compiled(self) -> re.Pattern[str]:
        return re.compile(self.pattern, self.flags)


DEFAULT_RULES: tuple[Rule, ...] = (
    Rule(
        "SQL001", "select-star", Severity.WARNING,
        r"\bSELECT\s+\*",
        "SELECT * retrieves unnecessary columns, inflates scan/IO cost and breaks when schemas evolve.",
        "List only the columns you need; in Snowflake use SELECT * EXCLUDE(...) if breadth is intentional.",
    ),
    Rule(
        "SQL002", "function-on-filter-column", Severity.CRITICAL,
        r"\bWHERE\s+(?:UPPER|LOWER|TRIM|SUBSTR|SUBSTRING|TO_CHAR|TO_DATE|CAST|COALESCE|NVL|DATE|YEAR|MONTH)\s*\(",
        "Applying a function to a filtered column makes the predicate non-sargable: indexes/pruning cannot be used.",
        "Move the function to the literal side, or persist a computed/derived column and filter on it.",
    ),
    Rule(
        "SQL003", "not-in-subquery", Severity.WARNING,
        r"\bNOT\s+IN\s*\(\s*SELECT\b",
        "NOT IN with a subquery returns no rows if the subquery yields any NULL, and often forces a poor plan.",
        "Rewrite as NOT EXISTS or a LEFT JOIN ... IS NULL anti-join.",
    ),
    Rule(
        "SQL004", "implicit-cross-join", Severity.CRITICAL,
        r"\bFROM\s+\w+(?:\.\w+)*\s+(?:AS\s+)?\w+\s*,\s*\w+",
        "Comma-separated FROM items create implicit joins; a missed predicate silently becomes a cartesian product.",
        "Use explicit INNER/LEFT JOIN ... ON syntax.",
    ),
    Rule(
        "SQL005", "distinct-band-aid", Severity.INFO,
        r"\bSELECT\s+DISTINCT\b",
        "DISTINCT is frequently a band-aid over a fan-out caused by an incorrect join.",
        "Verify join keys produce the expected grain before de-duplicating; use GROUP BY intentionally.",
    ),
    Rule(
        "SQL006", "leading-wildcard-like", Severity.WARNING,
        r"\bLIKE\s+'%",
        "A leading wildcard defeats index range scans and partition pruning — full scan guaranteed.",
        "Avoid leading %, use a search-optimised structure (e.g. Snowflake SEARCH OPTIMIZATION) or reverse-key techniques.",
    ),
    Rule(
        "SQL007", "union-instead-of-union-all", Severity.WARNING,
        r"\bUNION\b(?!\s+ALL)",
        "UNION de-duplicates with an expensive sort; most ETL flows want UNION ALL.",
        "Use UNION ALL unless duplicate elimination is a genuine requirement.",
    ),
    Rule(
        "SQL008", "order-by-in-subquery", Severity.INFO,
        r"\(\s*SELECT[^()]*\bORDER\s+BY\b",
        "ORDER BY inside a subquery/CTE is discarded by the optimiser (unless paired with LIMIT) and wastes compute.",
        "Order only in the outermost query.",
    ),
    Rule(
        "SQL009", "delete-without-where", Severity.CRITICAL,
        r"\bDELETE\s+FROM\s+\w+(?:\.\w+)*\s*(?:;|$)",
        "DELETE without WHERE removes every row.",
        "Add a WHERE clause, or use TRUNCATE deliberately with a change-control record.",
        flags=re.IGNORECASE | re.MULTILINE,
    ),
    Rule(
        "SQL010", "update-without-where", Severity.CRITICAL,
        r"\bUPDATE\s+\w+(?:\.\w+)*\s+SET\s+(?:(?!\bWHERE\b)[\s\S])*?(?:;|$)",
        "UPDATE without WHERE rewrites every row.",
        "Add a WHERE clause scoping the update.",
        flags=re.IGNORECASE,
    ),
    Rule(
        "SQL011", "scalar-udf-in-select", Severity.INFO,
        r"\bSELECT\b[^;]*\b\w+\.\w+\s*\(\s*\w+",
        "Row-by-row scalar UDF calls in SELECT lists serialise execution on most engines.",
        "Prefer set-based expressions or inline the logic; in Snowflake consider a memoizable SQL UDF.",
    ),
    Rule(
        "SQL012", "between-on-timestamp", Severity.INFO,
        r"\bBETWEEN\s+'[^']*\d{4}-\d{2}-\d{2}[^']*'\s+AND\s+'[^']*\d{4}-\d{2}-\d{2}",
        "BETWEEN on date/timestamp literals is inclusive on both ends — a classic off-by-one at day boundaries.",
        "Use >= start AND < next_period for half-open ranges.",
    ),
)


def strip_noise(sql: str) -> str:
    """Blank out comments and string literal contents (preserving line structure).

    ``%`` and ``_`` are kept inside literals: they are LIKE-pattern
    metacharacters needed by wildcard rules, and cannot form keywords.
    """

    def _blank_comment(match: re.Match[str]) -> str:
        return re.sub(r"[^\n]", " ", match.group(0))

    def _blank_literal(match: re.Match[str]) -> str:
        inner = match.group(0)[1:-1]
        return "'" + re.sub(r"[^\n%_]", " ", inner) + "'"

    return _STRING_RE.sub(_blank_literal, _COMMENT_RE.sub(_blank_comment, sql))


class RuleEngine:
    """Evaluates a rule set against SQL text."""

    def __init__(self, rules: Iterable[Rule] | None = None,
                 disabled: set[str] | None = None) -> None:
        disabled = disabled or set()
        self.rules = [r for r in (rules or DEFAULT_RULES) if r.rule_id not in disabled]

    def evaluate(self, sql: str, source: str = "<stdin>") -> list[Finding]:
        cleaned = strip_noise(sql)
        findings: list[Finding] = []
        for rule in self.rules:
            for match in rule.compiled().finditer(cleaned):
                line = cleaned.count("\n", 0, match.start()) + 1
                raw_line = sql.splitlines()[line - 1].strip() if sql.splitlines() else ""
                findings.append(Finding(
                    rule_id=rule.rule_id,
                    rule_name=rule.name,
                    severity=rule.severity,
                    line=line,
                    snippet=raw_line[:120],
                    explanation=rule.explanation,
                    suggestion=rule.suggestion,
                    source=source,
                ))
        findings.sort(key=lambda f: (f.line, f.rule_id))
        return findings
