import csv
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import csv_profiler
from csv_profiler import (
    compute_column_stats,
    format_report,
    parse_csv_text,
    profile_columns,
    profile_csv_path,
    profile_csv_text,
    run_cli,
)
from profiler import profile_csv_text as legacy_profile_csv_text


class TestCsvProfiler(unittest.TestCase):
    def test_profile_numeric_and_missing(self):
        sample = "name,score\nalice,90\nbob,80\ncharlie,\n"
        summary = profile_csv_text(sample)
        self.assertEqual(summary["name"]["unique"], 3)
        self.assertEqual(summary["score"]["missing"], 1)
        self.assertEqual(summary["score"]["mean"], 85.0)

    def test_empty_input_returns_empty_report(self):
        self.assertEqual(profile_csv_text(""), {})
        self.assertEqual(profile_csv_text("   \n"), {})

    def test_header_only_input_has_zero_rows(self):
        summary = profile_csv_text("name,score\n")
        self.assertEqual(
            summary,
            {
                "name": {"count": 0, "missing": 0, "unique": 0},
                "score": {"count": 0, "missing": 0, "unique": 0},
            },
        )

    def test_non_numeric_column_omits_numeric_stats(self):
        summary = profile_csv_text("label\nalpha\nbeta\nalpha\n")
        self.assertEqual(
            summary["label"], {"count": 3, "missing": 0, "unique": 2}
        )
        self.assertNotIn("mean", summary["label"])

    def test_whitespace_and_mixed_column_omits_numeric_stats(self):
        summary = profile_csv_text("value\n 1 \n  \n2\n")
        self.assertEqual(
            summary["value"],
            {"count": 3, "missing": 1, "unique": 2, "min": 1.0, "max": 2.0, "mean": 1.5},
        )
        summary_mixed = profile_csv_text("value\n1\nn/a\n")
        self.assertNotIn("min", summary_mixed["value"])


class TestCliBaseline(unittest.TestCase):
    def test_module_has_no_cli_output(self):
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("profiler.py"))],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
