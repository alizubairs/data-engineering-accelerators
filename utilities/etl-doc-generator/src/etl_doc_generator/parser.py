"""Static parser: turns ETL SQL statements into `Pipeline` models.

Supports CREATE TABLE ... AS SELECT (CTAS), CREATE [OR REPLACE] VIEW ... AS
SELECT, INSERT INTO ... SELECT, and a single-block MERGE INTO ... USING ...
ON ... WHEN MATCHED/NOT MATCHED. No SQL is executed -- this is pure text
analysis, safe to run in CI on any codebase.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from .lexer import find_top_level, mask, split_top_level, strip_comments
from .models import ColumnMapping, JoinClause, Pipeline, SourceTable

_JOIN_PATTERN = (
    r"\b(INNER\s+JOIN|LEFT\s+(?:OUTER\s+)?JOIN|RIGHT\s+(?:OUTER\s+)?JOIN|"
    r"FULL\s+(?:OUTER\s+)?JOIN|CROSS\s+JOIN|JOIN)\b"
)
_CLAUSE_KEYWORDS = [
    ("FROM", r"\bFROM\b"),
    ("WHERE", r"\bWHERE\b"),
    ("GROUP BY", r"\bGROUP\s+BY\b"),
    ("HAVING", r"\bHAVING\b"),
    ("ORDER BY", r"\bORDER\s+BY\b"),
    ("UNION", r"\bUNION(?:\s+ALL)?\b"),
]

_CTAS_RE = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:TEMP(?:ORARY)?\s+)?TABLE\s+"
    r"(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"\[\]]+)\s*(?:\([^()]*\)\s*)?AS\s+(SELECT\b)",
    re.IGNORECASE,
)
_VIEW_RE = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:MATERIALIZED\s+)?VIEW\s+"
    r"(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"\[\]]+)\s+AS\s+(SELECT\b)",
    re.IGNORECASE,
)
_INSERT_RE = re.compile(
    r"INSERT\s+(?:OVERWRITE\s+)?INTO\s+([\w.\"\[\]]+)\s*(?:\([^()]*\)\s*)?(SELECT\b)",
    re.IGNORECASE,
)
_MERGE_RE = re.compile(
    r"MERGE\s+INTO\s+([\w.\"\[\]]+)(?:\s+(?:AS\s+)?(\w+))?\s+"
    r"USING\s+([\w.\"\[\]]+)(?:\s+(?:AS\s+)?(\w+))?\s+"
    r"ON\s+(.*?)(?=\bWHEN\b|\Z)",
    re.IGNORECASE | re.DOTALL,
)
_MERGE_UPDATE_RE = re.compile(
    r"WHEN\s+MATCHED.*?UPDATE\s+SET\s+(.*?)(?=\bWHEN\b|\Z)", re.IGNORECASE | re.DOTALL
)
_MERGE_INSERT_RE = re.compile(
    r"WHEN\s+NOT\s+MATCHED.*?INSERT\s*\(([^()]*)\)\s*VALUES\s*\(([^()]*)\)",
    re.IGNORECASE | re.DOTALL,
)


def _clean_ident(name: str) -> str:
    return name.strip().strip('"').strip("[").strip("]")


def _parse_table_ref(text: str) -> SourceTable:
    """Parse "schema.table alias" or "schema.table AS alias" or bare "schema.table"."""
    text = text.strip()
    m = re.match(r"^([\w.\"\[\]]+)(?:\s+(?:AS\s+)?([\w]+))?$", text, re.IGNORECASE)
    if not m:
        return SourceTable(name=_clean_ident(text))
    name = _clean_ident(m.group(1))
    alias = m.group(2)
    if alias and alias.upper() in {"ON"}:
        alias = None
    return SourceTable(name=name, alias=alias)


def _parse_from_clause(masked_from: str, original_from: str) -> tuple[list[SourceTable], list[JoinClause]]:
    join_matches = find_top_level(_JOIN_PATTERN, masked_from)
    if not join_matches:
        primary_text = original_from
        joins: list[JoinClause] = []
    else:
        primary_text = original_from[: join_matches[0].start()]
        joins = []

    sources = [
        _parse_table_ref(part)
        for part in split_top_level(mask(primary_text), primary_text, r",")
    ]

    for i, jm in enumerate(join_matches):
        join_type = re.sub(r"\s+", " ", jm.group(1)).strip().upper()
        seg_start = jm.end()
        seg_end = join_matches[i + 1].start() if i + 1 < len(join_matches) else len(masked_from)
        segment_masked = masked_from[seg_start:seg_end]
        segment_original = original_from[seg_start:seg_end]

        on_matches = find_top_level(r"\bON\b", segment_masked)
        if on_matches:
            table_part = segment_original[: on_matches[0].start()]
            condition = segment_original[on_matches[0].end():].strip()
        else:
            table_part = segment_original
            condition = None

        table = _parse_table_ref(table_part)
        joins.append(JoinClause(join_type=join_type, table=table, condition=condition))

    return sources, joins


def _parse_column_mappings(masked_select: str, original_select: str) -> list[ColumnMapping]:
    columns = split_top_level(masked_select, original_select, r",")
    mappings: list[ColumnMapping] = []
    for idx, col in enumerate(columns, start=1):
        col = col.strip()
        if col in ("*",) or col.endswith(".*"):
            mappings.append(ColumnMapping(target_column=col, expression="(all columns)"))
            continue
        m = re.match(r"^(.*?)\bAS\b\s+([\w\"\[\]]+)\s*$", col, re.IGNORECASE | re.DOTALL)
        if m:
            expr, alias = m.group(1).strip(), _clean_ident(m.group(2))
            mappings.append(ColumnMapping(target_column=alias, expression=expr))
            continue
        # bare "expr alias" (no AS) -- only treat as alias if expr has no trailing operators
        m2 = re.match(r"^(.*\S)\s+([\w\"\[\]]+)\s*$", col, re.DOTALL)
        if m2 and re.match(r"^[\w.\"\[\]]+$", m2.group(1).strip()) is None and "(" in m2.group(1):
            mappings.append(ColumnMapping(target_column=_clean_ident(m2.group(2)), expression=m2.group(1).strip()))
            continue
        if re.match(r"^[\w.\"\[\]]+$", col):
            target = col.split(".")[-1]
            mappings.append(ColumnMapping(target_column=_clean_ident(target), expression=col))
        else:
            mappings.append(ColumnMapping(target_column=f"(unnamed_{idx})", expression=col))
    return mappings


def _clause_spans(masked_body: str) -> list[tuple[str, int, int]]:
    """Return [(keyword, content_start, content_end), ...] in appearance order, SELECT first."""
    found: list[tuple[int, int, str]] = [(0, 6, "SELECT")]  # body always starts with "SELECT"
    for keyword, pattern in _CLAUSE_KEYWORDS:
        matches = find_top_level(pattern, masked_body, start=6)
        if matches:
            m = matches[0]
            found.append((m.start(), m.end(), keyword))
    found.sort(key=lambda t: t[0])
    spans = []
    for i, (start, end, kw) in enumerate(found):
        content_end = found[i + 1][0] if i + 1 < len(found) else len(masked_body)
        spans.append((kw, end, content_end))
    return spans


def _parse_select_body(masked_body: str, original_body: str) -> dict:
    spans = _clause_spans(masked_body)
    content = {kw: (original_body[s:e], masked_body[s:e]) for kw, s, e in spans}

    column_mappings: list[ColumnMapping] = []
    sources: list[SourceTable] = []
    joins: list[JoinClause] = []
    filters: list[str] = []
    group_by: list[str] = []

    if "SELECT" in content:
        orig, msk = content["SELECT"]
        column_mappings = _parse_column_mappings(msk, orig)
    if "FROM" in content:
        orig, msk = content["FROM"]
        sources, joins = _parse_from_clause(msk, orig)
    if "WHERE" in content:
        orig, msk = content["WHERE"]
        filters = split_top_level(msk, orig, r"\bAND\b")
    if "GROUP BY" in content:
        orig, msk = content["GROUP BY"]
        group_by = split_top_level(msk, orig, r",")

    return {
        "column_mappings": column_mappings,
        "sources": sources,
        "joins": joins,
        "filters": filters,
        "group_by": group_by,
    }


def _parse_merge(masked_stmt: str, original_stmt: str, source_file: str) -> Pipeline | None:
    m = _MERGE_RE.search(masked_stmt)
    if not m:
        return None
    target = _clean_ident(original_stmt[m.start(1):m.end(1)])
    source_name = _clean_ident(original_stmt[m.start(3):m.end(3)])
    source_alias = m.group(4)
    condition = original_stmt[m.start(5):m.end(5)].strip()

    column_mappings: list[ColumnMapping] = []
    um = _MERGE_UPDATE_RE.search(masked_stmt)
    if um:
        set_orig = original_stmt[um.start(1):um.end(1)]
        set_masked = masked_stmt[um.start(1):um.end(1)]
        for pair in split_top_level(set_masked, set_orig, r","):
            if "=" in pair:
                col, expr = pair.split("=", 1)
                target_col = _clean_ident(col.strip().split(".")[-1])
                column_mappings.append(ColumnMapping(target_column=target_col, expression=expr.strip()))

    im = _MERGE_INSERT_RE.search(masked_stmt)
    if im:
        cols_orig = original_stmt[im.start(1):im.end(1)]
        cols_masked = masked_stmt[im.start(1):im.end(1)]
        vals_orig = original_stmt[im.start(2):im.end(2)]
        vals_masked = masked_stmt[im.start(2):im.end(2)]
        cols = split_top_level(cols_masked, cols_orig, r",")
        vals = split_top_level(vals_masked, vals_orig, r",")
        existing = {c.target_column for c in column_mappings}
        for col, val in zip(cols, vals):
            col_clean = _clean_ident(col)
            if col_clean not in existing:
                column_mappings.append(ColumnMapping(target_column=col_clean, expression=val.strip()))

    return Pipeline(
        source_file=source_file,
        statement_type="MERGE",
        target=target,
        sources=[SourceTable(name=source_name, alias=source_alias)],
        joins=[JoinClause(join_type="MERGE ON", table=SourceTable(name=source_name, alias=source_alias),
                           condition=condition)],
        column_mappings=column_mappings,
        raw_sql=original_stmt.strip(),
    )


def parse_statement(sql_stmt: str, source_file: str = "<stdin>") -> Pipeline | None:
    """Parse a single SQL statement into a Pipeline, or None if unrecognised."""
    stripped = strip_comments(sql_stmt)
    masked = mask(stripped)

    merge_pipeline = _parse_merge(masked, stripped, source_file)
    if merge_pipeline:
        merge_pipeline.raw_sql = sql_stmt.strip()
        return merge_pipeline

    for pattern, stype in ((_INSERT_RE, "INSERT_SELECT"), (_VIEW_RE, "CREATE_VIEW"), (_CTAS_RE, "CTAS")):
        m = pattern.search(masked)
        if m:
            target = _clean_ident(stripped[m.start(1):m.end(1)])
            body_start = m.start(2)  # start of "SELECT"
            masked_body = masked[body_start:]
            original_body = stripped[body_start:]
            parsed = _parse_select_body(masked_body, original_body)
            return Pipeline(
                source_file=source_file,
                statement_type=stype,
                target=target,
                sources=parsed["sources"],
                joins=parsed["joins"],
                column_mappings=parsed["column_mappings"],
                filters=parsed["filters"],
                group_by=parsed["group_by"],
                raw_sql=sql_stmt.strip(),
            )
    return None


def parse_text(sql_text: str, source_file: str = "<stdin>") -> list[Pipeline]:
    """Split `sql_text` into top-level statements and parse each one."""
    stripped = strip_comments(sql_text)
    masked = mask(stripped)
    statements = split_top_level(masked, sql_text, r";")
    pipelines = []
    for stmt in statements:
        if not stmt.strip():
            continue
        pipeline = parse_statement(stmt, source_file)
        if pipeline:
            pipelines.append(pipeline)
    return pipelines


def parse_file(path: Path) -> list[Pipeline]:
    return parse_text(Path(path).read_text(encoding="utf-8"), source_file=str(path))


def parse_paths(paths: Iterable[Path]) -> list[Pipeline]:
    pipelines: list[Pipeline] = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            for f in sorted(p.rglob("*.sql")):
                pipelines.extend(parse_file(f))
        else:
            pipelines.extend(parse_file(p))
    return pipelines
