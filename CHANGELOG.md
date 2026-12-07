# Changelog

All notable changes to this project are documented in this file.

## [Unreleased] - 2026-12-09

### Added
- Baseline smoke tests for `profile_csv_text` covering empty input, header-only input, numeric and non-numeric columns, whitespace handling, and the current no-op CLI behavior.
- `CHANGELOG.md` to track project changes.

### Changed
- Unified the test command in `README.md` to `python -m unittest discover -v` and documented the public API and CLI behavior.
- Organized `.gitignore` rules for Python caches, virtual environments, editor temporary files, and build artifacts.
