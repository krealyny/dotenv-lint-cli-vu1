"""Streaming column-level statistics computation for :mod:`csv_profiler`."""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .errors import ProfileError

BASE_STAT_KEYS = ("count", "missing", "unique")
NUMERIC_STAT_KEYS = ("min", "max", "mean")
MEAN_PRECISION = 4
DEFAULT_MISSING_VALUES = frozenset({""})


def _as_finite_float(value: str) -> float | None:
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def normalize_missing_values(values: Iterable[str] = ()) -> frozenset[str]:
    """Return normalized (stripped, lowercased) missing-value tokens.

    The empty string is always considered missing; custom tokens are compared
    case-insensitively against stripped cell values.
    """
    tokens = {""}
    for value in values:
        token = value.strip().lower()
        if token:
            tokens.add(token)
    return frozenset(tokens)


class ColumnAccumulator:
    """Constant-memory accumulator for one CSV column.

    Only counts, distinct values, numeric extremes and a compensated running
    sum are retained, so arbitrarily long columns can be profiled without
    loading all of their values into memory.
    """

    __slots__ = (
        "name",
        "missing_values",
        "strict_numeric",
        "count",
        "missing",
        "unique",
        "numeric",
        "numeric_count",
        "min",
        "max",
        "_sum",
        "_compensation",
    )

    def __init__(
        self,
        name: str,
        *,
        missing_values: frozenset[str] = DEFAULT_MISSING_VALUES,
        strict_numeric: bool = False,
    ) -> None:
        self.name = name
        self.missing_values = missing_values
        self.strict_numeric = strict_numeric
        self.count = 0
        self.missing = 0
        self.unique: set[str] = set()
        self.numeric = True
        self.numeric_count = 0
        self.min: Optional[float] = None
        self.max: Optional[float] = None
        self._sum = 0.0
        self._compensation = 0.0

    def add(self, value: str, *, line: Optional[int] = None) -> None:
        """Incorporate one stripped-or-raw cell value into the statistics."""
        stripped = value.strip()
        self.count += 1
        if stripped.lower() in self.missing_values:
            self.missing += 1
            return

        self.unique.add(stripped)
        number = _as_finite_float(stripped)
        if number is None:
            break
        numbers.append(number)

    info: Dict[str, Any] = {
        "count": len(values),
        "missing": len(values) - len(non_empty),
        "unique": len(set(non_empty)),
    }
    if numbers and len(numbers) == len(non_empty):
        info["min"] = min(numbers)
        info["max"] = max(numbers)
        info["mean"] = round(statistics.mean(numbers), MEAN_PRECISION)
    return info
