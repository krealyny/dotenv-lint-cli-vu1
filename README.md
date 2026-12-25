# dotenv-lint-cli-vu1

A lightweight streaming CSV column profiler written in Python with the standard library only. It reports per-column row counts, missing values, distinct values, and (for numeric columns) `min`, `max`, and `mean`, without loading the whole CSV into memory.

> Despite the repository name (a historical template name), this project profiles CSV datasets — it does not lint `.env` files.

## Requirements and installation

- Python 3.10+ (uses `from __future__ import annotations` and built-in generic type syntax)
- No third-party packages: only `argparse`, `codecs`, `csv`, `io`, `json`, `math`, `sys`, and `typing` from the standard library

There is nothing to install. Clone the repository and run from its root:

```bash
python profiler.py --help
python -m csv_profiler --help
```

You can also copy `csv_profiler/` and `profiler.py` into your own project, or import `csv_profiler` from the repository root via `PYTHONPATH`.

## Module structure

The implementation lives in the `csv_profiler` package; `profiler.py` is a backward-compatible facade that re-exports the same public objects and delegates CLI execution.

```text
profiler.py              Compatibility facade: re-exports the public API and delegates CLI execution
csv_profiler/
  __init__.py            Authoritative public API, __version__ ("1.0.0"), and __all__
  __main__.py            `python -m csv_profiler` entrypoint
  errors.py              Structured ProfileError with .line, .column, .code, and .to_dict()
  io.py                  StreamingCsvReader, delimiter/encoding validation, parsing helpers
  stats.py               ColumnAccumulator / StreamingProfiler, numeric and missing-value logic
  core.py                Four-stage streaming pipeline (header, row validation, dispatch, report)
  cli.py                 Text/JSON formatting, argument parser, and run_cli / main
test_profiler.py         Unit tests for all layers, facade compatibility, and CLI behavior
```

Both CLI launchers share one call chain (`csv_profiler.cli.main()`):

```bash
python profiler.py data.csv
python -m csv_profiler data.csv
```

### Migrating from `profiler.py`

Existing imports continue to work unchanged; `profiler.py` re-exports the identical function objects from `csv_profiler`:

```python
from profiler import profile_csv_text
```

New code should prefer the package entrypoint:

```python
from csv_profiler import profile_csv_text, profile_csv_path, profile_stream
```

## Quick start and example output

Given `data.csv`:

```csv
name,score
alice,90
bob,80
charlie,
```

Text report (default CSV output, stdout):

```bash
python profiler.py data.csv
```

```text
column,count,missing,unique,min,max,mean
name,3,0,3,,,
score,3,1,2,80.0,90.0,85.0
```

The header is always `column,count,missing,unique[,min,max,mean]`; `min`/`max`/`mean` columns are included only if at least one column is numeric. Empty cells in non-numeric columns are left blank in the CSV text.

JSON report (`--format json` or the `--json` shortcut):

```bash
python profiler.py data.csv --format json
```

```json
{
  "name": {
    "count": 3,
    "missing": 0,
    "unique": 3
  },
  "score": {
    "count": 3,
    "missing": 1,
    "unique": 2,
    "min": 80.0,
    "max": 90.0,
    "mean": 85.0
  }
}
```

Reports preserve header order (or the order requested via `--columns`). Cron- or pipeline-friendly usage from stdin:

```bash
cat data.csv | python profiler.py - --format json
```

Running `python profiler.py` or `python -m csv_profiler` with no path produces no output and exits 0 (baseline no-op compatibility); option values are still validated.

## CLI options

| Option | Default | Description |
| --- | --- | --- |
| `path` | none | Path to a CSV file, or `-` for stdin; omit for no-op compatibility mode. |
| `--format {text,json}` | `text` | CSV table (default) or machine-readable JSON report. |
| `--json` | off | Shortcut for `--format json`; mutually exclusive with `--format`. |
| `--delimiter CHAR` | `,` | Single-character CSV field delimiter (not `\r` or `\n`). |
| `--encoding ENCODING` | `utf-8` | Codec name for file input, validated against the Python codec registry. |
| `--no-header` | off | Treat all rows as data; name columns `field_1`, `field_2`, ... from the first row's width (mutually exclusive with `--columns`). |
| `--columns NAMES` | all | Comma-separated header columns to include, in output order (mutually exclusive with `--no-header`). |
| `--missing-values TOKENS` | empty cells only | Comma-separated, case-insensitive tokens treated as missing (e.g. `N/A,null`). |
| `--strict-numeric` | off | Fail on the first non-missing cell that is not a finite float. |
| `--version` | — | Print `profiler.py 1.0.0` and exit 0. |

Examples:

```bash
# Semicolon-delimited cp1252 file with custom missing tokens and column selection
python -m csv_profiler data.csv --delimiter ';' --encoding cp1252 \
    --missing-values 'N/A,null' --columns 'name,score'

# Headerless CSV (columns are named field_1, field_2, ... positionally)
python profiler.py headerless.csv --no-header

# Strict numeric validation from stdin, JSON output
cat data.csv | python profiler.py - --strict-numeric --format json
```

A leading UTF-8 BOM is stripped when reading from stdin. Empty header cells are skipped; duplicate non-empty header names are rejected. Short rows are padded with missing values and extra fields are ignored.

## Error codes and exit status

Reports go to **stdout**; errors go to **stderr**; exit status is `0` on success, `1` for input/data/validation errors, and `2` for invalid CLI arguments (`invalid_arguments`).

Text mode writes `error: ...` with the 1-based physical line number and column name when available:

```text
error: line 3, column 'b': non-numeric value 'oops' in strict-numeric mode
```

JSON mode writes a structured object (`line` and `column` are omitted when unknown):

```json
{"ok": false, "error": {"code": "strict_numeric", "message": "non-numeric value 'oops' in strict-numeric mode", "line": 3, "column": "b"}}
```

`ProfileError` carries `.code`, `.message`, `.line`, `.column`, and `.to_dict()`. Error codes emitted by the library and CLI:

| Code | Trigger |
| --- | --- |
| `strict_numeric` | Non-missing cell is not a finite float with `strict_numeric=True`. |
| `duplicate_column` | Duplicate non-empty header name. |
| `invalid_delimiter` | `--delimiter` is not a single non-newline character. |
| `invalid_encoding` | `--encoding` is empty or not a known Python codec. |
| `csv_syntax` | `csv.reader` fails to parse a row. |
| `invalid_columns` | Empty/duplicate `--columns` list, unknown column names, or non-`field_N` names with `--no-header`. |
| `invalid_format` | `format_report` / `format_error` called with an unsupported output format. |
| `invalid_arguments` | Invalid CLI arguments (argparse errors routed through structured errors, exit 2). |
| `invalid_header` | Column positions do not match the header in `_ProfilePipeline.parse_header`. |
| `invalid_row` | Row is not a sequence of strings, or negative width in `assign_positional_columns`. |
| `invalid_cell` | Cell value is not a `str`. |
| `invalid_column` | Empty or non-string column name in `StreamingProfiler.set_columns`. |
| `invalid_position` | Negative or non-integer column position in `StreamingProfiler.add_row`. |
| `invalid_missing_value` | Non-string token passed to `normalize_missing_values`. |
| `ragged_columns` | Unequal sequence lengths passed to `profile_columns`. |
| `column_count_mismatch` | Accumulators saw different numbers of values in `StreamingProfiler.report`. |
| `input_error` | File I/O, decoding, or CSV errors wrapped by `run_cli`. |
| `row_validation` | Default code when `ProfileError.from_exception` wraps a plain exception. |
| `profile_error` | Default code for a bare `ProfileError`. |

## Python API

```python
from csv_profiler import profile_csv_text

summary = profile_csv_text("name,score\nalice,90\nbob,80\ncharlie,\n")
# {
#   "name": {"count": 3, "missing": 0, "unique": 3},
#   "score": {"count": 3, "missing": 1, "unique": 2, "min": 80.0, "max": 90.0, "mean": 85.0},
# }
```

For each column, `count` is the number of data rows, `missing` is the number of empty or configured missing tokens (case-insensitive, stripped), and `unique` is the number of distinct non-missing stripped values. When every non-missing value parses as a finite float, `min`, `max`, and `mean` (rounded to 4 decimals via `MEAN_PRECISION`, with `-0.0` normalized to `0.0`) are included; otherwise all three are omitted. Non-finite floats (`nan`, `inf`, `-inf`) count as non-numeric. In `strict_numeric=True` mode the first non-numeric cell raises `ProfileError` with the 1-based physical line number and column name.

| Function / Class | Module | Description |
| --- | --- | --- |
| `profile_stream(stream, ...)` | `csv_profiler.core` | Profile any text stream row by row. |
| `profile_csv_text(text, ...)` | `csv_profiler.core` | Profile CSV text with streaming aggregation. |
| `profile_csv_path(path, encoding="utf-8", ...)` | `csv_profiler.core` | Stream and profile a CSV file on disk. |
| `profile_columns(columns, ...)` | `csv_profiler.core` | Profile already-parsed `{column: [values]}` data. |
| `select_columns` / `normalize_column_selection` | `csv_profiler.core` | Validate and order column selections. |
| `parse_csv_text(text, delimiter=",", ...)` | `csv_profiler.io` | Parse CSV text into `{column: [stripped values]}`. |
| `read_csv_path(path, encoding="utf-8", ...)` | `csv_profiler.io` | Read a CSV file and parse its columns in memory. |
| `StreamingCsvReader` | `csv_profiler.io` | Row-by-row CSV reader with header validation. |
| `validate_delimiter` / `validate_encoding` | `csv_profiler.io` | Validate delimiter and codec name. |
| `compute_column_stats(values, ...)` | `csv_profiler.stats` | Compute the stats dict for a single column. |
| `ColumnAccumulator` / `StreamingProfiler` | `csv_profiler.stats` | Reusable incremental accumulation primitives. |
| `normalize_missing_values(tokens)` | `csv_profiler.stats` | Normalize custom missing tokens (stripped, lowercased). |
| `format_report(report, output_format="text")` | `csv_profiler.cli` | Render a report as CSV text or JSON. |
| `format_error(error, output_format="text")` | `csv_profiler.cli` | Render a `ProfileError` for stderr. |
| `build_parser()` / `run_cli(argv=None, ...)` / `main()` | `csv_profiler.cli` | Build the CLI parser or run the CLI programmatically. |
| `ProfileError` | `csv_profiler.errors` | Structured error with `.line`, `.column`, `.code`, `.to_dict()`. |

Constants: `BASE_STAT_KEYS`, `NUMERIC_STAT_KEYS`, `MEAN_PRECISION`, `DEFAULT_ENCODING`, `DEFAULT_DELIMITER`, `DEFAULT_MISSING_VALUES`, `__version__` — all re-exported by `csv_profiler` and `profiler.py` (except `__version__` in `csv_profiler.core.__all__`).

Streaming example with custom options:

```python
from csv_profiler import profile_stream, ProfileError

with open("large.csv", encoding="utf-8", newline="") as handle:
    try:
        summary = profile_stream(
            handle,
            delimiter=";",
            missing_values=["N/A", "null"],
            has_header=True,
            columns=["name", "score"],
        )
    except ProfileError as error:
        print(error.to_dict())
```

`run_cli` can be called in-process with explicit streams for testing or embedding:

```python
import io
from csv_profiler import run_cli

out, err = io.StringIO(), io.StringIO()
status = run_cli(["data.csv", "--json"], stdout=out, stderr=err)
```

## Performance and memory

`profile_csv_path` and `profile_stream` consume one row at a time via `csv.reader` and feed each cell into a `ColumnAccumulator`. Per column, the retained state is limited to:

- `count` and `missing` counters,
- a `unique` set of distinct non-missing stripped values,
- `min` / `max` extremes and a Neumaier-compensated running sum (plus compensation term) for `mean`.

Memory is therefore **O(distinct values across selected columns)**, not O(rows): file size does not grow the working set, but high-cardinality columns (e.g. IDs, timestamps) dominate memory. Numeric means use Neumaier compensated summation to avoid precision loss when large values precede small deltas. `parse_csv_text` and `read_csv_path` are intentionally in-memory helpers that return `{column: [values]}`; use them only for small inputs or when the raw cell values are needed.

Parsing overhead is dominated by Python's standard-library `csv` module; streaming avoids an extra full-file string allocation and a second pass over rows. Selecting a subset of columns with `--columns` reduces both per-row work and distinct-value memory.

## Run tests

```bash
python -m unittest discover -v
```

The suite (52 tests in `test_profiler.py`) uses only `unittest` and temporary directories created by `tempfile.TemporaryDirectory`, requiring no external fixtures or network access. Quick CLI smoke check:

```bash
python profiler.py --version
```

## License

MIT — see [LICENSE](LICENSE). Maintained by @Maxwell Patton.
