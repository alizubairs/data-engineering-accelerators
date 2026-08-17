"""Lineage graph assembly and analysis: classification, closures, cycles, multi-writers."""
from __future__ import annotations

from collections import deque

from .models import ImpactResult, LineageEdge, Node


class LineageGraph:
    """Directed graph of source → target lineage edges (keys are lowercase names)."""

    def __init__(self, edges: list[LineageEdge]):
        self.edges: list[LineageEdge] = self._dedupe(edges)
        self.nodes: dict[str, Node] = {}
        self._downstream: dict[str, set[str]] = {}  # key -> keys that read from it
        self._upstream: dict[str, set[str]] = {}  # key -> keys it reads from
        self._build()

    @staticmethod
    def _dedupe(edges: list[LineageEdge]) -> list[LineageEdge]:
        seen: set[tuple] = set()
        out: list[LineageEdge] = []
        for e in edges:
            k = (e.source.lower(), e.target.lower(), e.statement_type, e.file)
            if k not in seen:
                seen.add(k)
                out.append(e)
        return out

    def _ensure(self, name: str) -> str:
        key = name.lower()
        if key not in self.nodes:
            self.nodes[key] = Node(name=name, kind="isolated")
            self._downstream[key] = set()
            self._upstream[key] = set()
        return key

    def _build(self) -> None:
        written: set[str] = set()
        read: set[str] = set()
        for e in self.edges:
            src = self._ensure(e.source)
            tgt = self._ensure(e.target)
            self._downstream[src].add(tgt)
            self._upstream[tgt].add(src)
            written.add(tgt)
            read.add(src)
            if e.file not in self.nodes[tgt].written_by:
                self.nodes[tgt].written_by.append(e.file)
            if e.file not in self.nodes[src].read_by:
                self.nodes[src].read_by.append(e.file)
        for key, node in self.nodes.items():
            if key in written and key in read:
                node.kind = "transform"
            elif key in written:
                node.kind = "sink"
            elif key in read:
                node.kind = "source"

    # -- analysis ---------------------------------------------------------

    def resolve(self, name: str) -> str | None:
        """Case-insensitive lookup returning the node key, or None."""
        return name.lower() if name.lower() in self.nodes else None

    def _closure(self, start: str, adjacency: dict[str, set[str]]) -> list[str]:
        seen: set[str] = set()
        queue: deque[str] = deque([start])
        while queue:
            current = queue.popleft()
            for nxt in adjacency[current]:
                if nxt not in seen and nxt != start:
                    seen.add(nxt)
                    queue.append(nxt)
        return sorted(self.nodes[k].name for k in seen)

    def impact(self, name: str) -> ImpactResult | None:
        key = self.resolve(name)
        if key is None:
            return None
        return ImpactResult(
            table=self.nodes[key].name,
            upstream=self._closure(key, self._upstream),
            downstream=self._closure(key, self._downstream),
        )

    def cycle_nodes(self) -> list[str]:
        """Display names of nodes involved in at least one cycle (Kahn reduction)."""
        indegree = {k: len(self._upstream[k]) for k in self.nodes}
        queue = deque(k for k, d in indegree.items() if d == 0)
        remaining = set(self.nodes)
        while queue:
            current = queue.popleft()
            remaining.discard(current)
            for nxt in self._downstream[current]:
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    queue.append(nxt)
        return sorted(self.nodes[k].name for k in remaining)

    def multi_writers(self) -> dict[str, list[str]]:
        """Tables written by more than one file: display name -> sorted files."""
        return {
            node.name: sorted(node.written_by)
            for node in self.nodes.values()
            if len(node.written_by) > 1
        }

    def summary(self) -> dict[str, int]:
        kinds = [n.kind for n in self.nodes.values()]
        return {
            "nodes": len(self.nodes),
            "edges": len(self.edges),
            "sources": kinds.count("source"),
            "transforms": kinds.count("transform"),
            "sinks": kinds.count("sink"),
        }
