"""Paren/quote-aware lexing helpers shared by the parser.

The core trick: mask the contents of quoted literals with a filler character
of the *same length*, so that keyword search and parenthesis-depth tracking
never get confused by text inside string/identifier literals -- while the
original text (same indices) is still used for anything we extract and show
to the user.
"""
from __future__ import annotations

import re


def strip_comments(text: str) -> str:
    """Blank out `--` line comments and `/* */` block comments.

    Replaces comment characters with spaces (newlines preserved) so that
    character offsets are unchanged -- callers can keep slicing the original
    text using positions found in the stripped text.
    """
    text = re.sub(r"--[^\n]*", lambda m: " " * len(m.group(0)), text)

    def _blank_block(m: re.Match) -> str:
        return "".join(c if c == "\n" else " " for c in m.group(0))

    return re.sub(r"/\*.*?\*/", _blank_block, text, flags=re.DOTALL)


def mask(text: str) -> str:
    """Replace the *contents* of '...' and "..." literals with 'x'.

    Quote characters themselves are preserved so masked text has identical
    length and structure to the original -- only what's inside is hidden
    from keyword/paren scanning.
    """
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
            i += 1
            while i < n and text[i] != quote:
                out.append(text[i] if text[i] == "\n" else "x")
                i += 1
            if i < n:
                out.append(text[i])
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def compute_depths(text: str) -> list[int]:
    """Parenthesis depth *before* each character index (len(text)+1 entries)."""
    depths = [0] * (len(text) + 1)
    depth = 0
    for i, ch in enumerate(text):
        depths[i] = depth
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
    depths[len(text)] = depth
    return depths


def split_top_level(masked: str, original: str, sep_pattern: str) -> list[str]:
    """Split `original` on occurrences of `sep_pattern` that sit at paren depth 0.

    `masked` and `original` must be the same length (as produced by `mask`).
    """
    depths = compute_depths(masked)
    parts: list[str] = []
    last = 0
    for m in re.finditer(sep_pattern, masked, re.IGNORECASE):
        pos = m.start()
        if depths[pos] == 0:
            parts.append(original[last:pos])
            last = m.end()
    parts.append(original[last:])
    return [p.strip() for p in parts if p.strip()]


def find_top_level(pattern: str, masked: str, start: int = 0) -> list[re.Match]:
    """All regex matches of `pattern` in `masked` (from index `start`) at paren depth 0.

    Match positions are relative to the full `masked` string, not to `start`.
    """
    depths = compute_depths(masked)
    compiled = re.compile(pattern, re.IGNORECASE)
    return [m for m in compiled.finditer(masked, start) if depths[m.start()] == 0]
