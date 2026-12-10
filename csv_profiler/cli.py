"""Result formatting and command-line interface for :mod:`csv_profiler`."""

from __future__ import annotations

import argparse
import csv
import io
import sys
from typing import Any, Mapping, Optional, Sequence, TextIO

from .core import profile_csv_text
from .io import DEFAULT_ENCODING
from .stats import BASE_STAT_KEYS, NUMERIC_STAT_KEYS


