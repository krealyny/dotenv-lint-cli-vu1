"""Streaming orchestration layer tying CSV reading and statistics together."""

from __future__ import annotations

from typing import Any, Dict, Mapping, Sequence

from .io import DEFAULT_ENCODING, parse_csv_text, read_csv_path
from .stats import compute_column_stats


def profile_columns(columns: Mapping[str, Sequence[str]]) -> Dict[str, Dict[str, Any]]:
    """Compute a per-column report from already-parsed column data."""
    return {
        field: compute_column_stats(values)
        for field, values in columns.items()
    }


def profile_csv_text(text: str) -> Dict[str, Dict[str, Any]]:
    """Profile CSV text and return a per-column statistics report."""
    return profile_columns(parse_csv_text(text))


def profile_csv_path(
    path: str, encoding: str = DEFAULT_ENCODING
) -> Dict[str, Dict[str, Any]]:
    """Profile a CSV file on disk and return a per-column statistics report."""
    return profile_columns(read_csv_path(path, encoding=encoding))
