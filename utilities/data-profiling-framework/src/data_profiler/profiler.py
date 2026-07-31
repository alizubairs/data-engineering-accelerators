"""Single-pass streaming profiler core."""
from __future__ import annotations

import csv
import math
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

from .inference import DEFAULT_NULL_TOKENS, infer_value_type, is_null, parse_numeric, reconcile
from .models import ColumnProfile, TableProfile

DEFAULT_MAX_DISTINCT_TRACKED = 100_000
DEFAULT_TOP_N = 5


class _ColumnAccumulator:
    """Constant-memory accumulator (except capped distinct/frequency tracking)."""

    __slots__ = (
        "name", "position", "total", "nulls", "value_types",
        "num_count", "num_sum", "num_sumsq", "num_min", "num_max",
        "str_min", "str_max", "len_min", "len_max", "len_sum",
        "freq", "distinct_overflow", "max_distinct",
    )

    def __init__(self, name: str, position: int, max_distinct: int) -> None:
        self.name = name
        self.position = position
        self.total = 0
        self.nulls = 0
        self.value_types: set[str] = set()
        self.num_count = 0
        self.num_sum = 0.0
        self.num_sumsq = 0.0
        self.num_min: float | None = None
        self.num_max: float | None = None
        self.str_min: str | None = None
        self.str_max: str | None = None
        self.len_min: int | None = None
        self.len_max: int | None = None
        self.len_sum = 0
        self.freq: Counter[str] = Counter()
        self.distinct_overflow = False
        self.max_distinct = max_distinct

    def add(self, raw: str, null_tokens: frozenset[str]) -> None:
        self.total += 1
        if is_null(raw, null_tokens):
            self.nulls += 1
            return
        v = raw.strip()
        vtype = infer_value_type(v)
        self.value_types.add(vtype)

        if v in self.freq or len(self.freq) < self.max_distinct:
            self.freq[v] += 1
        else:
            self.distinct_overflow = True

        n = len(v)
        self.len_min = n if self.len_min is None else min(self.len_min, n)
        self.len_max = n if self.len_max is None else max(self.len_max, n)
        self.len_sum += n

        if vtype in ("int", "float"):
            num = parse_numeric(v)
            if num is not None:
                self.num_count += 1
                self.num_sum += num
                self.num_sumsq += num * num
                self.num_min = num if self.num_min is None else min(self.num_min, num)
                self.num_max = num if self.num_max is None else max(self.num_max, num)

        self.str_min = v if self.str_min is None else min(self.str_min, v)
        self.str_max = v if self.str_max is None else max(self.str_max, v)

    def finalise(self, top_n: int) -> ColumnProfile:
        inferred = reconcile(self.value_types) if self.total > self.nulls else "empty"
        non_null = self.total - self.nulls

        mean = std = None
        min_value = max_value = None
        if inferred in ("int", "float") and self.num_count:
            mean = round(self.num_sum / self.num_count, 4)
            variance = max(self.num_sumsq / self.num_count - (self.num_sum / self.num_count) ** 2, 0.0)
            std = round(math.sqrt(variance), 4)
            min_value = _fmt_num(self.num_min, inferred)
            max_value = _fmt_num(self.num_max, inferred)
        elif non_null:
            min_value = self.str_min
            max_value = self.str_max

        distinct = len(self.freq)
        return ColumnProfile(
            name=self.name,
            position=self.position,
            inferred_type=inferred,
            total_count=self.total,
            null_count=self.nulls,
            distinct_count=distinct,
            distinct_overflow=self.distinct_overflow,
            min_value=min_value,
            max_value=max_value,
            mean=mean,
            std_dev=std,
            min_length=self.len_min,
            max_length=self.len_max,
            avg_length=round(self.len_sum / non_null, 2) if non_null else None,
            top_values=self.freq.most_common(top_n),
            is_candidate_key=(
                not self.distinct_overflow and self.nulls == 0 and self.total > 0 and distinct == self.total
            ),
        )


def _fmt_num(value: float | None, inferred: str) -> str | None:
    if value is None:
        return None
    if inferred == "int" and float(value).is_integer():
        return str(int(value))
    return str(value)


def profile_rows(
    header: list[str],
    rows: Iterable[list[str]],
    *,
    source: str = "<memory>",
    null_tokens: frozenset[str] = DEFAULT_NULL_TOKENS,
    max_distinct_tracked: int = DEFAULT_MAX_DISTINCT_TRACKED,
    top_n: int = DEFAULT_TOP_N,
) -> TableProfile:
    """Profile an iterable of already-parsed rows against a header."""
    accs = [_ColumnAccumulator(name, i, max_distinct_tracked) for i, name in enumerate(header)]
    row_count = 0
    malformed = 0
    width = len(header)
    for row in rows:
        if len(row) != width:
            malformed += 1
            # pad/truncate so partial data still counts
            row = (row + [""] * width)[:width]
        row_count += 1
        for acc, raw in zip(accs, row):
            acc.add(raw, null_tokens)
    return TableProfile(
        source=source,
        row_count=row_count,
        column_count=width,
        malformed_row_count=malformed,
        columns=[a.finalise(top_n) for a in accs],
    )


def _read_csv(path: Path, delimiter: str, encoding: str) -> Iterator[list[str]]:
    with path.open(newline="", encoding=encoding, errors="replace") as fh:
        yield from csv.reader(fh, delimiter=delimiter)


def profile_file(
    path: str | Path,
    *,
    delimiter: str | None = None,
    encoding: str = "utf-8",
    null_tokens: frozenset[str] = DEFAULT_NULL_TOKENS,
    max_distinct_tracked: int = DEFAULT_MAX_DISTINCT_TRACKED,
    top_n: int = DEFAULT_TOP_N,
) -> TableProfile:
    """Profile a delimited file. Delimiter defaults from extension (.tsv → tab, else comma)."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"No such file: {path}")
    if delimiter is None:
        delimiter = "\t" if path.suffix.lower() in (".tsv", ".tab") else ","
    reader = _read_csv(path, delimiter, encoding)
    try:
        header = next(reader)
    except StopIteration:
        raise ValueError(f"File is empty (no header row): {path}") from None
    header = [h.strip() or f"column_{i}" for i, h in enumerate(header)]
    return profile_rows(
        header,
        reader,
        source=str(path),
        null_tokens=null_tokens,
        max_distinct_tracked=max_distinct_tracked,
        top_n=top_n,
    )
