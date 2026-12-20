"""Four-stage streaming aggregation pipeline for :mod:`csv_profiler`.

The pipeline is deliberately split into four small stages:

1. **Header parsing** (``_parse_header``): validate the delimiter and register
   ordered column names and their row positions.
2. **Row validation** (``_validate_row``): check row width/shape before any
   accumulator sees the cells, so structural errors carry line context.
3. **Accumulator dispatch** (``_dispatch_row``): feed each cell to its column
   accumulator one row at a time without retaining row data.
4. **Result assembly** (``_assemble_report``): verify cross-column invariants
   and build the final plain-dict report.

Only the current row and the per-column accumulators are live at any point;
see :class:`csv_profiler.stats.ColumnAccumulator` for the distinct-value memory
characteristics.
"""

from __future__ import annotations

import io
from typing import Any, Callable, Dict, Iterable, Mapping, Optional, Sequence, TextIO

from .errors import ProfileError
from .io import (
    DEFAULT_DELIMITER,
    DEFAULT_ENCODING,
    DEFAULT_DELIMITER,
    DEFAULT_ENCODING,
    StreamingCsvReader,
    validate_delimiter,
    validate_encoding,
)
from .stats import StreamingProfiler, normalize_missing_values


class _ProfilePipeline:
    """Bind the four aggregation stages for one profiling run."""

    def __init__(self, profiler: StreamingProfiler) -> None:
        self.profiler = profiler
        self._positions: Dict[str, int] = {}

    # Stage 1: header parsing
    def parse_header(self, columns: Sequence[str], positions: Optional[Dict[str, int]] = None) -> None:
        """Register ordered columns and their positions for row dispatch."""
        if positions is None:
            positions = {name: index for index, name in enumerate(columns)}
        if len(positions) != len(columns):
            raise ProfileError("column positions do not match the header", code="invalid_header")
        self.profiler.set_columns(columns)
        self._positions = dict(positions)

    # Stage 2: per-row validation hook
    def validate_row(self, row: Sequence[str], *, line: Optional[int] = None) -> None:
        """Validate structural row invariants before dispatch.

        Short and long rows are tolerated by the CSV profiler (short rows are
        padded with missing values, extra fields ignored), so the default hook
        only rejects non-sequence / non-string cells. Subclasses or callers can
        override ``row_validator`` to enforce stricter row policies.
        """
        if not isinstance(row, Sequence) or isinstance(row, (str, bytes)):
            raise ProfileError(
                f"row must be a sequence of strings, got {type(row).__name__}",
                line=line,
                code="invalid_row",
            )
        for index, cell in enumerate(row):
            if not isinstance(cell, str):
                raise ProfileError(
                    f"cell at position {index} must be a string, got {type(cell).__name__}",
                    line=line,
                    code="invalid_cell",
                )

    # Stage 3: accumulator dispatch
    def dispatch_row(self, row: Sequence[str], *, line: Optional[int] = None) -> None:
        """Validate and dispatch one row to the column accumulators."""
        self.validate_row(row, line=line)
        self.profiler.add_row(row, positions=self._positions, line=line)

    # Stage 4: result assembly
    def assemble_report(self) -> Dict[str, Dict[str, Any]]:
        """Assemble the final report from all column accumulators."""
        return self.profiler.report()


def _run_pipeline(
    profiler: StreamingProfiler,
    rows: Iterable[tuple[Optional[int], Sequence[str]]],
    *,
    columns: Sequence[str],
    positions: Optional[Dict[str, int]] = None,
    row_validator: Optional[Callable[[Sequence[str], Optional[int]], None]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Execute the four stages over an iterable of ``(line, row)`` pairs."""
    pipeline = _ProfilePipeline(profiler)
    pipeline.parse_header(columns, positions=positions)
    if row_validator is not None:
        pipeline.validate_row = row_validator  # type: ignore[method-assign]
    for line, row in rows:
        pipeline.dispatch_row(row, line=line)
    return pipeline.assemble_report()


def normalize_column_selection(
    columns: Optional[Sequence[str]],
) -> Optional[list[str]]:
    """Normalize an optional column selection, rejecting duplicates."""
    if columns is None:
        return None
    if isinstance(columns, str):
        raise ProfileError(
            "column selection must be a sequence of names, not a string",
            code="invalid_columns",
        )
    selected: list[str] = []
    seen: set[str] = set()
    for name in columns:
        if not isinstance(name, str) or not name:
            raise ProfileError(
                "column name must be a non-empty string",
                code="invalid_columns",
            )
        if name in seen:
            raise ProfileError(
                f"duplicate column {name!r} in column selection",
                code="invalid_columns",
            )
        seen.add(name)
        selected.append(name)
    return selected


def select_columns(
    requested: Optional[Sequence[str]], available: Sequence[str]
) -> list[str]:
    """Validate requested column names against ``available`` in requested order."""
    names = normalize_column_selection(requested)
    if names is None:
        return list(available)
    known = set(available)
    unknown = [name for name in names if name not in known]
    if unknown:
        listed = ", ".join(repr(name) for name in unknown)
        hint = ""
        if not available:
            hint = "; use --no-header to name columns field_1, field_2, ..."
        elif available and available[0].startswith("field_"):
            hint = f"; available headerless columns include {', '.join(repr(n) for n in available)}"
        else:
            hint = f"; available columns: {', '.join(repr(n) for n in available)}"
        raise ProfileError(
            f"unknown column(s) {listed}{hint}",
            code="invalid_columns",
        )
    return names


def profile_columns(
    columns: Mapping[str, Sequence[str]],
    *,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """Compute a per-column report from already-parsed column data."""
    profiler = StreamingProfiler(
        missing_values=missing_values, strict_numeric=strict_numeric
    )
    names = list(columns.keys())
    profiler.set_columns(names)
    lengths = [len(values) for values in columns.values()]
    if lengths and len(set(lengths)) > 1:
        raise ProfileError(
            "column sequences must all have the same length",
            code="ragged_columns",
        )
    for row_index in range(lengths[0] if lengths else 0):
        for name in names:
            profiler.add_value(name, columns[name][row_index], line=row_index + 2)
    return profiler.report()


def profile_stream(
    stream: TextIO,
    *,
    delimiter: str = DEFAULT_DELIMITER,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
    row_validator: Optional[Callable[[Sequence[str], Optional[int]], None]] = None,
    has_header: bool = True,
    columns: Optional[Sequence[str]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Profile a CSV text stream row by row with constant row memory.

    ``has_header=False`` treats every row as data and names columns
    ``field_1``, ``field_2``, ... from the first row's width. ``columns``
    restricts the report to the given names in the given order.
    """
    requested = normalize_column_selection(columns)
    profiler = StreamingProfiler(
        missing_values=missing_values, strict_numeric=strict_numeric
    )
    table = StreamingCsvReader(
        stream, delimiter=delimiter, has_header=has_header
    )
    table.read_header()
    pipeline = _ProfilePipeline(profiler)
    if row_validator is not None:
        pipeline.validate_row = row_validator  # type: ignore[method-assign]

    def _bind(selected: Sequence[str]) -> None:
        positions = {name: table.positions[name] for name in selected}
        pipeline.parse_header(selected, positions=positions)

    if table.has_header:
        _bind(select_columns(requested, table.columns))
    for line, row in table:
        if not table.has_header and not table.columns:
            table.assign_positional_columns(len(row))
            _bind(select_columns(requested, table.columns))
        pipeline.dispatch_row(row, line=line)
    if not table.has_header and not table.columns:
        _bind(select_columns(requested, table.columns))
    return pipeline.assemble_report()


def profile_csv_text(
    text: str,
    *,
    delimiter: str = DEFAULT_DELIMITER,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
    row_validator: Optional[Callable[[Sequence[str], Optional[int]], None]] = None,
    has_header: bool = True,
    columns: Optional[Sequence[str]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Profile CSV text and return a per-column statistics report."""
    return profile_stream(
        io.StringIO(text.strip()),
        delimiter=delimiter,
        missing_values=missing_values,
        strict_numeric=strict_numeric,
        row_validator=row_validator,
        has_header=has_header,
        columns=columns,
    )


def profile_csv_path(
    path: str,
    encoding: str = DEFAULT_ENCODING,
    *,
    delimiter: str = DEFAULT_DELIMITER,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
    row_validator: Optional[Callable[[Sequence[str], Optional[int]], None]] = None,
    has_header: bool = True,
    columns: Optional[Sequence[str]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Profile a CSV file on disk by streaming rows without loading the file."""
    validate_delimiter(delimiter)
    validate_encoding(encoding)
    with open(path, "r", encoding=encoding, newline="") as handle:
        return profile_stream(
            handle,
            delimiter=delimiter,
            missing_values=missing_values,
            strict_numeric=strict_numeric,
            row_validator=row_validator,
            has_header=has_header,
            columns=columns,
        )


__all__ = [
    "DEFAULT_MISSING_VALUES",
    "StreamingProfiler",
    "compute_column_stats",
    "normalize_missing_values",
    "parse_csv_text",
    "profile_columns",
    "profile_csv_path",
    "profile_csv_text",
    "profile_stream",
    "read_csv_path",
    "select_columns",
]
