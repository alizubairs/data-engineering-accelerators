"""Append-only JSONL history of scorecard runs, and run-over-run trend computation.

Each line: {"ts": "...", "source": "...", "score": 91.2, "grade": "B"}
The portfolio snapshot uses source "__portfolio__".
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .models import DatasetScore, Trend

PORTFOLIO_KEY = "__portfolio__"
SPARKLINE_POINTS = 10
_SPARK_CHARS = "▁▂▃▄▅▆▇█"


def read_history(path: Path) -> dict[str, list[tuple[str, float]]]:
    """Return {source: [(ts, score), ...]} in file order; tolerate and skip corrupt lines."""
    if not path.exists():
        return {}
    out: dict[str, list[tuple[str, float]]] = {}
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                source = str(row["source"])
                out.setdefault(source, []).append((str(row["ts"]), float(row["score"])))
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                continue  # a corrupt line must not break reporting
    return out


def compute_trends(
    datasets: list[DatasetScore],
    portfolio_score: float,
    prior: dict[str, list[tuple[str, float]]],
) -> dict[str, Trend]:
    trends: dict[str, Trend] = {}
    for ds in datasets:
        past = [score for _, score in prior.get(ds.source, [])]
        trends[ds.source] = Trend(
            source=ds.source,
            previous=past[-1] if past else None,
            current=ds.overall,
            history=(past + [ds.overall])[-SPARKLINE_POINTS:],
        )
    past = [score for _, score in prior.get(PORTFOLIO_KEY, [])]
    trends[PORTFOLIO_KEY] = Trend(
        source=PORTFOLIO_KEY,
        previous=past[-1] if past else None,
        current=portfolio_score,
        history=(past + [portfolio_score])[-SPARKLINE_POINTS:],
    )
    return trends


def append_snapshots(
    path: Path,
    datasets: list[DatasetScore],
    portfolio_score: float,
    portfolio_grade: str,
    *,
    timestamp: str | None = None,
) -> None:
    ts = timestamp or datetime.now(timezone.utc).isoformat(timespec="seconds")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for ds in datasets:
            fh.write(
                json.dumps(
                    {"ts": ts, "source": ds.source, "score": ds.overall, "grade": ds.grade},
                    ensure_ascii=False,
                )
                + "\n"
            )
        fh.write(
            json.dumps(
                {"ts": ts, "source": PORTFOLIO_KEY, "score": portfolio_score, "grade": portfolio_grade},
                ensure_ascii=False,
            )
            + "\n"
        )


def sparkline(values: list[float]) -> str:
    """Render scores 0–100 as a unicode sparkline; single values render one block."""
    if not values:
        return ""
    return "".join(_SPARK_CHARS[min(7, int(v / 100 * 7.999))] for v in values)
