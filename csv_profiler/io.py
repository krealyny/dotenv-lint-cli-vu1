"""Streaming CSV input parsing helpers for :mod:`csv_profiler`."""

from __future__ import annotations

import csv
import io
from typing import Dict, List

DEFAULT_ENCODING = "utf-8"


def parse_csv_text(text: str) -> Dict[str, List[str]]:
    """Parse CSV text into a mapping of column name to stripped cell values.

    Leading and trailing whitespace around the whole input is ignored, matching
    the historical ``profiler.profile_csv_text`` behavior. Header names are kept
    verbatim; unnamed columns (from empty header cells) are skipped.
    """
    reader = csv.DictReader(io.StringIO(text.strip()))
    fieldnames = [field for field in (reader.fieldnames or []) if field is not None]
    columns: Dict[str, List[str]] = {field: [] for field in fieldnames}
    for row in reader:
        for field in fieldnames:
            columns[field].append((row.get(field) or "").strip())
    return columns


def read_csv_path(path: str, encoding: str = DEFAULT_ENCODING) -> Dict[str, List[str]]:
    """Read a CSV file from disk and return its parsed columns."""
    with open(path, "r", encoding=encoding, newline="") as handle:
        return parse_csv_text(handle.read())
