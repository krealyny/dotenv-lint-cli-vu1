"""Column-level statistics computation for :mod:`csv_profiler`."""

from __future__ import annotations

import math
import statistics
from typing import Any, Dict, List, Sequence

BASE_STAT_KEYS = ("count", "missing", "unique")
NUMERIC_STAT_KEYS = ("min", "max", "mean")
MEAN_PRECISION = 4


def _as_finite_float(value: str) -> float | None:
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def compute_column_stats(values: Sequence[str]) -> Dict[str, Any]:
    """Summarize one column of stripped cell values.
