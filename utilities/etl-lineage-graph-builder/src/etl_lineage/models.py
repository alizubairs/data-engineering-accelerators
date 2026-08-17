"""Domain models for the lineage graph."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class LineageEdge:
    """A single `target depends on source` fact extracted from one statement."""

    target: str
    source: str
    statement_type: str  # CTAS | VIEW | INSERT | MERGE
    file: str  # relative path of the SQL file the edge came from

    def key(self) -> tuple[str, str]:
        return (self.source.lower(), self.target.lower())


@dataclass
class Node:
    """A table/view in the estate."""

    name: str  # canonical (first-seen) spelling
    kind: str  # source | transform | sink | isolated
    written_by: list[str] = field(default_factory=list)  # files that write it
    read_by: list[str] = field(default_factory=list)  # files that read it


@dataclass
class ImpactResult:
    """Upstream/downstream closure of one table."""

    table: str
    upstream: list[str]  # everything the table depends on (transitively)
    downstream: list[str]  # everything that depends on the table (transitively)
