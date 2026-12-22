"""Result formatting and command-line interface for :mod:`csv_profiler`.

This module owns the single CLI call chain used by ``python profiler.py``,
``python -m csv_profiler``, and ``python -m csv_profiler.cli``.

Output contract:
    * stdout carries only the report: CSV text with header ``column,count,
      missing,unique[,min,max,mean]`` or a JSON object keyed by column name.
    * stderr carries only errors: ``error: ...`` in text mode or
      ``{"ok": false, "error": {"code", "message", ...}}`` in JSON mode.
    * exit status is 0 on success, 1 for input/validation failures, and 2 for
      invalid CLI arguments.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from typing import Any, Mapping, Optional, Sequence, TextIO

from . import __version__
from .core import profile_csv_path, profile_stream
from .errors import ProfileError
from .io import (
    DEFAULT_DELIMITER,
    DEFAULT_ENCODING,
    validate_delimiter,
    validate_encoding,
)
from .stats import BASE_STAT_KEYS, NUMERIC_STAT_KEYS

DEFAULT_FORMAT = "text"
OUTPUT_FORMATS = ("text", "json")
REPORT_FIELD_ORDER = ("column", *BASE_STAT_KEYS, *NUMERIC_STAT_KEYS)
ERROR_DETAIL_ORDER = ("code", "message", "line", "column")
DEFAULT_HAS_HEADER = True

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2


class ArgumentError(ProfileError):
    """Raised by the CLI parser instead of calling ``sys.exit`` directly."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="invalid_arguments")


class _Parser(argparse.ArgumentParser):
    """Argument parser routing usage errors through the structured error path."""

    def error(self, message: str) -> None:
        raise ArgumentError(f"{message}; see --help for usage")


class _VersionAction(argparse.Action):
    """Print the package version and exit without profiling."""

    def __init__(self, option_strings: Sequence[str], dest: str, **kwargs: Any) -> None:
        kwargs.setdefault("nargs", 0)
        kwargs.setdefault("default", argparse.SUPPRESS)
        super().__init__(option_strings, dest, **kwargs)

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: Optional[str] = None,
    ) -> None:
        out = getattr(namespace, "_version_stream", sys.stdout)
        out.write(f"profiler.py {__version__}\n")
        parser.exit()


def _ordered_error(error: ProfileError) -> dict[str, object]:
    """Return error fields in a deterministic JSON key order."""
    detail = error.to_dict()
    return {key: detail[key] for key in ERROR_DETAIL_ORDER if key in detail}


def _ordered_column(report: Mapping[str, Any]) -> dict[str, Any]:
    """Return one column's stats in the canonical report field order."""
    return {
        key: report[key]
        for key in (*BASE_STAT_KEYS, *NUMERIC_STAT_KEYS)
        if key in report
    }


def format_report(
    report: Mapping[str, Mapping[str, Any]], *, output_format: str = DEFAULT_FORMAT
) -> str:
    """Render a profiling report with a stable field order as CSV text or JSON."""
    if output_format not in OUTPUT_FORMATS:
        raise ProfileError(
            f"unsupported output format {output_format!r}; choose 'text' or 'json'",
            code="invalid_format",
        )
    if output_format == "json":
        payload = {column: _ordered_column(info) for column, info in report.items()}
        return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if not report:
        return ""
    include_numeric = any(
        key in info for info in report.values() for key in NUMERIC_STAT_KEYS
    )
    fieldnames = list(BASE_STAT_KEYS)
    if include_numeric:
        fieldnames.extend(NUMERIC_STAT_KEYS)

    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=list(REPORT_FIELD_ORDER[: 1 + len(fieldnames)]),
        lineterminator="\n",
    )
    writer.writeheader()
    for column, info in report.items():
        writer.writerow({"column": column, **{key: info.get(key, "") for key in fieldnames}})
    return buffer.getvalue()


def format_error(error: ProfileError, *, output_format: str = DEFAULT_FORMAT) -> str:
    """Render an error for stderr in text or machine-readable JSON form."""
    if output_format not in OUTPUT_FORMATS:
        raise ProfileError(
            f"unsupported output format {output_format!r}; choose 'text' or 'json'",
            code="invalid_format",
        )
    if output_format == "json":
        return (
            json.dumps(
                {"ok": False, "error": _ordered_error(error)},
                ensure_ascii=False,
            )
            + "\n"
        )
    return f"error: {error}\n"


def _parse_missing_values(raw: Optional[str]) -> list[str]:
    if raw is None:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def _parse_columns(raw: Optional[str]) -> Optional[list[str]]:
    if raw is None:
        return None
    names = [part.strip() for part in raw.split(",") if part.strip()]
    if not names:
        raise ProfileError("--columns requires at least one column name", code="invalid_columns")
    if len(set(names)) != len(names):
        raise ProfileError("duplicate column name in --columns", code="invalid_columns")
    return names


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="profiler.py",
        description="Profile the columns of a CSV file using streaming aggregation.",
        epilog=(
            "Exit status: 0 on success, 1 for input/data errors, 2 for invalid "
            "arguments. Reports go to stdout; errors go to stderr."
        ),
    )
    parser.set_defaults(format=DEFAULT_FORMAT, has_header=DEFAULT_HAS_HEADER)
    parser.add_argument(
        "path",
        nargs="?",
        help="Path to a CSV file, or '-' to read from stdin; omit for no-op compatibility mode.",
    )
    format_group = parser.add_mutually_exclusive_group()
    format_group.add_argument(
        "--format",
        choices=OUTPUT_FORMATS,
        default=argparse.SUPPRESS,
        metavar="FORMAT",
        help=f"Output format: CSV text (default: {DEFAULT_FORMAT}) or json.",
    )
    format_group.add_argument(
        "--json",
        action="store_const",
        const="json",
        dest="format",
        default=argparse.SUPPRESS,
        help="Shortcut for --format json (mutually exclusive with --format).",
    )
    parser.add_argument(
        "--delimiter",
        default=DEFAULT_DELIMITER,
        metavar="CHAR",
        help=f"Single-character CSV field delimiter (default: {DEFAULT_DELIMITER!r}).",
    )
    parser.add_argument(
        "--encoding",
        default=DEFAULT_ENCODING,
        metavar="ENCODING",
        help=f"Text encoding for file input (default: {DEFAULT_ENCODING}).",
    )
    header_group = parser.add_mutually_exclusive_group()
    header_group.add_argument(
        "--no-header",
        dest="has_header",
        action="store_false",
        default=argparse.SUPPRESS,
        help="Treat all rows as data; name columns field_1, field_2, ... from the first row.",
    )
    header_group.add_argument(
        "--columns",
        default=None,
        metavar="NAMES",
        help="Comma-separated columns to include, in output order (default: all columns).",
    )
    parser.add_argument(
        "--missing-values",
        default=None,
        metavar="TOKENS",
        help="Comma-separated case-insensitive tokens treated as missing cells (empty cells are always missing).",
    )
    parser.add_argument(
        "--strict-numeric",
        action="store_true",
        help="Fail with line/column details when a non-missing cell is not a finite number.",
    )
    parser.add_argument(
        "--version",
        action=_VersionAction,
        help="Print the package version and exit.",
    )
    return parser


def _profile_options(args: argparse.Namespace) -> dict[str, Any]:
    delimiter = validate_delimiter(args.delimiter)
    encoding = validate_encoding(args.encoding)
    columns = _parse_columns(args.columns)
    if args.format not in OUTPUT_FORMATS:
        raise ProfileError(
            f"unsupported output format {args.format!r}; choose 'text' or 'json'",
            code="invalid_format",
        )
    has_header = bool(args.has_header)
    if not has_header and columns:
        for name in columns:
            if not name.startswith("field_") or not name[6:].isdigit() or int(name[6:]) < 1:
                raise ProfileError(
                    f"with --no-header, --columns must use positional field_1, field_2, ... names; got {name!r}",
                    code="invalid_columns",
                )
    return {
        "delimiter": delimiter,
        "encoding": encoding,
        "missing_values": _parse_missing_values(args.missing_values),
        "strict_numeric": bool(args.strict_numeric),
        "has_header": has_header,
        "columns": columns,
    }


def _error_format(argv: Optional[Sequence[str]]) -> str:
    """Determine stderr format for argument-parse failures."""
    if argv is None:
        return DEFAULT_FORMAT
    explicit = [arg for arg in argv if arg.startswith("--format=")]
    if explicit:
        value = explicit[-1].split("=", 1)[1]
        return value if value in OUTPUT_FORMATS else DEFAULT_FORMAT
    if "--json" in argv:
        return "json"
    for index, arg in enumerate(argv):
        if arg == "--format" and index + 1 < len(argv):
            return argv[index + 1] if argv[index + 1] in OUTPUT_FORMATS else DEFAULT_FORMAT
    return DEFAULT_FORMAT


def _options_without_encoding(options: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in options.items() if key != "encoding"}


def run_cli(
    argv: Optional[Sequence[str]] = None,
    stdout: Optional[TextIO] = None,
    stderr: Optional[TextIO] = None,
    stdin: Optional[TextIO] = None,
) -> int:
    """Run the CLI and return a process exit status.

    With no arguments the command produces no output and returns 0, preserving
    the no-op behavior of the original ``profiler.py`` script. Option values are
    still validated so invalid combinations never pass silently.
    """
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    input_stream = stdin if stdin is not None else sys.stdin
    parser = build_parser()
    parser.set_defaults(_version_stream=out)
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except ArgumentError as exc:
        err.write(format_error(exc, output_format=_error_format(argv)))
        return EXIT_USAGE

    try:
        options = _profile_options(args)
    except ProfileError as exc:
        err.write(format_error(exc, output_format=args.format))
        return EXIT_ERROR

    if args.path is None:
        return EXIT_OK

    profile_options = _options_without_encoding(options)
    try:
        if args.path == "-":
            data = input_stream.read()
            if data.startswith("\ufeff"):
                data = data[1:]
            report = profile_stream(io.StringIO(data), **profile_options)
        else:
            report = profile_csv_path(
                args.path, encoding=options["encoding"], **profile_options
            )
    except ProfileError as exc:
        err.write(format_error(exc, output_format=args.format))
        return EXIT_ERROR
    except (OSError, UnicodeError, csv.Error, LookupError) as exc:
        wrapped = ProfileError(str(exc), code="input_error")
        err.write(format_error(wrapped, output_format=args.format))
        return EXIT_ERROR

    output = format_report(report, output_format=args.format)
    if output:
        out.write(output)
    return EXIT_OK


def main() -> int:
    """Canonical CLI entrypoint shared by all package and facade launchers."""
    return run_cli()


if __name__ == "__main__":
    raise SystemExit(main())
