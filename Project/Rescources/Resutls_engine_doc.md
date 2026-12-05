# Results Engine and Results Screen: Contributor Guide

This guide covers the part of the project that turns finished experiments into charts. It explains the data the engine receives, how each chart's data is prepared, and how each chart is drawn. The rest of the code (saving files, the history table, CSV export) is simple and not covered here.

- `Engines/ResultsEngine.py`: plain Python, no PyQt. Saves experiments and **prepares the data of each chart**.
- `Screens/ResultsScreen.py`: PyQt6 + Matplotlib. **Draws the four charts**, the history table and the CSV button.

Test each part on its own, from the folder that contains `Engines/` and `Screens/`:

```
python -m Engines.ResultsEngine     # saves fake experiments to a temp folder and prints the chart data
python -m Screens.ResultsScreen     # opens the Results screen with fake experiments
```

## 1. The data the engine receives

The app runs **K-Means in one execution mode per experiment** ("Sequential", "Multi-Core" or "Distributed"). When a run finishes and the user clicks the Results button, `MainWindow` calls:

```python
results_engine.save_experiment(config, final_data)
```

Stopped runs are not saved.

### `config`: the settings the user chose

```python
{
    "data": <2D numpy array>,            # the dataset; rows = points
    "parameters": {"Number of clusters (K)": 5, "Maximum iterations": 100, "Random seed": 42},
    "execution": {"Execution Mode": "Multi-Core",     # "Sequential", "Multi-Core" or "Distributed"
                  "Number of Workers": 4, "Chunk Size": 1000, "Task Scheduling": "Static",
                  "Load Balancing": "Disabled", "Dask Fault Tolerance": "Disabled", ...}
}
```

In Sequential mode the Config screen still sends default workers and chunk size. The engine ignores them and stores `workers = 1` and `chunk_size = None`.

### `final_data`: what happened during the run (`monitor.get_final_data()`)

```python
{
    "mode": "Multi-Core",
    "total_time": 12.4,          # seconds
    "peak_ram_mb": 512.0,
    "completed": 299, "failed": 1,
    "stopped": False,
    "iterations": 12,            # reported by the algorithm
    "centroids": [[...], ...],   # reported by the algorithm (must be plain lists, not numpy, to be saved as JSON)
    "records": [                 # one record per task
        {"task_id": 3, "worker_id": 14502, "start": 1733130000.12, "end": 1733130000.87,
         "status": "done", "error": None},
        ...
    ],
}
```

### The summary row: what the engine keeps per experiment

`build_summary` combines both into one flat dict. **Every chart function below works on these rows.**

```python
{"id": 4821, "timestamp": "2026-12-05 14:30:12", "mode": "Multi-Core",
 "points": 100000, "clusters": 5, "max_iterations": 100, "seed": 42,
 "workers": 4, "chunk_size": 1000, "scheduling": "Static",
 "load_balancing": "Disabled", "fault_tolerance": "Disabled",
 "total_time": 12.4, "peak_ram_mb": 512.0, "tasks_completed": 299, "tasks_failed": 1,
 "iterations": 12, "centroids": [[...], ...]}
```

All rows are stored in `history.json`, a list **in the order the runs were saved (oldest first)**. Ids are random 4-digit numbers, not a counter, so "newer" always means "later in the list", never "bigger id".

### Files in `SavedResults/`

```
history.json                  all summary rows
tasks/<id>.json               the first 200 task records of that run (for chart 4)
charts/speedup.json           chart 2 data (rebuilt after every save)
charts/chunk_size.json        chart 3 data (rebuilt after every save)
charts/report_time.json       chart 1 data (static, made once)
charts/report_timeline.json   chart 4 data (static, made once)
```

## 2. Preparing the chart data (`ResultsEngine.py`)

| Chart | What it shows | File | Built by | When |
|---|---|---|---|---|
| 1 | Execution time of the modes | `report_time.json` | `save_report_data` | once, by hand |
| 2 | Speedup and efficiency vs. workers | `speedup.json` | `build_workers_chart` | after every save |
| 3 | Total time vs. chunk size | `chunk_size.json` | `build_chunk_size_chart` | after every save |
| 4 | Worker timeline | `report_timeline.json` | `save_report_data` | once, by hand |

### The idea behind charts 2 and 3: "same setup, one thing changes"

A fair comparison needs runs that are identical except for the one setting being studied. Two helpers do this:

- **`same_except(run, reference, varying)`**: `True` if the two rows have the same value for every setting in `SETTINGS` (mode, points, clusters, max_iterations, seed, workers, chunk_size, scheduling, load_balancing, fault_tolerance), ignoring the one called `varying`.
- **`largest_group(runs, varying)`**: for each run, it collects all runs that match it except in `varying`. It returns the **biggest** such set as `{value_of_varying: run}`.
  - If two runs have the same value, the newer one replaces the older.
  - If two sets are the same size, the one containing the newest run wins.
  - Example: with Multi-Core runs at workers 1, 2, 4 (chunk 100) and workers 4 (chunk 1000 and 10000), `largest_group(runs, "workers")` returns the three chunk-100 runs, and `largest_group(runs, "chunk_size")` returns the three 4-worker runs.

It is built this way so a chart stays meaningful whatever order the runs were made in.

### `update_chart_files(history)`

Called by `save_experiment` after every save. It removes the **Sequential runs** (they are used only by chart 1), then writes `speedup.json` and `chunk_size.json` using the two functions below.

### `build_workers_chart(runs)` (chart 2)

1. `largest_group(runs, "workers")`, then sort by number of workers.
2. The run with the **fewest workers is the baseline** (ideally 1 worker).
3. For each run: `speedup = baseline_time / run_time` and `efficiency = speedup / (workers / baseline_workers)`.

Output (`speedup.json`):

```python
{"mode": "Multi-Core", "points": 100000, "chunk_size": 100, "baseline_workers": 1,
 "rows": [{"workers": 1, "time": 42.0, "speedup": 1.0,   "efficiency": 1.0},
          {"workers": 2, "time": 22.0, "speedup": 1.909, "efficiency": 0.955},
          {"workers": 4, "time": 12.0, "speedup": 3.5,   "efficiency": 0.875}]}
```

If there are no parallel runs, the same structure is returned with `"rows": []`.

### `build_chunk_size_chart(runs)` (chart 3)

`largest_group(runs, "chunk_size")`, sorted by chunk size. Output (`chunk_size.json`):

```python
{"mode": "Multi-Core", "points": 100000, "workers": 4,
 "rows": [{"chunk_size": 100, "time": 12.0}, {"chunk_size": 1000, "time": 9.0},
          {"chunk_size": 10000, "time": 11.0}]}
```

Also `"rows": []` when there is no data.

### `save_task_records(experiment_id, records)` (feeds chart 4)

Real runs can have 100,000+ tasks, so only the **first 200 tasks (sorted by start time)** are kept. Workers are renamed W1, W2, ... in order of first appearance, and times become seconds since the first task. File `tasks/<id>.json`:

```python
{"columns": ["task_id", "worker", "start", "end", "status"],
 "rows": [[0, "W1", 0.0, 0.04, "done"], [1, "W2", 0.0, 0.04, "done"], ...]}
```

### `save_report_data(time_ids, timeline_id)` (charts 1 and 4)

Charts 1 and 4 are **static report charts**: they show chosen runs and never change. This function is called once by hand, after the reference experiments have been run. The ids come from `history.json`.

```python
engine.save_report_data(time_ids=[2713, 4821, 9056], timeline_id=4821)
```

- **Chart 1, `report_time.json`:** one row per id in `time_ids`, labelled with the run's mode (this is where Sequential runs are used):

  ```python
  {"rows": [{"label": "Sequential", "time": 40.0, "workers": 1, "chunk_size": None},
            {"label": "Multi-Core", "time": 12.0, "workers": 4, "chunk_size": 100}, ...]}
  ```

- **Chart 4, `report_timeline.json`:** the run's info plus its saved task records:

  ```python
  {"experiment_id": 4821, "mode": "Multi-Core", "workers": 4, "points": 100000,
   "columns": [...], "rows": [[0, "W1", 0.0, 0.04, "done"], ...]}
  ```

## 3. Drawing the charts (`ResultsScreen.py`)

`ResultsScreen(results_engine)` shows a scrollable page: four chart cards, the history table and the CSV button. It only draws what the engine gives it.

**How the data reaches the drawing code:** `show_results()` loads each chart's file with `results_engine.load_chart(name)` and passes the dict to the matching draw function. `load_chart` returns `None` if the file doesn't exist yet. It runs when the screen is created and again whenever the screen is opened or a run is saved.

Each chart has one Matplotlib `Figure` (`self.figures[key]`) inside a `FigureCanvasQTAgg` (`self.canvases[key]`). The keys are `"time"`, `"speedup"`, `"chunk"` and `"timeline"`. A draw function clears its figure, draws, then calls `finish_chart(key)`.

| Draw function | Input (from `load_chart`) | What it draws |
|---|---|---|
| `draw_time_chart` | `report_time` | Bar chart, one bar per row. Label = mode, height = time. |
| `draw_speedup_chart` | `speedup` | Two plots. Left: measured speedup vs. workers plus a dashed ideal line (`workers / baseline_workers`). Right: efficiency vs. workers with a dashed line at 1.0. |
| `draw_chunk_chart` | `chunk_size` | Line chart of time vs. chunk size. Sizes are spaced evenly (not to scale), because they span orders of magnitude. |
| `draw_timeline_chart` | `report_timeline` | One row per worker, one bar per task from `start` to `end`. Failed tasks are red. |

Helpers:
- `show_no_data(key)`: draws "No data yet" when the data is `None` or `rows` is empty. Every draw function starts by checking for this.
- `finish_chart(key)`: applies the app's colors (tick labels, spines, titles) and redraws the canvas. Call it at the end of any new draw function.

**To change a chart:** edit its draw function. If you need different numbers, change the matching engine function in section 2 and keep the output shape in sync with the draw function.

## 4. Things to keep in mind

- **Order matters:** "newer wins" and "newest set wins a tie" depend on the order of the `history.json` list, which is oldest first.
- **Sequential runs** appear in the history table and in chart 1, but charts 2 and 3 ignore them.
- **Charts 1 and 4 stay empty** ("No data yet") until `save_report_data` has been called.
- **Speedup baseline:** the run with the fewest workers in the group. Include a 1-worker run in the reference series to get the textbook S(n) = T(1) / T(n).
- **Datasets are identified only by `points`** (the number of rows). Two different datasets with the same row count count as the same setup.
- **Stopped runs are never saved.**
- **JSON limits:** everything saved must be plain Python (int, float, str, list, dict). Convert numpy values with `int()`, `float()` or `.tolist()` first.
