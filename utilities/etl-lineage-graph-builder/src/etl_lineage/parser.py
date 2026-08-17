"""Static extraction of lineage edges from SQL text.

Pure text analysis (no SQL executed). Supported writer statements:
CREATE TABLE ... AS SELECT (CTAS), CREATE [OR REPLACE] [MATERIALIZED] VIEW,
INSERT [OVERWRITE] INTO ... SELECT, and MERGE INTO ... USING.

Sources are collected from FROM / JOIN / MERGE-USING clauses at any nesting
depth (subqueries included). CTE names defined within the same statement are
excluded, as are `EXTRACT(... FROM ...)`-style function arguments.
"""
from __future__ import annotations

import fnmatch
import re
from pathlib import Path

from .lexer import compute_depths, mask_literals, split_statements, strip_comments
from .models import LineageEdge

_IDENT = r"[\w.\"$]+"

_CTAS_RE = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:TRANSIENT\s+)?(?:TEMP(?:ORARY)?\s+)?TABLE\s+"
    r"(?:IF\s+NOT\s+EXISTS\s+)?(" + _IDENT + r")\s*(?:\([^()]*\)\s*)?AS\b",
    re.IGNORECASE,
)
_VIEW_RE = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:MATERIALIZED\s+)?VIEW\s+"
    r"(?:IF\s+NOT\s+EXISTS\s+)?(" + _IDENT + r")\s*(?:\([^()]*\)\s*)?AS\b",
    re.IGNORECASE,
)
_INSERT_RE = re.compile(
    r"INSERT\s+(?:OVERWRITE\s+)?INTO\s+(" + _IDENT + r")",
    re.IGNORECASE,
)
_MERGE_RE = re.compile(
    r"MERGE\s+INTO\s+(" + _IDENT + r")",
    re.IGNORECASE,
)
_MERGE_USING_RE = re.compile(
    r"\bUSING\s+(" + _IDENT + r")",
    re.IGNORECASE,
)
_FROM_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+(" + _IDENT + r"(?:\s*,\s*" + _IDENT + r")*)",
    re.IGNORECASE,
)
_CTE_RE = re.compile(
    r"(?:\bWITH\b|,)\s*(\w+)\s*(?:\([^()]*\)\s*)?AS\s*\(",
    re.IGNORECASE,
)
_SELECT_RE = re.compile(r"\bSELECT\b", re.IGNORECASE)

# FROM inside these function calls is an argument separator, not a table ref.
_FUNC_SKIPLIST = {"extract", "substring", "trim", "position", "overlay"}
# Bare words after FROM that are never real tables.
_NOISE_SOURCES = {"dual", "values", "unnest", "lateral", "table"}


def clean_ident(name: str) -> str:
    return name.strip().strip('"')


def _enclosing_open_parens(masked: str) -> list[int]:
    """For each char index, the index of the innermost enclosing '(' (-1 at depth 0)."""
    result = [-1] * (len(masked) + 1)
    stack: list[int] = []
    for i, ch in enumerate(masked):
        result[i] = stack[-1] if stack else -1
        if ch == "(":
            stack.append(i)
        elif ch == ")" and stack:
            stack.pop()
    result[len(masked)] = stack[-1] if stack else -1
    return result


def _word_before(masked: str, pos: int) -> str:
    """The identifier word immediately before index `pos` (skipping whitespace)."""
    i = pos - 1
    while i >= 0 and masked[i].isspace():
        i -= 1
    end = i + 1
    while i >= 0 and (masked[i].isalnum() or masked[i] == "_"):
        i -= 1
    return masked[i + 1 : end].lower()


def _cte_names(masked: str) -> set[str]:
    depths = compute_depths(masked)
    names: set[str] = set()
    for m in _CTE_RE.finditer(masked):
        if depths[m.start()] == 0:
            names.add(m.group(1).lower())
    return names


def _collect_sources(masked: str, original: str) -> set[str]:
    """All table identifiers read by this statement (any depth), raw spelling."""
    enclosing = _enclosing_open_parens(masked)
    ctes = _cte_names(masked)
    sources: set[str] = set()

    for m in _FROM_RE.finditer(masked):
        keyword = m.group(0).split(None, 1)[0].lower()
        if keyword == "from":
            # Skip DELETE FROM (a write, not a read) and function-arg FROM.
            if _word_before(masked, m.start()) == "delete":
                continue
            paren = enclosing[m.start()]
            if paren != -1 and _word_before(masked, paren) in _FUNC_SKIPLIST:
                continue
        for raw in re.split(r"\s*,\s*", original[m.start(1) : m.end(1)]):
            ident = clean_ident(raw)
            if not ident or ident.lower() in ctes or ident.lower() in _NOISE_SOURCES:
                continue
            sources.add(ident)
    return sources


def _detect_writer(masked: str) -> tuple[str, re.Match] | None:
    for stmt_type, regex in (
        ("MERGE", _MERGE_RE),
        ("CTAS", _CTAS_RE),
        ("VIEW", _VIEW_RE),
        ("INSERT", _INSERT_RE),
    ):
        m = regex.search(masked)
        if m:
            return stmt_type, m
    return None


def parse_sql(text: str, file: str) -> tuple[list[LineageEdge], list[str]]:
    """Extract lineage edges from one SQL script. Returns (edges, warnings)."""
    edges: list[LineageEdge] = []
    warnings: list[str] = []
    stripped = strip_comments(text)

    for stmt in split_statements(stripped):
        masked = mask_literals(stmt)
        found = _detect_writer(masked)
        if not found:
            continue
        stmt_type, m = found
        target = clean_ident(stmt[m.start(1) : m.end(1)])

        if stmt_type == "INSERT" and not _SELECT_RE.search(masked):
            continue  # INSERT ... VALUES has no lineage

        sources = _collect_sources(masked, stmt)
        if stmt_type == "MERGE":
            um = _MERGE_USING_RE.search(masked)
            if um:
                ident = clean_ident(stmt[um.start(1) : um.end(1)])
                if ident.lower() not in _cte_names(masked):
                    sources.add(ident)
        for src in sorted(sources):
            if src.lower() == target.lower():
                warnings.append(f"{file}: self-reference on {target} ({stmt_type}) — edge skipped")
                continue
            edges.append(LineageEdge(target=target, source=src, statement_type=stmt_type, file=file))
        if not sources:
            warnings.append(f"{file}: {stmt_type} into {target} has no detectable sources")
    return edges, warnings


def discover_files(root: Path, exclude: list[str] | None = None) -> list[Path]:
    """All *.sql files under root (recursive), minus exclude glob matches."""
    exclude = exclude or []
    files = []
    for p in sorted(root.rglob("*.sql")):
        rel = p.relative_to(root).as_posix()
        if any(fnmatch.fnmatch(rel, pat) for pat in exclude):
            continue
        files.append(p)
    return files


def scan_directory(
    root: Path, exclude: list[str] | None = None
) -> tuple[list[LineageEdge], list[str], int]:
    """Parse every SQL file under root. Returns (edges, warnings, files_scanned)."""
    edges: list[LineageEdge] = []
    warnings: list[str] = []
    files = discover_files(root, exclude)
    for path in files:
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:  # pragma: no cover - filesystem race
            warnings.append(f"{rel}: unreadable ({exc})")
            continue
        file_edges, file_warnings = parse_sql(text, rel)
        edges.extend(file_edges)
        warnings.extend(file_warnings)
    return edges, warnings, len(files)
