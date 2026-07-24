"""Domain models for the ETL Pipeline Documentation Generator."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SourceTable:
    """A table referenced in FROM/JOIN, with its optional alias."""

    name: str
    alias: str | None = None

    @property
    def display(self) -> str:
        return f"{self.name} ({self.alias})" if self.alias else self.name


@dataclass(frozen=True)
class JoinClause:
    """A JOIN between the pipeline's running source set and another table."""

    join_type: str  # INNER, LEFT, RIGHT, FULL, CROSS
    table: SourceTable
    condition: str | None


@dataclass(frozen=True)
class ColumnMapping:
    """One target column and the source expression that populates it."""

    target_column: str
    expression: str


@dataclass
class Pipeline:
    """Parsed representation of a single ETL statement."""

    source_file: str
    statement_type: str  # CTAS, CREATE_VIEW, INSERT_SELECT, MERGE, UNKNOWN
    target: str
    sources: list[SourceTable] = field(default_factory=list)
    joins: list[JoinClause] = field(default_factory=list)
    column_mappings: list[ColumnMapping] = field(default_factory=list)
    filters: list[str] = field(default_factory=list)
    group_by: list[str] = field(default_factory=list)
    raw_sql: str = ""

    def to_dict(self) -> dict:
        return {
            "source_file": self.source_file,
            "statement_type": self.statement_type,
            "target": self.target,
            "sources": [{"name": s.name, "alias": s.alias} for s in self.sources],
            "joins": [
                {
                    "join_type": j.join_type,
                    "table": {"name": j.table.name, "alias": j.table.alias},
                    "condition": j.condition,
                }
                for j in self.joins
            ],
            "column_mappings": [
                {"target_column": c.target_column, "expression": c.expression}
                for c in self.column_mappings
            ],
            "filters": self.filters,
            "group_by": self.group_by,
        }

    def all_source_names(self) -> list[str]:
        names = [s.name for s in self.sources]
        names.extend(j.table.name for j in self.joins)
        seen: list[str] = []
        for n in names:
            if n not in seen:
                seen.append(n)
        return seen
