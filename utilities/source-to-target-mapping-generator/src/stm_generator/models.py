"""Data models shared across the STM generator."""
from __future__ import annotations

from dataclasses import dataclass, field

# Data type family groupings used for compatibility checks. Extend as needed.
_TYPE_FAMILIES: dict[str, str] = {
    # numeric
    "NUMBER": "numeric", "NUMERIC": "numeric", "DECIMAL": "numeric", "DEC": "numeric",
    "INT": "numeric", "INTEGER": "numeric", "BIGINT": "numeric", "SMALLINT": "numeric",
    "TINYINT": "numeric", "FLOAT": "numeric", "FLOAT4": "numeric", "FLOAT8": "numeric",
    "DOUBLE": "numeric", "REAL": "numeric", "MONEY": "numeric",
    # string
    "VARCHAR": "string", "VARCHAR2": "string", "CHAR": "string", "NCHAR": "string",
    "NVARCHAR": "string", "NVARCHAR2": "string", "TEXT": "string", "STRING": "string",
    "CLOB": "string",
    # date/time
    "DATE": "datetime", "DATETIME": "datetime", "TIMESTAMP": "datetime",
    "TIMESTAMP_NTZ": "datetime", "TIMESTAMP_TZ": "datetime", "TIMESTAMP_LTZ": "datetime",
    "TIME": "datetime",
    # boolean
    "BOOLEAN": "boolean", "BOOL": "boolean",
}


def type_family(raw_type: str) -> str:
    """Classify a raw SQL data type (e.g. 'VARCHAR(50)') into a broad family."""
    if not raw_type:
        return "other"
    base = raw_type.strip().upper().split("(")[0].strip()
    return _TYPE_FAMILIES.get(base, "other")


@dataclass
class ColumnDef:
    name: str
    raw_type: str
    nullable: bool = True

    @property
    def family(self) -> str:
        return type_family(self.raw_type)

    @property
    def normalized_name(self) -> str:
        return "".join(ch for ch in self.name.lower() if ch.isalnum())


@dataclass
class TableSchema:
    table_name: str
    columns: list[ColumnDef] = field(default_factory=list)


@dataclass
class MappingRow:
    source_column: str | None
    source_type: str | None
    target_column: str | None
    target_type: str | None
    match_method: str  # "exact" | "fuzzy" | "none"
    confidence: float  # 0.0 - 1.0
    status: str  # "matched" | "type_mismatch" | "unmapped_source" | "unmapped_target"
    note: str = ""
