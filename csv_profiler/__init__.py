"""Lightweight streaming CSV column profiler using Python standard library only.

This module is the authoritative public API of the package; ``profiler.py`` is a
compatibility facade that re-exports these same objects.

Public API:
    * :func:`profile_csv_text` / :func:`profile_csv_path` / :func:`profile_stream`
    * :func:`profile_columns` / :func:`compute_column_stats`
    * :func:`parse_csv_text` / :func:`read_csv_path`
    * :func:`format_report` / :func:`format_error` / :func:`run_cli` / :func:`main`
    * :class:`ProfileError` / :class:`StreamingProfiler` / :class:`ColumnAccumulator`
    * ``__version__``: current package release version
"""

from __future__ import annotations

__version__ = "1.0.0"

from .cli import build_parser, format_error, format_report, main, run_cli
from .core import (
    profile_columns,
    profile_csv_path,
    profile_csv_text,
    profile_stream,
)
from .errors import ProfileError
from .io import DEFAULT_DELIMITER, DEFAULT_ENCODING, parse_csv_text, read_csv_path
from .stats import (
    BASE_STAT_KEYS,
    DEFAULT_MISSING_VALUES,
    MEAN_PRECISION,
    NUMERIC_STAT_KEYS,
    ColumnAccumulator,
    StreamingProfiler,
    compute_column_stats,
    normalize_missing_values,
)

__all__ = [
    "__version__",
    "BASE_STAT_KEYS",
    "ColumnAccumulator",
    "DEFAULT_DELIMITER",
    "DEFAULT_ENCODING",
    "DEFAULT_MISSING_VALUES",
    "MEAN_PRECISION",
    "NUMERIC_STAT_KEYS",
    "ProfileError",
    "StreamingProfiler",
    "build_parser",
    "compute_column_stats",
    "format_error",
    "format_report",
    "main",
    "normalize_missing_values",
    "parse_csv_text",
    "profile_columns",
    "profile_csv_path",
    "profile_csv_text",
    "profile_stream",
    "read_csv_path",
    "run_cli",
]
