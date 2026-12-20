"""Streaming orchestration layer tying CSV reading and statistics together."""

from __future__ import annotations

import io
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence, TextIO

from .errors import ProfileError
from .io import (
    DEFAULT_DELIMITER,
    DEFAULT_ENCODING,
    StreamingCsvReader,
    parse_csv_text,
    read_csv_path,
    validate_delimiter,
)
from .stats import (
    DEFAULT_MISSING_VALUES,
    StreamingProfiler,
    compute_column_stats,
    normalize_missing_values,
)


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
    profiler.set_columns(columns.keys())
    lengths = [len(values) for values in columns.values()]
    if lengths and len(set(lengths)) > 1:
        raise ProfileError(
            "column sequences must all have the same length",
            code="ragged_columns",
        )
    for row_index in range(lengths[0] if lengths else 0):
        for name, values in columns.items():
            profiler.add_value(name, values[row_index], line=row_index + 2)
    return profiler.report()


def profile_stream(
    stream: TextIO,
    *,
    delimiter: str = DEFAULT_DELIMITER,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """Profile a CSV text stream row by row with constant row memory."""
    profiler = StreamingProfiler(
        missing_values=missing_values, strict_numeric=strict_numeric
    )
    table = StreamingCsvReader(stream, delimiter=delimiter)
    profiler.set_columns(table.read_header())
    for line, row in table:
        profiler.add_row(row, positions=table.positions, line=line)
    return profiler.report()


def profile_csv_text(
    text: str,
    *,
    delimiter: str = DEFAULT_DELIMITER,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """Profile CSV text and return a per-column statistics report."""
    return profile_stream(
        io.StringIO(text.strip()),
        delimiter=delimiter,
        missing_values=missing_values,
        strict_numeric=strict_numeric,
    )


def profile_csv_path(
    path: str,
    encoding: str = DEFAULT_ENCODING,
    *,
    delimiter: str = DEFAULT_DELIMITER,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """Profile a CSV file on disk by streaming rows without loading the file."""
    validate_delimiter(delimiter)
    with open(path, "r", encoding=encoding, newline="") as handle:
        return profile_stream(
            handle,
            delimiter=delimiter,
            missing_values=missing_values,
            strict_numeric=strict_numeric,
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
]
