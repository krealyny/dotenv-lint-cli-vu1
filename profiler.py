"""Compatibility facade for :mod:`csv_profiler`.

``profiler.py`` forwards all public exports and CLI execution to the
``csv_profiler`` package; the canonical implementation and ``__all__`` live in
``csv_profiler/__init__.py``.
"""

from __future__ import annotations

from csv_profiler import *  # noqa: F401,F403 - re-export the authoritative public API
from csv_profiler import __all__, __version__, cli as _cli

if __name__ == "__main__":
    raise SystemExit(_cli.main())
