"""Result formatting and command-line interface for :mod:`csv_profiler`."""

from __future__ import annotations

import argparse
import csv
import io
import sys
from typing import Any, Mapping, Optional, Sequence, TextIO

from .core import profile_csv_text
from .io import DEFAULT_ENCODING
from .stats import BASE_STAT_KEYS, NUMERIC_STAT_KEYS


def format_report(report: Mapping[str, Mapping[str, Any]]) -> str:
    """Render a profiling report as CSV text (empty string for an empty report)."""
    if not report:
        return ""
    include_numeric = any(
        key in column for column in report.values() for key in NUMERIC_STAT_KEYS
    )
    fieldnames = list(BASE_STAT_KEYS)
    if include_numeric:
        fieldnames.extend(NUMERIC_STAT_KEYS)

    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=["column", *fieldnames], lineterminator="\n")
    writer.writeheader()
    for column, info in report.items():
        writer.writerow({"column": column, **{key: info.get(key, "") for key in fieldnames}})
    return buffer.getvalue()


