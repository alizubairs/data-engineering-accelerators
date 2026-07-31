"""JSON-configurable data quality checks evaluated against a TableProfile.

Config schema (all keys optional):

{
  "table": {"min_rows": 1, "max_rows": 1000000, "max_malformed_rows": 0},
  "columns": {
    "customer_id": {"not_null": true, "unique": true, "expected_type": "int"},
    "email":       {"max_null_pct": 5.0, "min_distinct": 10},
    "status":      {"allowed_values": ["ACTIVE", "CLOSED"]}
  },
  "require_columns": ["customer_id", "email"]
}
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import ColumnProfile, TableProfile

KNOWN_TABLE_RULES = {"min_rows", "max_rows", "max_malformed_rows"}
KNOWN_COLUMN_RULES = {
    "not_null", "unique", "expected_type", "max_null_pct", "min_distinct", "max_distinct", "allowed_values",
}


@dataclass
class Violation:
    scope: str  # "table" or column name
    rule: str
    expected: Any
    actual: Any

    def __str__(self) -> str:
        return f"[{self.scope}] {self.rule}: expected {self.expected}, got {self.actual}"

    def to_dict(self) -> dict[str, Any]:
        return {"scope": self.scope, "rule": self.rule, "expected": self.expected, "actual": self.actual}


def load_config(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    with path.open(encoding="utf-8") as fh:
        config = json.load(fh)
    if not isinstance(config, dict):
        raise ValueError("Checks config must be a JSON object")
    _validate_config(config)
    return config


def _validate_config(config: dict[str, Any]) -> None:
    unknown_table = set(config.get("table", {})) - KNOWN_TABLE_RULES
    if unknown_table:
        raise ValueError(f"Unknown table rule(s): {sorted(unknown_table)}")
    for col, rules in config.get("columns", {}).items():
        unknown = set(rules) - KNOWN_COLUMN_RULES
        if unknown:
            raise ValueError(f"Unknown rule(s) for column '{col}': {sorted(unknown)}")


def evaluate(profile: TableProfile, config: dict[str, Any]) -> list[Violation]:
    violations: list[Violation] = []
    table_rules = config.get("table", {})

    if "min_rows" in table_rules and profile.row_count < table_rules["min_rows"]:
        violations.append(Violation("table", "min_rows", table_rules["min_rows"], profile.row_count))
    if "max_rows" in table_rules and profile.row_count > table_rules["max_rows"]:
        violations.append(Violation("table", "max_rows", table_rules["max_rows"], profile.row_count))
    if "max_malformed_rows" in table_rules and profile.malformed_row_count > table_rules["max_malformed_rows"]:
        violations.append(
            Violation("table", "max_malformed_rows", table_rules["max_malformed_rows"], profile.malformed_row_count)
        )

    present = {c.name for c in profile.columns}
    for required in config.get("require_columns", []):
        if required not in present:
            violations.append(Violation("table", "require_columns", required, "missing"))

    for col_name, rules in config.get("columns", {}).items():
        col = profile.column(col_name)
        if col is None:
            violations.append(Violation(col_name, "column_exists", "present", "missing"))
            continue
        violations.extend(_evaluate_column(col, rules))
    return violations


def _evaluate_column(col: ColumnProfile, rules: dict[str, Any]) -> list[Violation]:
    out: list[Violation] = []
    if rules.get("not_null") and col.null_count > 0:
        out.append(Violation(col.name, "not_null", "0 nulls", f"{col.null_count} nulls"))
    if rules.get("unique") and not col.is_candidate_key:
        actual = "distinct tracking overflowed" if col.distinct_overflow else (
            f"{col.distinct_count} distinct of {col.total_count} rows ({col.null_count} nulls)"
        )
        out.append(Violation(col.name, "unique", "fully unique, no nulls", actual))
    if "expected_type" in rules and col.inferred_type != rules["expected_type"]:
        out.append(Violation(col.name, "expected_type", rules["expected_type"], col.inferred_type))
    if "max_null_pct" in rules and col.null_pct > rules["max_null_pct"]:
        out.append(Violation(col.name, "max_null_pct", f"<= {rules['max_null_pct']}%", f"{col.null_pct}%"))
    if "min_distinct" in rules and col.distinct_count < rules["min_distinct"]:
        out.append(Violation(col.name, "min_distinct", f">= {rules['min_distinct']}", col.distinct_count))
    if "max_distinct" in rules and col.distinct_count > rules["max_distinct"]:
        out.append(Violation(col.name, "max_distinct", f"<= {rules['max_distinct']}", col.distinct_count))
    if "allowed_values" in rules:
        allowed = set(rules["allowed_values"])
        observed = {v for v, _ in col.top_values} | set(dict(col.top_values))
        # top_values may be truncated; use full frequency knowledge only via distinct check
        unexpected = sorted(observed - allowed)
        if col.distinct_count > len(allowed) or unexpected:
            out.append(
                Violation(
                    col.name, "allowed_values", sorted(allowed),
                    unexpected or f"{col.distinct_count} distinct values",
                )
            )
    return out
