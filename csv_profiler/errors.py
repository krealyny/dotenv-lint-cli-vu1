"""Structured errors raised by :mod:`csv_profiler`."""

from __future__ import annotations

from typing import Any, Optional


class ProfileError(Exception):
    """Error encountered while reading or profiling CSV data.

    ``line`` is the 1-based physical line number reported by ``csv.reader`` and
    ``column`` is the header name involved, when known. Both are included in the
    human-readable message and in machine-readable JSON error output.
    """

    def __init__(
        self,
        message: str,
        *,
        line: Optional[int] = None,
        column: Optional[str] = None,
        code: str = "profile_error",
    ) -> None:
        super().__init__(message)
        self.message = message
        self.line = self._validate_line(line)
        self.column = column if isinstance(column, str) else None
        self.code = code

    @staticmethod
    def _validate_line(line: Any) -> Optional[int]:
        if line is None or isinstance(line, bool):
            return None
        if isinstance(line, int) and line > 0:
            return line
        return None

    @classmethod
    def from_exception(
        cls,
        exc: Exception,
        *,
        line: Optional[int] = None,
        column: Optional[str] = None,
        code: str = "row_validation",
    ) -> ProfileError:
        """Wrap a non-structured exception while retaining line/column context."""
        if isinstance(exc, cls):
            return exc
        return cls(str(exc) or type(exc).__name__, line=line, column=column, code=code)

    def __str__(self) -> str:
        parts = []
        if self.line is not None:
            parts.append(f"line {self.line}")
        if self.column is not None:
            parts.append(f"column {self.column!r}")
        if parts:
            return f"{', '.join(parts)}: {self.message}"
        return self.message

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable description of this error."""
        payload: dict[str, object] = {"code": self.code, "message": self.message}
        if self.line is not None:
            payload["line"] = self.line
        if self.column is not None:
            payload["column"] = self.column
        return payload
