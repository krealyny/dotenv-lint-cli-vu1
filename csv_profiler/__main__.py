"""Allow ``python -m csv_profiler`` to invoke :func:`csv_profiler.cli.main`.

All CLI behavior lives in :mod:`csv_profiler.cli`; this module only forwards
the entrypoint so ``python -m csv_profiler``, ``python -m csv_profiler.cli``,
and ``python profiler.py`` share one call chain.
"""

from __future__ import annotations

from .cli import main

__all__ = ["main"]

if __name__ == "__main__":
    raise SystemExit(main())
