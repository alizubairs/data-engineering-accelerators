"""Source-to-Target Mapping Generator.

Generates a best-effort column-level source-to-target mapping (STM) matrix
from two CREATE TABLE DDL inputs, with type-compatibility checks and gap
analysis. See docs/design.md for the full solution design.
"""
from __future__ import annotations

__version__ = "0.1.0"
