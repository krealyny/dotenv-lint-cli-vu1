"""Streaming CSV input parsing helpers for :mod:`csv_profiler`."""

from __future__ import annotations

import codecs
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


def validate_encoding(encoding: str) -> str:
    """Validate an encoding name against the Python codec registry.

    Unknown encodings are reported as a structured :class:`ProfileError` with
    code ``invalid_encoding`` before any file is opened.
    """
    if not isinstance(encoding, str) or not encoding.strip():
        raise ProfileError(
            f"invalid encoding {encoding!r}: expected a non-empty codec name",
            code="invalid_encoding",
        )
    try:
        codec_info = codecs_lookup(encoding)
    except LookupError as exc:
        raise ProfileError(
            f"invalid encoding {encoding!r}: unknown codec",
            code="invalid_encoding",
        ) from exc
    return codec_info.name


def codecs_lookup(encoding: str):
    """Look up a codec via :func:`codecs.lookup`."""
    return codecs.lookup(encoding)


class StreamingCsvReader:
    """Read a CSV stream one row at a time without materializing the file.

    ``read_header`` returns the ordered, non-empty header names and populates
    ``positions`` (header name -> row index). Iterating the reader yields
    ``(line_number, row)`` pairs where ``line_number`` is the 1-based physical
    line number reported by :class:`csv.reader`.

    With ``has_header=False`` no row is consumed; the first data row supplies
    positional column names (``field_1``, ``field_2``, ...) via
    :meth:`assign_positional_columns`.
    """

    def __init__(
        self,
        stream: TextIO,
        *,
        delimiter: str = DEFAULT_DELIMITER,
        has_header: bool = True,
    ) -> None:
        self.delimiter = validate_delimiter(delimiter)
        self.stream = stream
        self.reader = csv.reader(stream, delimiter=self.delimiter)
        self.has_header = has_header
        self.positions: Dict[str, int] = {}
        self.columns: List[str] = []
        self.header_line: int = 0
        self._header_read = False

    def read_header(self) -> List[str]:
        """Read and validate the CSV header row, if headers are enabled."""
        if self._header_read:
            return self.columns
        self._header_read = True
        if not self.has_header:
            return self.columns
        try:
            row = next(self.reader, None)
            self.header_line = self.reader.line_num
        except csv.Error as exc:
            raise ProfileError(
                f"invalid CSV syntax: {exc}",
                line=self.reader.line_num or None,
                code="csv_syntax",
            ) from exc
        if row is None:
            return self.columns

        for index, raw_name in enumerate(row):
            name = raw_name.strip()
            if not name:
                continue
            if name in self.positions:
                raise ProfileError(
                    f"duplicate column name {name!r}",
                    line=self.header_line,
                    column=name,
                    code="duplicate_column",
                )
            self.positions[name] = index
            self.columns.append(name)
        return self.columns

    def assign_positional_columns(self, width: int) -> List[str]:
        """Register ``field_1`` .. ``field_N`` names for headerless input."""
        if self.has_header:
            return self.columns
        if width < 0:
            raise ProfileError("row width must be non-negative", code="invalid_row")
        if not self.columns:
            self.columns = [f"field_{index + 1}" for index in range(width)]
            self.positions = {name: index for index, name in enumerate(self.columns)}
        return self.columns

    def __iter__(self) -> Iterator[tuple[int, List[str]]]:
        if not self._header_read:
            self.read_header()
        while True:
            try:
                row = next(self.reader, None)
            except csv.Error as exc:
                raise ProfileError(
                    f"invalid CSV syntax: {exc}",
                    line=self.reader.line_num or None,
                    code="csv_syntax",
                ) from exc
            if row is None:
                return
            yield self.reader.line_num, row


def iter_csv_rows(
    stream: TextIO, *, delimiter: str = DEFAULT_DELIMITER
) -> Iterator[tuple[int, Dict[str, int], Sequence[str]]]:
    """Yield ``(line_number, positions, row)`` for each data row in ``stream``."""
    table = StreamingCsvReader(stream, delimiter=delimiter)
    table.read_header()
    for line, row in table:
        yield line, table.positions, row


def parse_csv_text(
    text: str,
    *,
    delimiter: str = DEFAULT_DELIMITER,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
    has_header: bool = True,
) -> Dict[str, List[str]]:
    """Parse CSV text into a mapping of column name to stripped cell values.

    Leading and trailing whitespace around the whole input is ignored, matching
    the historical ``profiler.profile_csv_text`` behavior. Empty header cells
    are skipped; short rows are padded with empty strings and extra fields are
    ignored. ``missing_values`` and ``strict_numeric`` are accepted for API
    parity with the streaming profiler; strict validation of numeric cells is
    performed by the statistics layer.
    """
    del missing_values, strict_numeric
    columns: Dict[str, List[str]] = {}
    reader = StreamingCsvReader(
        io.StringIO(text.strip()), delimiter=delimiter, has_header=has_header
    )
    for name in reader.read_header():
        columns[name] = []
    positions = reader.positions
    for _line, row in reader:
        if not positions:
            for name in reader.assign_positional_columns(len(row)):
                columns[name] = []
            positions = reader.positions
        for name, index in positions.items():
            columns[name].append((row[index] if index < len(row) else "").strip())
    return columns


def read_csv_path(
    path: str,
    encoding: str = DEFAULT_ENCODING,
    *,
    delimiter: str = DEFAULT_DELIMITER,
    missing_values: Iterable[str] = (),
    strict_numeric: bool = False,
    has_header: bool = True,
) -> Dict[str, List[str]]:
    """Read a CSV file from disk and return its parsed columns in memory.

    For large files prefer :func:`csv_profiler.core.profile_csv_path`, which
    streams rows directly from disk without retaining cell values.
    """
    validate_encoding(encoding)
    with open(path, "r", encoding=encoding, newline="") as handle:
        return parse_csv_text(
            handle.read(),
            delimiter=delimiter,
            missing_values=missing_values,
            strict_numeric=strict_numeric,
            has_header=has_header,
        )
