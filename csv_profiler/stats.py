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

    ``count`` is the number of data rows, ``missing`` the number of empty
    strings, and ``unique`` the number of distinct non-empty values. When every
    non-empty value is a finite float, ``min``, ``max`` and ``mean`` (rounded to
    ``MEAN_PRECISION`` decimals) are included as well.
    """
    non_empty = [value for value in values if value != ""]
    numbers: List[float] = []
    for value in non_empty:
        number = _as_finite_float(value)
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
