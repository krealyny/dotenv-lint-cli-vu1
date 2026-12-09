"""Orchestration layer tying CSV reading and statistics together."""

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
