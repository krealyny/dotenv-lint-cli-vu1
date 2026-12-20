"""Streaming CSV input parsing helpers for :mod:`csv_profiler`."""

from __future__ import annotations

import csv
import io
from typing import Dict, Iterable, Iterator, List, Sequence, TextIO

from .errors import ProfileError
from .stats import DEFAULT_MISSING_VALUES, normalize_missing_values

DEFAULT_ENCODING = "utf-8"
DEFAULT_DELIMITER = ","


def validate_delimiter(delimiter: str) -> str:
    """Validate a single-character CSV delimiter."""
    if not isinstance(delimiter, str) or len(delimiter) != 1 or delimiter in "\r\n":
        raise ProfileError(
            "delimiter must be a single character other than newline",
            code="invalid_delimiter",
        )
    return delimiter


class StreamingCsvReader:
    """Read a CSV stream one row at a time without materializing the file.

    ``read_header`` returns the ordered, non-empty header names and populates
    ``positions`` (header name -> row index). Iterating the reader yields
    ``(line_number, row)`` pairs where ``line_number`` is the 1-based physical
    line number reported by :class:`csv.reader`.
    """

    def __init__(self, stream: TextIO, *, delimiter: str = DEFAULT_DELIMITER) -> None:
        self.delimiter = validate_delimiter(delimiter)
        self.stream = stream
        self.reader = csv.reader(stream, delimiter=self.delimiter)
        self.positions: Dict[str, int] = {}
        self.columns: List[str] = []
        self.header_line: int = 0
        self._header_read = False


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
