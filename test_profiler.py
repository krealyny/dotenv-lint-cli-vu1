import csv
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import csv_profiler
from csv_profiler import (
    DEFAULT_DELIMITER,
    DEFAULT_ENCODING,
    DEFAULT_MISSING_VALUES,
    ProfileError,
    StreamingProfiler,
    compute_column_stats,
    format_error,
    format_report,
    normalize_missing_values,
    parse_csv_text,
    profile_columns,
    profile_csv_path,
    profile_csv_text,
    profile_stream,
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

    def test_non_finite_numeric_values_are_treated_as_text(self):
        summary = profile_csv_text("value\n1\ninf\n")
        self.assertEqual(summary["value"], {"count": 2, "missing": 0, "unique": 2})
        summary_nan = profile_csv_text("value\nnan\n")
        self.assertEqual(summary_nan["value"], {"count": 1, "missing": 0, "unique": 1})

    def test_short_rows_and_extra_fields_are_handled(self):
        summary = profile_csv_text("a,b\n1\n2,3,4\n")
        self.assertEqual(summary["a"]["count"], 2)
        self.assertEqual(summary["b"]["count"], 2)
        self.assertEqual(summary["b"]["missing"], 1)
        self.assertNotIn(None, summary)


class TestPackageLayers(unittest.TestCase):
    def test_parse_csv_text_and_profile_columns(self):
        columns = parse_csv_text("a,b\n 1 ,x\n, y \n")
        self.assertEqual(columns, {"a": ["1", ""], "b": ["x", "y"]})
        self.assertEqual(profile_columns(columns), profile_csv_text("a,b\n 1 ,x\n, y \n"))

    def test_compute_column_stats_directly(self):
        self.assertEqual(
            compute_column_stats([" 1 ", "", "3"]),
            {"count": 3, "missing": 1, "unique": 2, "min": 1.0, "max": 3.0, "mean": 2.0},
        )
        self.assertEqual(
            compute_column_stats([]), {"count": 0, "missing": 0, "unique": 0}
        )

    def test_profile_csv_path_reads_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.csv"
            path.write_text("a,b\n1,x\n2,y\n", encoding="utf-8")
            self.assertEqual(profile_csv_path(str(path)), profile_csv_text(path.read_text(encoding="utf-8")))

    def test_profile_csv_path_raises_for_missing_file(self):
        with self.assertRaises(OSError):
            profile_csv_path("definitely-missing-file.csv")

    def test_facade_reexports_public_api(self):
        import profiler

        for name in csv_profiler.__all__:
            self.assertTrue(hasattr(profiler, name), f"missing facade export: {name}")
            self.assertIs(getattr(profiler, name), getattr(csv_profiler, name))
        self.assertEqual(profiler.__all__, csv_profiler.__all__)

    def test_facade_matches_package_function(self):
        sample = "name,score\nalice,90\nbob,80\ncharlie,\n"
        self.assertEqual(legacy_profile_csv_text(sample), profile_csv_text(sample))


class TestFormattingAndCli(unittest.TestCase):
    def test_format_report_empty(self):
        self.assertEqual(format_report({}), "")

    def test_format_report_numeric_and_text_columns(self):
        report = profile_csv_text("name,score\nalice,90\nbob,80\n")
        output = format_report(report)
        rows = list(csv.DictReader(io.StringIO(output)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["column"], "name")
        self.assertEqual(rows[0]["count"], "2")
        self.assertEqual(rows[0]["mean"], "")
        self.assertEqual(rows[1]["column"], "score")
        self.assertEqual(rows[1]["mean"], "85.0")

    def test_format_report_text_only_omits_numeric_columns(self):
        output = format_report(profile_csv_text("label\nalpha\nbeta\n"))
        self.assertNotIn("min", output.splitlines()[0])
        self.assertIn("unique", output.splitlines()[0])

    def test_run_cli_no_args_is_noop(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(run_cli([], stdout=out, stderr=err), 0)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "")

    def test_run_cli_path_writes_formatted_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.csv"
            path.write_text("score\n1\n2\n", encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(run_cli([str(path)], stdout=out, stderr=err), 0)
            self.assertIn("score,2,0,2,1.0,2.0,1.5", out.getvalue())
            self.assertEqual(err.getvalue(), "")

    def test_run_cli_stdin(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(
            run_cli(["-"], stdout=out, stderr=err, stdin=io.StringIO("v\n1\n3\n")), 0
        )
        self.assertIn("v,2,0,2,1.0,3.0,2.0", out.getvalue())

    def test_run_cli_missing_file_returns_error(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(
            run_cli(["definitely-missing-file.csv"], stdout=out, stderr=err), 1
        )
        self.assertEqual(out.getvalue(), "")
        self.assertIn("error:", err.getvalue())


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

    def test_package_cli_matches_facade_cli(self):
        script = Path(__file__).with_name("profiler.py")
        sample = "value\n10\n20\n"
        direct = subprocess.run(
            [sys.executable, str(script), "-"],
            input=sample,
            capture_output=True,
            text=True,
            check=False,
        )
        as_module = subprocess.run(
            [sys.executable, "-m", "csv_profiler", "-"],
            input=sample,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(direct.returncode, 0)
        self.assertEqual(as_module.returncode, 0)
        self.assertEqual(direct.stdout, as_module.stdout)
        self.assertIn("value,2,0,2,10.0,20.0,15.0", direct.stdout)


if __name__ == "__main__":
    unittest.main()
