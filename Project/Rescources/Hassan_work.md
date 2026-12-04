# Monitoring and Results: Project Notes

Scope: K-Means only. The user picks **one execution mode** per experiment.

## 1. The pieces

| File | Role |
|---|---|
| `Engines/MonitoringEngine.py` | Collects task records and CPU/RAM while a run is going, and builds snapshots. No PyQt. |
| `Screens/MonitoringScreen.py` | Live Monitor: progress bar, stat cards, worker table, Stop / Results / Back buttons. |
| `Engines/ExperimentRunner.py` | `experiment_start(config)`: creates the monitor and runs the algorithm in a background thread. |
| `Engines/FakeExperiment.py` | Pretend algorithm for testing. Gets replaced by Khamis's K-Means. |
| `Engines/ResultsEngine.py` | Saves finished runs to JSON and prepares the chart data. |

## 2. How a run flows

```
Start button -> MainWindow.start_experiment(config)        (keeps the config)
             -> experiment_start(config): monitor + background thread running the algorithm
algorithm:      monitor.record_task(record)  for every finished task
                monitor.final_report(iterations, sse)  once, at the end
Live Monitor:   QTimer -> monitor.get_snapshot()           (the screen only reads)
Results button -> results_clicked(monitor.get_final_data()) -> MainWindow.open_results
               -> ResultsEngine.save_experiment(config, final_data)
Results screen: loads the saved chart files
```

## 3. For Khamis

### The function to write

```python
def run_kmeans(config, monitor):
    ...
```

It runs K-Means in the mode `config["execution"]["Execution Mode"]` and must:

1. call `monitor.record_task(record)` for **every finished task**,
2. check `monitor.stop_requested` regularly (each iteration, or before submitting each chunk) and return early if it is `True`,
3. call `monitor.final_report(iterations, sse)` **once**, when K-Means finishes (not needed for a stopped run).

It does **not** call `monitor.start()` or `monitor.finish()`; the runner does.

### The task record

```python
{
    "task_id": 3,
    "worker_id": 14502,        # os.getpid() of the process that ran the task
    "start": 1733130000.12,    # time.time() taken INSIDE the worker
    "end": 1733130000.87,      # time.time() taken INSIDE the worker
    "status": "done",          # "done" or "failed"
    "error": None              # error text if failed
}
```

Use `time.time()`, not `perf_counter()`: times from different processes are compared. `os.getpid()` works as the worker id in both multiprocessing and Dask.

### Who calls the monitor

The monitor lives in the **main process**; workers cannot call it. So the task function measures its own time and **returns the record with its result**, and the main process reports it:

```python
def run_chunk(task_id, chunk, centers):          # runs inside the worker
    start = time.time()
    try:
        result, status, error = ..., "done", None     # partial sums
    except Exception as e:
        result, status, error = None, "failed", str(e)
    record = {"task_id": task_id, "worker_id": os.getpid(), "start": start,
              "end": time.time(), "status": status, "error": error}
    return result, record

# main process, when a result comes back:
result, record = ...
monitor.record_task(record)
```

### What the algorithm receives: `config`

```python
{
    "data": <2D numpy array>,     # rows = points. Point count = len(config["data"])
    "parameters": {"Number of clusters (K)": 5, "Maximum iterations": 100, "Random seed": 42, ...},
    "execution": {"Execution Mode": "Multi-Core",     # "Sequential", "Multi-Core" or "Distributed"
                  "Number of Workers": 4, "Chunk Size": 100, "Task Scheduling": "Static",
                  "Number of Repetitions": 1, "Load Balancing": "Disabled",
                  "Dask Fault Tolerance": "Disabled"}
}
```

Settings that don't apply to a mode (workers in Sequential) are disabled in the GUI but still in the dict.

### Progress bar

K-Means doesn't know its iteration count in advance, so the bar counts an upper bound:
`total_tasks = ceil(points / chunk_size) * max_iterations` (Sequential: 1 task per iteration, **please confirm**). If K-Means converges early, the bar jumps to 100% at the end.

### Good to know

- **Stop** only sets `monitor.stop_requested = True`. Nothing is killed, so the algorithm must exit cleanly.
- **Windows + multiprocessing:** keep the code in `Main.py` under `if __name__ == "__main__":`.
- **Dask:** use a `LocalCluster` with processes (the default), so RAM is counted from the app's child processes.
- **A killed worker** never returns a record. That's expected: Dask re-runs the task elsewhere and that run produces the record.

## 4. Hooking in the real algorithm

In `experiment_start()` in `ExperimentRunner.py`, replace the fake block with:

```python
def run():
    monitor.start()
    try:
        run_kmeans(config, monitor)
    finally:
        monitor.finish()   # always runs, so the screen never gets stuck

threading.Thread(target=run, daemon=True).start()
```

Also remove the `min(total_tasks, 60)` line, which only exists because the fake is slow.

## 5. Results engine

`MainWindow.open_results(final_data)` calls `ResultsEngine.save_experiment(config, final_data)`. Stopped runs are not saved. Everything goes to `SavedResults/`:

```
history.json              one summary per run (the history table)
tasks/<id>.json           task records of each run
charts/speedup.json       chart 2: runs that differ only in workers (rebuilt on every save)
charts/chunk_size.json    chart 3: runs that differ only in chunk size (rebuilt on every save)
charts/report_time.json   chart 1: static, made once with save_report_data()
charts/report_timeline.json  chart 4: static, made once with save_report_data()
```

- Runs are compared by their settings and `data.shape`.
- Speedup is measured against the run with the fewest workers, so include a 1-worker run.
- The Results screen only calls `load_chart(name)` and draws.

## 6. Still open

- Confirm the Sequential task count (progress bar).
- Replace the fake experiment with the real K-Means.
- `MainWindow`: keep `current_config` and write `open_results`.
- Results engine: read iterations and SSE from `final_data`.
- Results screen: the four charts, the history table, CSV export.
- Worker "Failed" status and the Kill button (with Helal).
