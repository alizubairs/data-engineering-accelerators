"""Stdlib-only CREATE TABLE DDL parser.

Handles standard ANSI/Snowflake/Oracle-flavoured DDL:

    CREATE TABLE [schema.]table_name (
        col1 TYPE [NOT NULL] [,...],
        col2 TYPE(precision) [NOT NULL],
        CONSTRAINT ... / PRIMARY KEY (...) / FOREIGN KEY (...)  -- ignored
    );

Not a full SQL grammar: table/constraint-level clauses (PRIMARY KEY, FOREIGN
KEY, CONSTRAINT, UNIQUE, CHECK) are detected by leading keyword and skipped
rather than parsed as columns. Nested parens (e.g. NUMBER(10,2)) are handled
via paren-depth tracking so type precision/scale is preserved.
"""
from __future__ import annotations

import re
from pathlib import Path

from .models import ColumnDef, TableSchema

_CREATE_TABLE_RE = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    r"(?P<name>[\w.\"]+)",
    re.IGNORECASE,
)

_TABLE_LEVEL_KEYWORDS = (
    "PRIMARY", "FOREIGN", "CONSTRAINT", "UNIQUE", "CHECK", "KEY", "INDEX",
)

_COMMENT_LINE_RE = re.compile(r"--[^\n]*")
_COMMENT_BLOCK_RE = re.compile(r"/\*.*?\*/", re.DOTALL)


def _strip_comments(sql: str) -> str:
    sql = _COMMENT_BLOCK_RE.sub(" ", sql)
    sql = _COMMENT_LINE_RE.sub(" ", sql)
    return sql


def _find_matching_paren(text: str, open_idx: int) -> int:
    """Return the index of the ')' matching the '(' at open_idx."""
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return len(text) - 1


def _split_top_level(body: str) -> list[str]:
    """Split a column-definition block on top-level commas (paren-depth aware)."""
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for ch in body:
        if ch == "(":
            depth += 1
            current.append(ch)
        elif ch == ")":
            depth -= 1
            current.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    if current:
        parts.append("".join(current))
    return [p.strip() for p in parts if p.strip()]


def _parse_column(fragment: str) -> ColumnDef | None:
    first_word = fragment.split(None, 1)[0].strip('"').upper()
    if first_word in _TABLE_LEVEL_KEYWORDS:
        return None

    match = re.match(r'^"?(?P<name>[\w]+)"?\s+(?P<rest>.+)$', fragment, re.DOTALL)
    if not match:
        return None
    name = match.group("name")
    rest = match.group("rest").strip()

    type_match = re.match(r"^(?P<type>[A-Za-z_][\w]*(?:\s*\([^)]*\))?)", rest)
    raw_type = type_match.group("type").strip() if type_match else "UNKNOWN"
    raw_type = re.sub(r"\s+", "", raw_type)

    nullable = "NOT NULL" not in rest.upper()
    return ColumnDef(name=name, raw_type=raw_type, nullable=nullable)


def parse_ddl(sql: str) -> list[TableSchema]:
    """Parse all CREATE TABLE statements found in a SQL string."""
    text = _strip_comments(sql)
    tables: list[TableSchema] = []
    for m in _CREATE_TABLE_RE.finditer(text):
        table_name = m.group("name").strip('"')
        open_paren_idx = m.end("name")
        # locate the '(' right after the table name in the original text slice
        rel = text[open_paren_idx:].find("(")
        if rel == -1:
            continue
        abs_open = open_paren_idx + rel
        abs_close = _find_matching_paren(text, abs_open)
        body = text[abs_open + 1:abs_close]

        columns = []
        for fragment in _split_top_level(body):
            col = _parse_column(fragment)
            if col:
                columns.append(col)
        if columns:
            tables.append(TableSchema(table_name=table_name, columns=columns))
    return tables


def parse_file(path: Path | str) -> list[TableSchema]:
    text = Path(path).read_text(encoding="utf-8")
    return parse_ddl(text)


def parse_single_table(path: Path | str, table_name: str | None = None) -> TableSchema:
    """Parse a DDL file expected to contain exactly one table (or select by name)."""
    tables = parse_file(path)
    if not tables:
        raise ValueError(f"No CREATE TABLE statement found in {path}")
    if table_name:
        for t in tables:
            if t.table_name.lower().endswith(table_name.lower()):
                return t
        raise ValueError(f"Table '{table_name}' not found in {path}")
    if len(tables) > 1:
        names = ", ".join(t.table_name for t in tables)
        raise ValueError(
            f"{path} contains multiple tables ({names}); specify which table to use."
        )
    return tables[0]
