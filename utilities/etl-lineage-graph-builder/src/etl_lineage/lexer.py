"""Offset-preserving SQL lexing helpers.

Comments are blanked and literal contents masked with same-length filler so
keyword/paren scanning is never confused by quoted text, while indices into
the original text remain valid.
"""
from __future__ import annotations

import re


def strip_comments(text: str) -> str:
    """Blank `--` line comments and `/* */` block comments (newlines kept)."""
    text = re.sub(r"--[^\n]*", lambda m: " " * len(m.group(0)), text)

    def _blank_block(m: re.Match) -> str:
        return "".join(c if c == "\n" else " " for c in m.group(0))

    return re.sub(r"/\*.*?\*/", _blank_block, text, flags=re.DOTALL)


def mask_literals(text: str) -> str:
    """Replace the contents of '...' and "..." literals with 'x' (same length)."""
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
    """Parenthesis depth before each character index (len(text)+1 entries)."""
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


def split_statements(text: str) -> list[str]:
    """Split SQL text into statements on top-level semicolons.

    Input should already be comment-stripped; masking is applied internally so
    semicolons inside literals do not split.
    """
    masked = mask_literals(text)
    depths = compute_depths(masked)
    parts: list[str] = []
    last = 0
    for i, ch in enumerate(masked):
        if ch == ";" and depths[i] == 0:
            parts.append(text[last:i])
            last = i + 1
    parts.append(text[last:])
    return [p.strip() for p in parts if p.strip()]
