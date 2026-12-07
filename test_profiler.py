import subprocess
import sys
import unittest
from pathlib import Path

from profiler import profile_csv_text


class TestCsvProfiler(unittest.TestCase):
    def test_profile_numeric_and_missing(self):
        sample = "name,score\nalice,90\nbob,80\ncharlie,\n"
        summary = profile_csv_text(sample)
        self.assertEqual(summary["name"]["unique"], 3)
        self.assertEqual(summary["score"]["missing"], 1)
        self.assertEqual(summary["score"]["mean"], 85.0)


if __name__ == "__main__":
    unittest.main()
