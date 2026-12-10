# Changelog

All notable changes to this project are documented in this file.

## [Unreleased] - 2026-12-11

### Added
- `csv_profiler` package split into focused modules: `io.py` (CSV parsing/reading), `stats.py` (column statistics), `core.py` (orchestration), `cli.py` (formatting and command-line interface), `__init__.py` (public API), and `__main__.py` (`python -m csv_profiler`).
- `profile_csv_path`, `profile_columns`, `format_report`, `run_cli`, `main`, `build_parser`, `parse_csv_text`, `read_csv_path`, `compute_column_stats`, and stat/encoding constants exported from `csv_profiler`.
- CLI support for profiling a file path or stdin (`-`), with CSV-formatted output and error handling returning exit status 1 on unreadable input.
- Unit tests covering package layers, facade re-export identity, report formatting, CLI paths/stdin/error handling, non-finite numeric values, and ragged CSV rows.

### Changed
- `profiler.py` is now a compatibility facade that re-exports the original function and all package exports, and delegates CLI execution to `csv_profiler.cli.run_cli`; `python profiler.py` with no arguments remains a silent no-op.
- `README.md` documents the new module structure, migration guidance from `profiler.py`, the expanded public API, and CLI usage.

## [Unreleased] - 2026-12-09

### Added
- Baseline smoke tests for `profile_csv_text` covering empty input, header-only input, numeric and non-numeric columns, whitespace handling, and the current no-op CLI behavior.
- `CHANGELOG.md` to track project changes.

### Changed
- Unified the test command in `README.md` to `python -m unittest discover -v` and documented the public API and CLI behavior.
- Organized `.gitignore` rules for Python caches, virtual environments, editor temporary files, and build artifacts.
