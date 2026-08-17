"""Cross-file ETL lineage graph builder (DEA-006).

Statically scans a directory of SQL files and assembles a repo-wide
target ← sources lineage graph with Mermaid/Markdown/JSON output,
impact analysis, and governance warnings.
"""

__version__ = "0.1.0"
