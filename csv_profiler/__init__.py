"""Lightweight streaming CSV column profiler using Python standard library only.

Public API:
    * :func:`profile_csv_text` / :func:`profile_csv_path` / :func:`profile_stream`
    * :func:`profile_columns` / :func:`compute_column_stats`
    * :func:`parse_csv_text` / :func:`read_csv_path`
    * :func:`compute_column_stats`
    * :func:`format_report` / :func:`run_cli` / :func:`main`
"""

from __future__ import annotations

from .cli import build_parser, format_report, main, run_cli
from .core import profile_columns, profile_csv_path, profile_csv_text
from .io import DEFAULT_ENCODING, parse_csv_text, read_csv_path
from .stats import (
    BASE_STAT_KEYS,
    MEAN_PRECISION,
    NUMERIC_STAT_KEYS,
    compute_column_stats,
)

__all__ = [
    "BASE_STAT_KEYS",
    "DEFAULT_ENCODING",
    "MEAN_PRECISION",
    "NUMERIC_STAT_KEYS",
    "build_parser",
    "compute_column_stats",
    "format_report",
    "main",
    "parse_csv_text",
    "profile_columns",
    "profile_csv_path",
    "profile_csv_text",
    "read_csv_path",
    "run_cli",
]
