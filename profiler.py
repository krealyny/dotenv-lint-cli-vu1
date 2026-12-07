"""Compatibility facade for :mod:`csv_profiler`.

``profiler.py`` forwards all public exports and CLI execution to the
``csv_profiler`` package; the canonical implementation and ``__all__`` live in
``csv_profiler/__init__.py``.
"""

from __future__ import annotations

from csv_profiler import (
    __version__,
    BASE_STAT_KEYS,
    ColumnAccumulator,
    DEFAULT_DELIMITER,
    DEFAULT_ENCODING,
    DEFAULT_MISSING_VALUES,
    MEAN_PRECISION,
    NUMERIC_STAT_KEYS,
    ProfileError,
    StreamingProfiler,
    build_parser,
    compute_column_stats,
    format_error,
    format_report,
    main,
    normalize_missing_values,
    parse_csv_text,
    profile_columns,
    profile_csv_path,
    profile_csv_text,
    profile_stream,
    read_csv_path,
    run_cli,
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


if __name__ == "__main__":
    raise SystemExit(run_cli())
