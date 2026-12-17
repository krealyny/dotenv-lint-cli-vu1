"""Incremental column-level statistics computation for :mod:`csv_profiler`."""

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


def _normalize_float(value: float) -> float:
    """Canonicalize -0.0 to 0.0 for stable text and JSON output."""
    return 0.0 if value == 0.0 else value


def normalize_missing_values(values: Iterable[str] = ()) -> frozenset[str]:
    """Return normalized (stripped, lowercased) missing-value tokens.

    The empty string is always considered missing; custom tokens are compared
    case-insensitively against stripped cell values. Non-string tokens are
    rejected with a structured :class:`ProfileError`.
    """
    tokens = {""}
    for value in values:
        if not isinstance(value, str):
            raise ProfileError(
                f"missing-value token must be a string, got {type(value).__name__}",
                code="invalid_missing_value",
            )
        token = value.strip().lower()
        if token:
            tokens.add(token)
    return frozenset(tokens)


class ColumnAccumulator:
    """Incremental accumulator for one column of a CSV stream.

    Each cell updates four groups of state: ``count``/``missing`` counters, the
    ``unique`` set of distinct non-missing stripped values, numeric extremes
    ``min``/``max``, and a Neumaier-compensated running sum for ``mean``. No
    list of row values is retained, but ``unique`` grows with the number of
    *distinct* non-missing values in the column: memory is O(distinct values),
    not O(1) and not O(rows). High-cardinality columns therefore dominate the
    memory footprint of a streaming profile.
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

    @property
    def distinct_count(self) -> int:
        """Number of distinct non-missing values observed so far."""
        return len(self.unique)

    @property
    def is_numeric(self) -> bool:
        """Whether numeric statistics are still trustworthy for this column."""
        return self.numeric and self.numeric_count > 0

    @property
    def mean(self) -> Optional[float]:
        """Compensated running mean rounded to ``MEAN_PRECISION`` decimals."""
        if not self.is_numeric:
            return None
        return _normalize_float(
            round((self._sum + self._compensation) / self.numeric_count, MEAN_PRECISION)
        )

    def add(self, value: str, *, line: Optional[int] = None) -> None:
        """Incorporate one cell value into all incremental statistics."""
        if not isinstance(value, str):
            raise ProfileError(
                f"cell value must be a string, got {type(value).__name__}",
                line=line,
                column=self.name,
                code="invalid_cell",
            )
        stripped = value.strip()
        self._observe_count()
        if self._is_missing(stripped):
            self._observe_missing()
            return

        self._observe_distinct(stripped)
        number = _as_finite_float(stripped)
        if number is None:
            self._reject_or_disable_numeric(stripped, line=line)
            return
        if self.numeric:
            self._observe_numeric(number)

    def _observe_count(self) -> None:
        self.count += 1

    def _is_missing(self, stripped: str) -> bool:
        return stripped.lower() in self.missing_values

    def _observe_missing(self) -> None:
        self.missing += 1

    def _observe_distinct(self, stripped: str) -> None:
        self.unique.add(stripped)

    def _reject_or_disable_numeric(self, stripped: str, *, line: Optional[int]) -> None:
        if self.strict_numeric:
            raise ProfileError(
                f"non-numeric value {stripped!r} in strict-numeric mode",
                line=line,
                column=self.name,
                code="strict_numeric",
            )
        # Once any non-missing cell is non-numeric, numeric stats are omitted
        # entirely rather than describing only an accidental numeric prefix.
        self.numeric = False

    def _observe_numeric(self, number: float) -> None:
        # Neumaier compensated summation keeps the running mean accurate
        # without retaining every numeric value.
        total = self._sum + number
        if abs(self._sum) >= abs(number):
            self._compensation += (self._sum - total) + number
        else:
            self._compensation += (number - total) + self._sum
        self._sum = total
        self.numeric_count += 1
        if self.min is None or number < self.min:
            self.min = number
        if self.max is None or number > self.max:
            self.max = number

    def to_dict(self) -> Dict[str, Any]:
        """Return the accumulated statistics as a plain dict."""
        info: Dict[str, Any] = {
            "count": self.count,
            "missing": self.missing,
            "unique": self.distinct_count,
        }
        if self.is_numeric:
            assert self.min is not None and self.max is not None
            info["min"] = _normalize_float(self.min)
            info["max"] = _normalize_float(self.max)
            info["mean"] = self.mean
        return info


class StreamingProfiler:
    """Accumulate statistics for a table fed one row at a time.

    Column accumulators are created by ``set_columns`` in header order and
    updated through ``add_row`` (streaming) or ``add_value`` (single cells).
    ``report`` checks that all columns saw the same number of cells before
    assembling the final mapping.
    """

    def __init__(
        self,
        *,
        missing_values: Iterable[str] = (),
        strict_numeric: bool = False,
    ) -> None:
        self.missing_values = normalize_missing_values(missing_values)
        self.strict_numeric = strict_numeric
        self._columns: Dict[str, ColumnAccumulator] = {}
        self._order: List[str] = []

    @property
    def columns(self) -> tuple[str, ...]:
        """Registered column names in report order."""
        return tuple(self._order)

    def _get(self, name: str) -> ColumnAccumulator:
        acc = self._columns.get(name)
        if acc is None:
            acc = ColumnAccumulator(
                name,
                missing_values=self.missing_values,
                strict_numeric=self.strict_numeric,
            )
            self._columns[name] = acc
            self._order.append(name)
        return acc

    def set_columns(self, names: Iterable[str]) -> None:
        """Register header column names in output order."""
        for name in names:
            if not isinstance(name, str) or not name:
                raise ProfileError(
                    "column name must be a non-empty string",
                    code="invalid_column",
                )
            self._get(name)

    def add_value(self, name: str, value: str, *, line: Optional[int] = None) -> None:
        """Add a single cell value to the named column."""
        self._get(name).add(value, line=line)

    def add_row(
        self,
        row: Sequence[str],
        *,
        positions: Optional[Dict[str, int]] = None,
        line: Optional[int] = None,
    ) -> None:
        """Add one data row using header ``positions`` (name -> row index)."""
        mapping = positions if positions is not None else {name: i for i, name in enumerate(self._order)}
        for name in self._order:
            index = mapping.get(name)
            if index is not None and (not isinstance(index, int) or isinstance(index, bool) or index < 0):
                raise ProfileError(
                    f"invalid column position {index!r}",
                    line=line,
                    column=name,
                    code="invalid_position",
                )
            value = row[index] if index is not None and index < len(row) else ""
            self._columns[name].add(value, line=line)

    def report(self) -> Dict[str, Dict[str, Any]]:
        """Validate cross-column invariants and return the statistics report."""
        if self._order:
            expected = self._columns[self._order[0]].count
            for name in self._order[1:]:
                count = self._columns[name].count
                if count != expected:
                    raise ProfileError(
                        f"column has {count} values, expected {expected}",
                        column=name,
                        code="column_count_mismatch",
                    )
        return {name: self._columns[name].to_dict() for name in self._order}


def compute_column_stats(
    values: Sequence[str],
    *,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
) -> Dict[str, Any]:
    """Summarize one column of cell values.

    ``count`` is the number of data rows, ``missing`` the number of empty or
    configured missing tokens, and ``unique`` the number of distinct non-empty,
    non-missing values. When every non-empty, non-missing value is a finite
    float, ``min``, ``max`` and ``mean`` (rounded to ``MEAN_PRECISION``
    decimals) are included as well. In ``strict_numeric`` mode a non-numeric
    value raises :class:`ProfileError`.
    """
    accumulator = ColumnAccumulator(
        "<column>",
        missing_values=normalize_missing_values(missing_values),
        strict_numeric=strict_numeric,
    )
    for value in values:
        accumulator.add(value)
    return accumulator.to_dict()
