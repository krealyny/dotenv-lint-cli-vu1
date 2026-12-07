# dotenv-lint-cli-vu1

Lightweight Python standard-library utility to profile CSV datasets (missing counts, distinct values, min/max/mean).

## API

`profiler.py` exposes a single public function:

```python
from profiler import profile_csv_text

summary = profile_csv_text("name,score\nalice,90\nbob,80\ncharlie,\n")
# {
#   "name": {"count": 3, "missing": 0, "unique": 3},
#   "score": {"count": 3, "missing": 1, "unique": 2, "min": 80.0, "max": 90.0, "mean": 85.0},
# }
```

For each column, the report contains `count` (data rows), `missing` (empty or whitespace-only cells), and `unique` (distinct non-empty values, stripped). When every non-empty value parses as a float, `min`, `max`, and `mean` (rounded to 4 decimals) are included as well.

## CLI

There is no command-line entrypoint in `profiler.py` at this baseline: invoking `python profiler.py` performs no action and exits with status 0. Use the function directly or import it from Python code.

## Run Tests

```bash
python -m unittest discover -v
```

## Author
Maintained by @Maxwell Patton.
