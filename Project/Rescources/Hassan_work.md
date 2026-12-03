# Monitoring Engine and Live Monitor: Summary

## 1. What was built

| Piece | File | What it does |
|---|---|---|
| Monitoring engine | `Engine/MonitoringEngine.py` | Plain Python class (no PyQt). Collects task records, samples CPU/RAM, builds snapshots. |
| Live Monitor screen | `Screens/MonitoringScreen.py` | Shows the snapshot: progress bar, 6 stat cards, worker table, Stop / Results / Back buttons. |
| Experiment runner | `Engine/ExperimentRunner.py` | `experiment_start(config)`: creates the monitor, runs the experiment in a background thread, returns the monitor. |
| Fake experiment | `Engine/FakeExperiment.py` | Pretends to run tasks so the monitor and screen can be tested without real algorithms. To be replaced. |
| Wiring | `MainWindow.py`, `ConfigurationScreen.py` | Start button, then the Live Monitor. Back button, then the Configuration screen. |

## 2. How it flows

```
Configuration screen --Start (signal with config dict)--> MainWindow
MainWindow --> experiment_start(config)
experiment_start: creates MonitoringEngine, starts the algorithm in a background thread
algorithm: for every finished task -> monitor.record_task(record)
Live Monitor screen: QTimer (every 0.5 s) -> monitor.get_snapshot() -> updates the labels
```

- The **screen only reads** from the monitor. The monitor never pushes anything to the GUI.
- Three threads touch the monitor at once (the experiment, the CPU/RAM sampler, the GUI timer), so it uses a `Lock` internally. Nobody outside needs to think about it.

## 3. What Khamis needs to know

### 3.1 The task record (the one thing every task must produce)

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

### 3.2 Where `record_task()` is called

The monitor lives in the **main process**. Worker processes cannot call it. So:

1. The task function (running in the worker) measures its own time and **returns the record together with its result**.
2. The **main process** calls `monitor.record_task(record)` as each result comes back (an `apply_async` callback, or looping over Dask futures as they complete).

Suggested task shape:

```python
def run_chunk(task_id, chunk, centers):          # runs inside the worker
    start = time.time()
    try:
        result = ...                             # e.g. partial sums for K-Means
        status, error = "done", None
    except Exception as e:
        result, status, error = None, "failed", str(e)
    record = {"task_id": task_id, "worker_id": os.getpid(),
              "start": start, "end": time.time(),
              "status": status, "error": error}
    return result, record

# main process, when a result arrives:
result, record = future_result
monitor.record_task(record)
```

### 3.3 Monitor methods

| Method | Who calls it | Purpose |
|---|---|---|
| `start()` | runner | Starts the clock and the CPU/RAM sampler |
| `record_task(record)` | **the algorithm (main process)** | Reports one finished task |
| `finish()` | runner | Marks the run as over (completed or stopped) |
| `stop()` | the Stop button | Sets `monitor.stop_requested = True` |
| `get_snapshot()` | the screen | Returns the current numbers |

### 3.4 Stop button

The monitor does not kill anything. It sets `monitor.stop_requested = True`. **The algorithm must check this flag regularly** (for example before submitting each new chunk or starting each iteration) and exit cleanly. A stopped run keeps its progress and turns the bar red. A completed run jumps to 100% and shows the green Results button.

### 3.5 Progress bar and `total_tasks`

K-Means does not know its iteration count in advance, so the progress bar uses an upper bound:

```
total_tasks = ceil(points / chunk_size) * max_iterations * repetitions
```

If K-Means converges early, the bar jumps to 100% when the run finishes. In **Sequential** mode we currently assume **1 task per iteration** (no chunks). **Please confirm or correct this**, since it decides what sequential reports.

### 3.6 What Khamis receives: the config dict

```python
{
    "algorithm": "K-Means Clustering",
    "parameters": {"Number of points": 100000, "Number of clusters (K)": 5,
                   "Maximum iterations": 100, "Random seed": 42,
                   "Number of dimensions": 2, "convergence tolerance": 0.0001},
    "execution": {"Execution Mode": "Multi-Core", "Number of Workers": 4,
                  "Chunk Size": 100, "Task Scheduling": "Static",
                  "Number of Repetitions": 1, "Load Balancing": "Disabled",
                  "Dask Fault Tolerance": "Disabled"}
}
```

Execution mode names come from `EXECUTION_MODES` in `GUIBuilder.py`: `"Sequential"`, `"Multi-Core"`, `"Distributed"`. Settings that don't apply to a mode (such as workers in Sequential) are disabled in the GUI but still present in the dict.

### 3.7 Practical notes

- **Windows + multiprocessing:** `Main.py` must keep its code under `if __name__ == "__main__":`, otherwise spawned worker processes will start new copies of the app.
- **Dask:** use a `LocalCluster` with processes (the default). The monitor counts RAM from the app's child processes, so workers on another machine would not be counted.
- **Killed workers (fault tolerance):** a killed worker never returns a record. That is expected: Dask re-runs the task on another worker, and that run produces the record. The monitor counts the records it receives and does not expect one per attempt.
- **Worker status in the table:** "Active" means the worker finished a task less than 2 seconds ago (`ACTIVE_SECONDS`). Otherwise "Idle". Showing "Failed" will be added later with `monitor.mark_worker_failed(worker_id)`, to be called by whoever detects the dead worker.

## 4. Proposed hook-up for the real algorithm

Currently the runner uses the fake experiment. To swap in the real one:

```python
# in Engine/ExperimentRunner.py, experiment_start(config)
monitor = MonitoringEngine(total_tasks, mode)

def run():
    monitor.start()
    try:
        run_kmeans(config, monitor)     # Khamis: calls monitor.record_task(record) per task
    finally:
        monitor.finish()                # always runs, so the screen never gets stuck

threading.Thread(target=run, daemon=True).start()
```

Khamis only needs to provide a function like `run_kmeans(config, monitor)` that runs the chosen mode, calls `monitor.record_task()` for every finished task, and checks `monitor.stop_requested`.

## 5. Open items

- Confirm the sequential task count (section 3.5).
- Agree on the function name and signature for the real algorithm (section 4).
- Worker "Failed" status and the "Kill a worker" button (with Helal).
- Experiment history storage, the Results engine and the Results page.

## 6. Note:

- The config screen returns a dictionary like this:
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
