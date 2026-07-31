"""Value- and column-level type inference (pure functions, stdlib only)."""
from __future__ import annotations

from datetime import datetime

DEFAULT_NULL_TOKENS = frozenset({"", "null", "NULL", "Null", "N/A", "n/a", "NA", "None", "none"})

_BOOL_TOKENS = frozenset({"true", "false", "t", "f", "yes", "no", "y", "n", "0", "1"})
# 0/1 are deliberately classified as int first; bool wins only for textual tokens.
_TEXT_BOOL_TOKENS = frozenset({"true", "false", "t", "f", "yes", "no", "y", "n"})

_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%d-%b-%Y", "%Y%m%d")
_DATETIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%f",
)

# Widening lattice: which observed pairs reconcile to what.
_WIDEN = {
    frozenset({"int", "float"}): "float",
    frozenset({"int", "bool"}): "int",
    frozenset({"date", "datetime"}): "datetime",
}


def is_null(value: str, null_tokens: frozenset[str] = DEFAULT_NULL_TOKENS) -> bool:
    return value.strip() in null_tokens


def infer_value_type(value: str) -> str:
    """Classify a single non-null raw string value."""
    v = value.strip()
    if not v:
        return "empty"
    low = v.lower()
    if low in _TEXT_BOOL_TOKENS:
        return "bool"
    # int (allow sign, disallow leading zeros ambiguity — keep simple: pure digits)
    try:
        int(v)
        # values like "007" are usually codes, not numbers
        if len(v) > 1 and v.lstrip("+-").startswith("0"):
            return "string"
        return "int"
    except ValueError:
        pass
    try:
        float(v)
        return "float"
    except ValueError:
        pass
    for fmt in _DATETIME_FORMATS:
        try:
            datetime.strptime(v, fmt)
            return "datetime"
        except ValueError:
            continue
    for fmt in _DATE_FORMATS:
        try:
            datetime.strptime(v, fmt)
            return "date"
        except ValueError:
            continue
    return "string"


def reconcile(observed: set[str]) -> str:
    """Reduce the set of observed value types to a single column type."""
    observed = {t for t in observed if t != "empty"}
    if not observed:
        return "empty"
    if len(observed) == 1:
        return next(iter(observed))
    key = frozenset(observed)
    if key in _WIDEN:
        return _WIDEN[key]
    # any 3-way or unknown mix degrades to string
    return "string"


def parse_numeric(value: str) -> float | None:
    try:
        return float(value.strip())
    except (ValueError, AttributeError):
        return None
