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
from csv_profiler.core import _ProfilePipeline, _run_pipeline
from csv_profiler.stats import ColumnAccumulator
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


class TestStreamingAggregation(unittest.TestCase):
    def test_streaming_profiler_matches_batch_report(self):
        sample = "name,score\nalice,90\nbob,80\ncharlie,\n"
        profiler = StreamingProfiler()
        header = ["name", "score"]
        profiler.set_columns(header)
        positions = {name: i for i, name in enumerate(header)}
        for line, row in [(2, ["alice", "90"]), (3, ["bob", "80"]), (4, ["charlie", ""])]:
            profiler.add_row(row, positions=positions, line=line)
        self.assertEqual(profiler.report(), profile_csv_text(sample))

    def test_profile_stream_accepts_file_like_input(self):
        report = profile_stream(io.StringIO("a,b\n1,x\n2,\n"))
        self.assertEqual(report["a"]["mean"], 1.5)
        self.assertEqual(report["b"]["missing"], 1)
        self.assertEqual(report["b"]["unique"], 1)

    def test_compensated_sum_stays_accurate_for_large_values(self):
        values = ["1000000000"] * 3 + ["1", "2"]
        info = compute_column_stats(values)
        expected = round(math.fsum(float(v) for v in values) / len(values), 4)
        self.assertEqual(info["mean"], expected)
        self.assertEqual(info["min"], 1.0)
        self.assertEqual(info["max"], 1000000000.0)

    def test_compensated_sum_keeps_small_delta_after_large_values(self):
        values = ["1000000000.0"] + ["0.1"] * 10
        info = compute_column_stats(values)
        expected = round(math.fsum(float(v) for v in values) / len(values), 4)
        self.assertEqual(info["mean"], expected)

    def test_streaming_handles_many_rows_without_storing_values(self):
        profiler = StreamingProfiler()
        profiler.set_columns(["v"])
        for i in range(1, 20001):
            profiler.add_value("v", str(i), line=i + 1)
        info = profiler.report()["v"]
        self.assertEqual(info, {
            "count": 20000,
            "missing": 0,
            "unique": 20000,
            "min": 1.0,
            "max": 20000.0,
            "mean": 10000.5,
        })

    def test_defaults_and_normalize_missing_values(self):
        self.assertIn("", DEFAULT_MISSING_VALUES)
        self.assertEqual(normalize_missing_values([" N/A ", "null", "", "  "]),
                         frozenset({"", "n/a", "null"}))
        self.assertEqual(DEFAULT_DELIMITER, ",")
        self.assertEqual(DEFAULT_ENCODING, "utf-8")


class TestMissingValuesAndStrictNumeric(unittest.TestCase):
    def test_custom_missing_values_are_case_insensitive(self):
        sample = "value\n1\nN/A\nnull\n 2 \n"
        report = profile_csv_text(sample, missing_values=["n/a", "NULL"])
        self.assertEqual(report["value"], {
            "count": 4,
            "missing": 2,
            "unique": 2,
            "min": 1.0,
            "max": 2.0,
            "mean": 1.5,
        })

    def test_missing_values_apply_to_profile_columns_and_path(self):
        self.assertEqual(
            profile_columns({"v": ["1", "NA", "3"]}, missing_values=["na"])["v"]["mean"],
            2.0,
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.csv"
            path.write_text("v\n1\nNA\n3\n", encoding="utf-8")
            self.assertEqual(
                profile_csv_path(str(path), missing_values=["na"])["v"]["missing"], 1
            )

    def test_strict_numeric_reports_line_and_column(self):
        sample = "a,b\n1,10\n2,oops\n3,30\n"
        with self.assertRaises(ProfileError) as ctx:
            profile_csv_text(sample, strict_numeric=True)
        err = ctx.exception
        self.assertEqual(err.code, "strict_numeric")
        self.assertEqual(err.line, 3)
        self.assertEqual(err.column, "b")
        self.assertIn("line 3", str(err))
        self.assertIn("column 'b'", str(err))
        self.assertEqual(err.to_dict(), {
            "code": "strict_numeric",
            "message": "non-numeric value 'oops' in strict-numeric mode",
            "line": 3,
            "column": "b",
        })

    def test_strict_numeric_allows_missing_and_finite_numbers(self):
        sample = "v\n1\nNA\n-2.5\n"
        report = profile_csv_text(sample, missing_values=["na"], strict_numeric=True)
        self.assertEqual(report["v"]["missing"], 1)
        self.assertEqual(report["v"]["mean"], -0.75)

    def test_strict_numeric_rejects_non_finite_values(self):
        with self.assertRaises(ProfileError):
            compute_column_stats(["1", "inf"], strict_numeric=True)

    def test_strict_numeric_on_profile_stream_reports_line(self):
        with self.assertRaises(ProfileError) as ctx:
            profile_stream(io.StringIO("v\n1\nbad\n"), strict_numeric=True)
        self.assertEqual(ctx.exception.line, 3)
        self.assertEqual(ctx.exception.column, "v")


class TestDelimiterEncodingAndErrors(unittest.TestCase):
    def test_custom_delimiter(self):
        sample = "a;b\n1;x\n2;y\n"
        self.assertEqual(
            profile_csv_text(sample, delimiter=";"),
            {
                "a": {"count": 2, "missing": 0, "unique": 2, "min": 1.0, "max": 2.0, "mean": 1.5},
                "b": {"count": 2, "missing": 0, "unique": 2},
            },
        )
        self.assertEqual(parse_csv_text("a|b\n1|2\n", delimiter="|"),
                         {"a": ["1"], "b": ["2"]})

    def test_invalid_delimiter_rejected(self):
        for bad in ("", "ab", "\n", "\r"):
            with self.assertRaises(ProfileError) as ctx:
                profile_csv_text("a,b\n1,2\n", delimiter=bad)
            self.assertEqual(ctx.exception.code, "invalid_delimiter")
            with self.assertRaises(ProfileError):
                profile_stream(io.StringIO("a,b\n"), delimiter=bad)

    def test_duplicate_column_names_report_line_and_column(self):
        with self.assertRaises(ProfileError) as ctx:
            profile_csv_text("a,b,a\n1,2,3\n")
        err = ctx.exception
        self.assertEqual(err.code, "duplicate_column")
        self.assertEqual(err.line, 1)
        self.assertEqual(err.column, "a")
        self.assertIn("line 1", str(err))

    def test_empty_header_cells_are_skipped(self):
        self.assertEqual(profile_csv_text(",a,\n,1,\n")["a"],
                         {"count": 1, "missing": 0, "unique": 1,
                          "min": 1.0, "max": 1.0, "mean": 1.0})

    def test_ragged_columns_rejected(self):
        with self.assertRaises(ProfileError) as ctx:
            profile_columns({"a": ["1", "2"], "b": ["3"]})
        self.assertEqual(ctx.exception.code, "ragged_columns")

    def test_non_utf8_encoding_via_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cp1252.csv"
            path.write_bytes("name,city\nJosé,München\n".encode("cp1252"))
            report = profile_csv_path(str(path), encoding="cp1252")
            self.assertEqual(report["name"]["unique"], 1)
            self.assertEqual(report["city"]["count"], 1)

    def test_profile_error_to_dict(self):
        self.assertEqual(
            ProfileError("plain failure").to_dict(),
            {"code": "profile_error", "message": "plain failure"},
        )


class TestCliFormatsAndOptions(unittest.TestCase):
    def test_format_report_json_and_invalid(self):
        report = profile_csv_text("name,score\nalice,90\n")
        parsed = json.loads(format_report(report, output_format="json"))
        self.assertEqual(parsed, report)
        with self.assertRaises(ProfileError) as ctx:
            format_report(report, output_format="xml")
        self.assertEqual(ctx.exception.code, "invalid_format")

    def test_format_error_text_and_json(self):
        err = ProfileError("non-numeric value 'x'", line=3, column="b", code="strict_numeric")
        self.assertEqual(format_error(err), "error: line 3, column 'b': non-numeric value 'x'\n")
        self.assertEqual(
            json.loads(format_error(err, output_format="json")),
            {"ok": False, "error": err.to_dict()},
        )

    def test_cli_json_output_for_file_and_stdin(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.csv"
            path.write_text("v\n1\n3\n", encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(run_cli([str(path), "--format", "json"], stdout=out, stderr=err), 0)
            self.assertEqual(json.loads(out.getvalue()), profile_csv_text("v\n1\n3\n"))
            self.assertEqual(err.getvalue(), "")
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(
            run_cli(["-", "--format", "json"], stdout=out, stderr=err,
                    stdin=io.StringIO("v\n2\n4\n")),
            0,
        )
        self.assertEqual(json.loads(out.getvalue())["v"]["mean"], 3.0)

    def test_cli_delimiter_and_encoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "semi.csv"
            path.write_bytes("name;city\nJosé;München\n".encode("cp1252"))
            out, err = io.StringIO(), io.StringIO()
            status = run_cli(
                [str(path), "--delimiter", ";", "--encoding", "cp1252"],
                stdout=out, stderr=err,
            )
            self.assertEqual(status, 0)
            self.assertIn("name,1,0,1", out.getvalue())
            self.assertIn("city,1,0,1", out.getvalue())

    def test_cli_missing_values(self):
        out, err = io.StringIO(), io.StringIO()
        status = run_cli(
            ["-", "--missing-values", "N/A,null"],
            stdout=out, stderr=err,
            stdin=io.StringIO("v\n1\nN/A\nnull\n3\n"),
        )
        self.assertEqual(status, 0)
        self.assertIn("v,4,2,2,1.0,3.0,2.0", out.getvalue())

    def test_cli_strict_numeric_text_error(self):
        out, err = io.StringIO(), io.StringIO()
        status = run_cli(
            ["-", "--strict-numeric"],
            stdout=out, stderr=err,
            stdin=io.StringIO("a,b\n1,10\n2,oops\n"),
        )
        self.assertEqual(status, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("line 3", err.getvalue())
        self.assertIn("column 'b'", err.getvalue())

    def test_cli_strict_numeric_json_error(self):
        out, err = io.StringIO(), io.StringIO()
        status = run_cli(
            ["-", "--strict-numeric", "--format", "json"],
            stdout=out, stderr=err,
            stdin=io.StringIO("a,b\n1,10\n2,oops\n"),
        )
        self.assertEqual(status, 1)
        self.assertEqual(out.getvalue(), "")
        payload = json.loads(err.getvalue())
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["line"], 3)
        self.assertEqual(payload["error"]["column"], "b")
        self.assertEqual(payload["error"]["code"], "strict_numeric")

    def test_cli_json_error_for_missing_file_and_bad_delimiter(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(
            run_cli(["definitely-missing-file.csv", "--format", "json"],
                    stdout=out, stderr=err),
            1,
        )
        payload = json.loads(err.getvalue())
        self.assertEqual(payload["error"]["code"], "input_error")

        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(
            run_cli(["-", "--delimiter", ";;", "--format", "json"],
                    stdout=out, stderr=err, stdin=io.StringIO("a\n1\n")),
            1,
        )
        self.assertEqual(json.loads(err.getvalue())["error"]["code"], "invalid_delimiter")

    def test_cli_json_error_for_duplicate_columns(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(
            run_cli(["-", "--format", "json"],
                    stdout=out, stderr=err, stdin=io.StringIO("a,a\n1,2\n")),
            1,
        )
        payload = json.loads(err.getvalue())["error"]
        self.assertEqual(payload["code"], "duplicate_column")
        self.assertEqual(payload["line"], 1)
        self.assertEqual(payload["column"], "a")

    def test_cli_stdin_bom_is_ignored(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(
            run_cli(["-", "--format", "json"], stdout=out, stderr=err,
                    stdin=io.StringIO("\ufeffv\n1\n2\n")),
            0,
        )
        self.assertEqual(json.loads(out.getvalue())["v"]["mean"], 1.5)

    def test_cli_subprocess_json_and_strict_options(self):
        script = Path(__file__).with_name("profiler.py")
        result = subprocess.run(
            [sys.executable, str(script), "-", "--format", "json",
             "--delimiter", ";", "--missing-values", "N/A", "--strict-numeric"],
            input="a;b\n1;N/A\n2;3\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["b"]["mean"], 3.0)

        bad = subprocess.run(
            [sys.executable, "-m", "csv_profiler", "-", "--format", "json",
             "--strict-numeric"],
            input="v\n1\noops\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stderr)["error"]["line"], 3)


if __name__ == "__main__":
    unittest.main()
