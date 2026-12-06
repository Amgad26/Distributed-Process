# ResultsEngine Interface Specification

This document defines the exact methods and data structures `ResultsScreen` expects from `ResultsEngine`.

---

## 1. Required Methods on `ResultsEngine`

`ResultsScreen` calls three methods on `results_engine`:

* **`load_history()`** — Returns a `list` of past experiment dictionaries.
* **`load_chart(chart_name)`** — Returns a `dict` for one of the four chart keys:
  * `"report_time"`
  * `"speedup"`
  * `"chunk_size"`
  * `"report_timeline"`
* **`export_csv(path)`** — Writes the experiment history to the CSV file path chosen by the user.

---

## 2. Expected Data Shapes

### A. `load_history()`
Returns a `list` of `dict`s ordered **oldest-to-newest** (`ResultsScreen` reverses the list to display the newest runs first).

Each experiment dictionary must include these keys:

| Key | Type | Example | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `int` or `str` | `4913` | Unique experiment ID |
| `timestamp` | `str` | `"2026-12-05 22:48:24"` | Formatted date/time string |
| `mode` | `str` | `"Sequential"` | `"Sequential"`, `"Multi-core"`, or `"Distributed"` |
| `points` | `int` | `1000` | Number of dataset points |
| `workers` | `int` | `4` | Number of workers used |
| `chunk_size` | `int` or `None` | `250` | Displays as `"-"` if `None` |
| `total_time` | `float` | `0.192` | Total execution time in seconds |
| `peak_ram_mb` | `float` | `192.2` | Peak memory usage in MB |
| `iterations` | `int` or `None` | `19` | Displays as `"-"` if `None` |
| `centroids` | `list` or `None` | `list of pairs` | Doesn't get displayed, only used for the checks |

*(Extra fields such as `clusters`, `seed`, `centroids`, `scheduling`, `load_balancing`, `fault_tolerance`, `tasks_completed`, and `tasks_failed` are safe to include and will be ignored by the table.)*

---

### B. `load_chart("report_time")` — Chart 1: Execution Time by Mode

```python
{
    "rows": [
        {"label": "Sequential", "time": 0.192},
        {"label": "Multi-core", "time": 0.085},
        {"label": "Distributed", "time": 0.140},
    ]
}
```

* **`rows`**: `list` of `dict`s, each containing:
  * `"label"` (`str`): Mode name.
  * `"time"` (`float` or `None`): Execution time in seconds.

---

### C. `load_chart("speedup")` — Chart 2: Speedup & Efficiency

```python
{
    "mode": "Multi-core",
    "points": 1000,
    "chunk_size": 250,
    "baseline_workers": 1,
    "rows": [
        {"workers": 1, "speedup": 1.0, "efficiency": 1.0},
        {"workers": 2, "speedup": 1.75, "efficiency": 0.875},
        {"workers": 4, "speedup": 2.26, "efficiency": 0.565},
    ],
}
```

* **Top-level keys**:
  * `"mode"` (`str`)
  * `"points"` (`int`)
  * `"chunk_size"` (`int` or `None`)
  * `"baseline_workers"` (`int`, optional — defaults to `1`)
* **`rows`**: `list` of `dict`s, each containing:
  * `"workers"` (`int`, must be `> 0`)
  * `"speedup"` (`float`)
  * `"efficiency"` (`float`, optional — calculated as `speedup / workers` if omitted)

---

### D. `load_chart("chunk_size")` — Chart 3: Effect of Chunk Size

```python
{
    "mode": "Multi-core",
    "workers": 4,
    "points": 1000,
    "rows": [
        {"chunk_size": 100, "time": 0.160},
        {"chunk_size": 500, "time": 0.085},
        {"chunk_size": 1000, "time": 0.092},
    ],
}
```

* **Top-level keys**:
  * `"mode"` (`str`)
  * `"workers"` (`int` or `None`)
  * `"points"` (`int`)
* **`rows`**: `list` of `dict`s, each containing:
  * `"chunk_size"` (`int`)
  * `"time"` (`float`)

---

### E. `load_chart("report_timeline")` — Chart 4: Worker Timeline

```python
{
    "mode": "Multi-core",
    "workers": 4,
    "rows": [
        [1, "W1", 0.00, 0.03, "done"],
        [2, "W2", 0.00, 0.04, "done"],
        [3, "W3", 0.01, 0.03, "failed"],
    ],
}
```

* **Top-level keys**:
  * `"mode"` (`str`)
  * `"workers"` (`int`)
* **`rows`**: `list` of 5-item lists/tuples `[task_id, worker_name, start_time, end_time, status]`:
  * `task_id` (`int` or `str`)
  * `worker_name` (`str`): e.g., `"W1"`, `"W2"` (if another naming format is used, align on worker sorting).
  * `start_time` (`float`): Start timestamp/offset in seconds.
  * `end_time` (`float`): End timestamp/offset in seconds.
  * `status` (`str`): `"done"` renders in primary color; any other value renders in danger/red.

---

### F. `export_csv(path)`

* **`path`** (`str`): File path where the CSV should be saved.
* Does not require a return value.
