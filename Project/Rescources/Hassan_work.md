# Monitoring Engine and Live Monitor: Summary

Scope: **K-Means only.** Every experiment runs the same K-Means job in **all three modes** (Sequential, Multi-Core, Distributed), one after the other, so the Results page can compare them. The user does not choose the mode.

## 1. What was built

| Piece | File | What it does |
|---|---|---|
| Monitoring engine | `Engine/MonitoringEngine.py` | Plain Python class (no PyQt). **One instance per mode.** Collects task records, samples CPU/RAM, builds snapshots. |
| Experiment runner | `Engine/ExperimentRunner.py` | `experiment_start(config)` creates an `Experiment`, which runs the three modes in a background thread and keeps one monitor per mode. |
| Live Monitor screen | `Screens/MonitoringScreen.py` | Shows the snapshot of the mode running now: progress bar, 6 stat cards, worker table, Stop / Results / Back buttons. |
| Fake experiment | `Engine/FakeExperiment.py` | Pretends to run tasks so everything can be tested without the real algorithm. To be replaced. |
| Wiring | `MainWindow.py`, `ConfigurationScreen.py` | Start button, then the Live Monitor. Back button, then the Configuration screen. |

## 2. How it flows

```
Configuration screen --Start (signal with config dict)--> MainWindow
MainWindow --> experiment_start(config) --> Experiment (background thread)
Experiment: for each mode -> new MonitoringEngine -> monitor.start()
            -> run_mode(mode, config, monitor) -> monitor.finish()
run_mode:   for every finished task -> monitor.record_task(record)
Live Monitor screen: QTimer (every 0.5 s) -> experiment.current_monitor.get_snapshot()
Results (later): experiment.monitors["Sequential" / "Multi-Core" / "Distributed"].records
```

- The **screen only reads** from the monitors. Nothing is pushed to the GUI.
- Several threads touch a monitor at once (the experiment, the CPU/RAM sampler, the GUI timer), so it uses a `Lock` internally. Nobody outside needs to think about it.

## 3. What Khamis needs to know

### 3.1 The one function to write

```python
# Engine/ExperimentRunner.py, currently a fake body
def run_mode(mode, config, monitor):
    ...
```

It runs K-Means once in the given mode (`"Sequential"`, `"Multi-Core"` or `"Distributed"`, the names in `EXECUTION_MODES` in `GUIBuilder.py`), and:
1. calls `monitor.record_task(record)` for **every finished task**,
2. checks `monitor.stop_requested` regularly (before each iteration, or before submitting each chunk) and returns early if it is `True`.

It does **not** call `monitor.start()` or `monitor.finish()`. The runner does that around it, even if the algorithm crashes.

### 3.2 The task record

```python
{
    "task_id": 3,
    "worker_id": 14502,        # os.getpid() of the process that ran the task
    "start": 1733130000.12,    # time.time() taken INSIDE the worker
    "end": 1733130000.87,      # time.time() taken INSIDE the worker
    "status": "done",          # "done" or "failed"
    "error": None              # error message text if failed
}
```

- Use `time.time()`, not `perf_counter()`, because times from different processes are compared.
- `os.getpid()` works as `worker_id` in both multiprocessing and Dask (a `LocalCluster` runs each worker as its own process).

### 3.3 Where `record_task()` is called

The monitor lives in the **main process**. Worker processes cannot call it. So:

1. The task function (in the worker) measures its own time and **returns the record together with its result**.
2. The **main process** calls `monitor.record_task(record)` as each result comes back (an `apply_async` callback, or looping over Dask futures as they complete).

```python
def run_chunk(task_id, chunk, centers):          # runs inside the worker
    start = time.time()
    try:
        result = ...                             # partial sums for K-Means
        status, error = "done", None
    except Exception as e:
        result, status, error = None, "failed", str(e)
    record = {"task_id": task_id, "worker_id": os.getpid(),
              "start": start, "end": time.time(),
              "status": status, "error": error}
    return result, record

# main process, when a result arrives:
result, record = ...
monitor.record_task(record)
```

**Sequential mode:** there is only the main process, so `worker_id` is the main process's pid and each task is one iteration (see 3.5).

### 3.4 Stop button

Stop calls `experiment.stop()`, which sets `stop_requested` on the running mode's monitor and skips the remaining modes. Nothing is killed: **the algorithm must exit cleanly** when it sees the flag. A stopped experiment keeps its progress, the bar turns red and the Results button does not appear. When all three modes complete, the green Results button appears.

### 3.5 Progress bar and `total_tasks`

The progress bar shows the **current mode**. K-Means does not know its iteration count in advance, so it uses an upper bound:

```
total_tasks = ceil(points / chunk_size) * max_iterations * repetitions     (Multi-Core, Distributed)
total_tasks = 1 * max_iterations * repetitions                             (Sequential)
```

If K-Means converges early, the bar jumps to 100% when the mode finishes. **Please confirm** that Sequential should count 1 task per iteration, since it has no chunks.

### 3.6 The config dict

```python
    {'data': 2d_numpy_array, 
        
     'parameters': {'Number of clusters (K)': 5,
                    'Maximum iterations': 100,
                    'Random seed': 42}, 
     
     'execution': {'Number of Workers': 1,
                   'Chunk Size': 100,
                   'Task Scheduling': 'Static',
                   'Number of Repetitions': 1,
                   'Load Balancing': 'Disabled',
                   'Dask Fault Tolerance': 'Disabled'}
    }

```


The "Execution Mode" setting is gone, because all modes run. All three modes must start from the **same initial centers** (project requirement 8), so they should be computed once from the seed and shared. Document the exact shape of `"data"` here once it is final.

### 3.7 Practical notes

- **Windows + multiprocessing:** `Main.py` must keep its code under `if __name__ == "__main__":`, otherwise spawned worker processes will start new copies of the app.
- **Dask:** use a `LocalCluster` with processes (the default). RAM is counted from the app's child processes, so workers on another machine would not be counted.
- **Killed workers (fault tolerance):** a killed worker never returns a record. That is expected: Dask re-runs the task on another worker and that run produces the record. The monitor counts the records it receives and does not expect one per attempt.
- **Worker status in the table:** "Active" means the worker finished a task less than 2 seconds ago (`ACTIVE_SECONDS`), otherwise "Idle". "Failed" will be added later with `monitor.mark_worker_failed(worker_id)`, called by whoever detects the dead worker.

## 4. Open items

- Confirm the sequential task count (3.5).
- Replace the fake body of `run_mode()` with the real K-Means, one mode at a time. Remove `MAX_FAKE_TASKS` and the `min(...)` line in `Experiment._run_mode` at the same time.
- `count_points()` in `ExperimentRunner.py` should read the point count from `config["data"]` when a dataset is uploaded.
- Worker "Failed" status and the "Kill a worker" button (with Helal).
- Experiment history storage, the Results engine and the Results page.

## Note:
### Results engine needs:
- total time of each mode
- number of workers 
- chunk size
- records list, to make the worker timeline with
