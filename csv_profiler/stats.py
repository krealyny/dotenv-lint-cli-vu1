"""Column-level statistics computation for :mod:`csv_profiler`."""

from __future__ import annotations

import math
import statistics
from typing import Any, Dict, List, Sequence

BASE_STAT_KEYS = ("count", "missing", "unique")
NUMERIC_STAT_KEYS = ("min", "max", "mean")
MEAN_PRECISION = 4

