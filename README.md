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

For each column, the report contains `count` (data rows), `missing` (empty or configured missing tokens), and `unique` (distinct non-empty, non-missing values, stripped). When every non-empty, non-missing value parses as a finite float, `min`, `max`, and `mean` (rounded to 4 decimals) are included as well. `strict_numeric=True` raises `ProfileError` with the 1-based physical line number and column name on the first non-numeric cell.

## API

`csv_profiler` (and `profiler.py`) exposes:

```python
from csv_profiler import profile_csv_text

summary = profile_csv_text("name,score\nalice,90\nbob,80\ncharlie,\n")
# {
#   "name": {"count": 3, "missing": 0, "unique": 3},
#   "score": {"count": 3, "missing": 1, "unique": 2, "min": 80.0, "max": 90.0, "mean": 85.0},
# }
```

Additional public helpers:

| Function / Class | Module | Description |
| --- | --- | --- |
| `parse_csv_text(text, delimiter=",", ...)` | `csv_profiler.io` | Parse CSV text into `{column: [stripped values]}`. |
| `read_csv_path(path, encoding="utf-8", ...)` | `csv_profiler.io` | Read a CSV file and parse its columns in memory. |
| `compute_column_stats(values, ...)` | `csv_profiler.stats` | Compute the stats dict for a single column. |
| `ColumnAccumulator` / `StreamingProfiler` | `csv_profiler.stats` | Reusable constant-memory accumulation primitives. |
| `normalize_missing_values(tokens)` | `csv_profiler.stats` | Normalize custom missing-value tokens (stripped, lowercased). |
| `profile_columns(columns, ...)` | `csv_profiler.core` | Profile already-parsed column data. |
| `profile_stream(stream, ...)` | `csv_profiler.core` | Profile any text stream row by row. |
| `profile_csv_text(text, ...)` | `csv_profiler.core` | Parse and profile CSV text with streaming aggregation. |
| `profile_csv_path(path, encoding="utf-8", ...)` | `csv_profiler.core` | Stream and profile a CSV file on disk. |
| `format_report(report, output_format="text")` | `csv_profiler.cli` | Render a report as CSV text or JSON. |
| `format_error(error, output_format="text")` | `csv_profiler.cli` | Render a `ProfileError` for stderr. |
| `ProfileError` | `csv_profiler.errors` | Structured error carrying `.line`, `.column`, `.code`, `.to_dict()`. |
| `build_parser()` / `run_cli(argv=None, ...)` / `main()` | `csv_profiler.cli` | Build the CLI parser / run the CLI programmatically. |

Constants: `BASE_STAT_KEYS`, `NUMERIC_STAT_KEYS`, `MEAN_PRECISION`, `DEFAULT_ENCODING`, `DEFAULT_DELIMITER`, `DEFAULT_MISSING_VALUES`.

## CLI

Running `python profiler.py` or `python -m csv_profiler` with no arguments produces no output and exits with status 0 (baseline no-op compatibility).

Pass a file path to print a CSV-formatted report; pass `-` to read from stdin:

```bash
python profiler.py data.csv
python -m csv_profiler data.csv --encoding utf-8
python profiler.py - < data.csv
```

### Options

| Option | Default | Description |
| --- | --- | --- |
| `--format {text,json}` | `text` | CSV table (default) or machine-readable JSON report. |
| `--delimiter CHAR` | `,` | Single-character CSV field delimiter. |
| `--encoding ENCODING` | `utf-8` | Text encoding for the input file. |
| `--missing-values TOKENS` | empty cells only | Comma-separated, case-insensitive tokens treated as missing (e.g. `N/A,null`). |
| `--strict-numeric` | off | Fail on the first non-missing cell that is not a finite number. |

Examples:

```bash
# JSON report for pipelines
python profiler.py data.csv --format json

# Semicolon-delimited Latin-1 file with custom missing tokens
python -m csv_profiler data.csv --delimiter ';' --encoding cp1252 --missing-values 'N/A,null'

# Strict numeric validation from stdin
cat data.csv | python profiler.py - --strict-numeric --format json
```

Errors are written to stderr and exit with status 1. In text mode they include the physical line number and column name when available (e.g. `error: line 3, column 'b': non-numeric value 'oops' in strict-numeric mode`); in JSON mode stderr contains `{"ok": false, "error": {"code": ..., "message": ..., "line": ..., "column": ...}}` (with `line`/`column` omitted when unknown).

## Run Tests

```bash
python -m unittest discover -v
```

## Author
Maintained by @Maxwell Patton.
