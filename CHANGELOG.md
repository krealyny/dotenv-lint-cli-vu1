# Changelog

All notable changes to this project are documented in this file, grouped by development milestone. Entries summarize compatibility guarantees and behavior changes alongside added functionality.

## [Milestone 8/8: Documentation and release hygiene] - 2026-12-26

### Changed
- Rewrote `README.md` as the definitive usage guide: requirements and standard-library-only installation, module structure, all CLI launchers, verified text/JSON example output, complete option table, error codes and exit statuses, Python API reference, streaming performance/memory characteristics, and test commands.
- Reorganized `CHANGELOG.md` by milestone so compatibility guarantees and behavior changes are easy to audit before release.
- Reviewed `.gitignore` for caches (`__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.coverage`), build artifacts (`dist/`, `build/`, `*.egg-info/`, `pip-wheel-metadata/`), virtual environments, and temporary test/log files (`*.tmp`, `*.log`, `*.bak`, `.env*`).

### Compatibility
- No runtime API or CLI behavior changes; `__version__` remains `1.0.0` and `profiler.py` continues to re-export the `csv_profiler` public API.
- Verified the full suite (`python -m unittest discover -v`): 52 tests pass.

## [Milestones 3-7/8: Streaming, validation, and structured errors] - 2026-12-22

### Added
- Streaming aggregation primitives: `ColumnAccumulator`, `StreamingProfiler`, `StreamingCsvReader`, `profile_stream`, and `normalize_missing_values`; `profile_csv_path` now streams rows from disk without loading the whole CSV.
- Structured `ProfileError` with `.line`, `.column`, `.code`, `.to_dict()`, and `from_exception`, plus `format_error` for text and machine-readable JSON stderr output.
- CLI options: `--format {text,json}`, `--delimiter`, `--encoding`, `--missing-values`, and `--strict-numeric`, with line/column error reporting for duplicate headers, invalid delimiters, CSV syntax errors, and strict numeric failures.
- JSON output mode (`--format json`) emitting the report to stdout and structured error objects to stderr.
- `DEFAULT_DELIMITER` and `DEFAULT_MISSING_VALUES` constants, re-exported by `csv_profiler` and `profiler.py`.
- 30 new unit tests covering streaming accuracy, compensated summation, custom missing tokens, delimiters, encodings, strict numeric validation, JSON/text formatting, and CLI subprocess behavior.

### Behavior changes
- `stats.py` replaces list-based numeric aggregation with Neumaier-compensated running sums; memory no longer scales with row count (it scales with distinct non-missing values instead), and `-0.0` is normalized to `0.0`.
- `io.py` and `core.py` validate delimiters/encodings, reject duplicate column names, and propagate structured line/column errors; `parse_csv_text` and `read_csv_path` retain in-memory behavior with optional new parameters.
- `format_report` accepts `output_format="text"` or `"json"`; CLI stdin strips a leading UTF-8 BOM.
- `README.md` documents streaming behavior, the expanded API, and all new CLI options with examples.

### Compatibility
- Existing calls to `profile_csv_text`, `parse_csv_text`, `read_csv_path`, `compute_column_stats`, and `profile_columns` keep their original signatures and return shapes, with new keyword-only options defaulting to prior behavior.
- Reports keep the `count` / `missing` / `unique` keys; `min` / `max` / `mean` are still omitted for non-numeric columns and rounded to 4 decimals.

## [Milestone 2/8: Package split and CLI] - 2026-12-11

### Added
- `csv_profiler` package split into focused modules: `io.py` (CSV parsing/reading), `stats.py` (column statistics), `core.py` (orchestration), `cli.py` (formatting and command-line interface), `__init__.py` (public API), and `__main__.py` (`python -m csv_profiler`).
- `profile_csv_path`, `profile_columns`, `format_report`, `run_cli`, `main`, `build_parser`, `parse_csv_text`, `read_csv_path`, `compute_column_stats`, and stat/encoding constants exported from `csv_profiler`.
- CLI support for profiling a file path or stdin (`-`), with CSV-formatted output and error handling returning exit status 1 on unreadable input.
- Unit tests covering package layers, facade re-export identity, report formatting, CLI paths/stdin/error handling, non-finite numeric values, and ragged CSV rows.

### Behavior changes
- `profiler.py` is now a compatibility facade that re-exports the original function and all package exports, and delegates CLI execution to `csv_profiler.cli.run_cli`; `python profiler.py` with no arguments remains a silent no-op.
- `README.md` documents the new module structure, migration guidance from `profiler.py`, the expanded public API, and CLI usage.

### Compatibility
- `from profiler import profile_csv_text` and `python profiler.py` continue to work, with `profiler.py` re-exporting the identical function objects from `csv_profiler`.

## [Milestone 1/8: Baseline] - 2026-12-09

### Added
- Baseline smoke tests for `profile_csv_text` covering empty input, header-only input, numeric and non-numeric columns, whitespace handling, and the current no-op CLI behavior.
- `CHANGELOG.md` to track project changes.

### Behavior changes
- Unified the test command in `README.md` to `python -m unittest discover -v` and documented the public API and CLI behavior.
- Organized `.gitignore` rules for Python caches, virtual environments, editor temporary files, and build artifacts.

### Compatibility
- Initial documented baseline: `profile_csv_text` returns `{column: {count, missing, unique[, min, max, mean]}}`; CLI without arguments exits 0 with no output.
