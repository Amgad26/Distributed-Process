import csv
import json
from datetime import datetime
from pathlib import Path
from numpy.random import randint

# Relative to the folder the app is started from (normally Project/)
DEFAULT_FOLDER = "Project/SavedResults"

SEQUENTIAL = "Sequential"

# Chart 4 shows only this many tasks per run (a real run can have 100,000+)
MAX_TIMELINE_TASKS = 200

# Two experiments are "the same setup" if all of these settings are equal.
# Chart 2 compares runs that differ only in "workers", chart 3 only in "chunk_size".
SETTINGS = [
    "mode", "points", "clusters", "max_iterations", "seed",
    "workers", "chunk_size", "scheduling", "load_balancing", "fault_tolerance",
]


def same_except(run, reference, varying):
    """True if `run` has the same settings as `reference`, ignoring the `varying` one."""
    return all(run[key] == reference[key] for key in SETTINGS if key != varying)


def largest_group(runs, varying):
    """Among all sets of runs that differ ONLY in `varying`, returns the biggest set
    as {value of varying: run}. If two runs have the same value, the newer one wins.
    On a tie in size, the set containing the newest run wins."""
    best = {}
    for run in runs:   # oldest to newest
        group = {other[varying]: other for other in runs if same_except(other, run, varying)}
        if len(group) >= len(best):
            best = group
    return best


class ResultsEngine:
    """Saves finished experiments and prepares the data of each chart. Plain Python, no PyQt.

    SavedResults/
      history.json            one summary per experiment (the history table)
      tasks/<id>.json         the first 200 task records of one experiment
      charts/
        speedup.json          chart 2, rebuilt after every saved experiment
        chunk_size.json       chart 3, rebuilt after every saved experiment
        report_time.json      chart 1, static (made once by save_report_data)
        report_timeline.json  chart 4, static (made once by save_report_data)

    Sequential runs are used only by chart 1. Charts 2 and 3 ignore them.
    The Results screen just calls load_chart("speedup") etc. and draws what it gets.
    """

    def __init__(self, folder=DEFAULT_FOLDER):
        self.folder = Path(folder)
        self.history_file = self.folder / "history.json"
        self.tasks_folder = self.folder / "tasks"
        self.charts_folder = self.folder / "charts"
        self.tasks_folder.mkdir(parents=True, exist_ok=True)
        self.charts_folder.mkdir(parents=True, exist_ok=True)

    # ---------- saving an experiment ----------

    def save_experiment(self, config, final_data):
        """Call this when the user clicks Results.

        config      the dict from the Configuration screen
        final_data  monitor.get_final_data()

        Returns the saved summary, or None if the run was stopped (stopped runs are not saved).
        """
        if final_data["stopped"]:
            return None

        history = self.load_history()
        
        experiment_id = randint(1000, 10000)
        while experiment_id in [experiment["id"] for experiment in history]:
            experiment_id = randint(1000, 10000)

        summary = self.build_summary(experiment_id, config, final_data)
        history.append(summary)

        self.write_json(self.history_file, history, indent=2)
        self.save_task_records(experiment_id, final_data["records"])
        self.update_chart_files(history)

        return summary

    def build_summary(self, experiment_id, config, final_data):
        parameters = config["parameters"]
        execution = config["execution"]

        mode = execution["Execution Mode"]
        # The Config screen sends default workers/chunk size even in Sequential mode: ignore them
        is_sequential = (mode == SEQUENTIAL)

        # .get: a missing key gives None instead of crashing
        return {
            "id": experiment_id,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "mode": mode,

            # settings
            "points": len(config["data"]),   # rows of the 2D numpy array
            "clusters": parameters.get("Number of clusters (K)"),
            "max_iterations": parameters.get("Maximum iterations"),
            "seed": parameters.get("Random seed"),
            "workers": 1 if is_sequential else execution.get("Number of Workers"),
            "chunk_size": None if is_sequential else execution.get("Chunk Size"),
            "scheduling": None if is_sequential else execution.get("Task Scheduling"),
            "load_balancing": None if is_sequential else execution.get("Load Balancing"),
            "fault_tolerance": None if is_sequential else execution.get("Dask Fault Tolerance"),

            # measurements
            "total_time": round(final_data["total_time"], 3),
            "peak_ram_mb": round(final_data["peak_ram_mb"], 1),
            "tasks_completed": final_data["completed"],
            "tasks_failed": final_data["failed"],

            # reported by the algorithm (None if it never reported)
            "iterations": final_data.get("iterations"),
            "centroids": final_data.get("centroids"),
        }

    def save_task_records(self, experiment_id, records):
        """Stores the FIRST 200 tasks (by start time) for the worker timeline.

        Workers are renamed W1, W2... and times are relative to the first task.
        """
        first_tasks = sorted(records, key=lambda record: record["start"])[:MAX_TIMELINE_TASKS]
        start_of_run = first_tasks[0]["start"] if first_tasks else 0

        worker_names = {}   # worker_id -> "W1", "W2", ... in order of first appearance
        rows = []
        for record in first_tasks:
            name = worker_names.setdefault(record["worker_id"], f"W{len(worker_names) + 1}")
            rows.append([
                record["task_id"],
                name,
                round(record["start"] - start_of_run, 4),
                round(record["end"] - start_of_run, 4),
                record["status"],
            ])

        data = {"columns": ["task_id", "worker", "start", "end", "status"], "rows": rows}
        self.write_json(self.tasks_folder / f"{experiment_id}.json", data)

    # ---------- charts that change (2 and 3) ----------

    def update_chart_files(self, history):
        """Rebuilds chart 2 and chart 3 from the whole history, without the Sequential runs."""
        parallel_runs = [run for run in history if run["mode"] != SEQUENTIAL]
        self.write_json(self.charts_folder / "speedup.json", self.build_workers_chart(parallel_runs))
        self.write_json(self.charts_folder / "chunk_size.json", self.build_chunk_size_chart(parallel_runs))

    def build_workers_chart(self, runs):
        """Chart 2: the biggest set of runs that share everything except the number of workers."""
        if not runs:
            return {"mode": None, "points": None, "chunk_size": None, "baseline_workers": None, "rows": []}

        group = largest_group(runs, "workers")
        ordered = sorted(group.values(), key=lambda run: run["workers"])

        # speedup is measured against the run with the fewest workers (ideally 1 worker)
        base = ordered[0]
        rows = []
        for run in ordered:
            speedup = base["total_time"] / run["total_time"]
            efficiency = speedup / (run["workers"] / base["workers"])
            rows.append({
                "workers": run["workers"],
                "time": run["total_time"],
                "speedup": round(speedup, 3),
                "efficiency": round(efficiency, 3),
            })

        return {
            "mode": base["mode"],
            "points": base["points"],
            "chunk_size": base["chunk_size"],
            "baseline_workers": base["workers"],
            "rows": rows,
        }

    def build_chunk_size_chart(self, runs):
        """Chart 3: the biggest set of runs that share everything except the chunk size."""
        if not runs:
            return {"mode": None, "points": None, "workers": None, "rows": []}

        group = largest_group(runs, "chunk_size")
        ordered = sorted(group.values(), key=lambda run: run["chunk_size"])

        return {
            "mode": ordered[0]["mode"],
            "points": ordered[0]["points"],
            "workers": ordered[0]["workers"],
            "rows": [{"chunk_size": run["chunk_size"], "time": run["total_time"]} for run in ordered],
        }

    # ---------- charts that never change (1 and 4) ----------

    def save_report_data(self, time_ids, timeline_id):
        """Run this ONCE, after the team has run its reference experiments.

        time_ids     ids of the experiments shown in chart 1 (for example one per mode)
        timeline_id  id of the experiment shown in chart 4 (worker timeline, first 200 tasks)
        """
        history = {entry["id"]: entry for entry in self.load_history()}

        rows = []
        for experiment_id in time_ids:
            run = history[experiment_id]
            rows.append({
                "label": run["mode"],
                "time": run["total_time"],
                "workers": run["workers"],
                "chunk_size": run["chunk_size"],
            })
        self.write_json(self.charts_folder / "report_time.json", {"rows": rows})

        run = history[timeline_id]
        timeline = {
            "experiment_id": timeline_id,
            "mode": run["mode"],
            "workers": run["workers"],
            "points": run["points"],
            **self.read_json(self.tasks_folder / f"{timeline_id}.json"),   # adds "columns" and "rows"
        }
        self.write_json(self.charts_folder / "report_timeline.json", timeline)

    # ---------- loading (used by the screens) ----------

    def load_history(self):
        """List of summaries, oldest first. Empty list if nothing was saved yet."""
        if not self.history_file.exists():
            return []
        return self.read_json(self.history_file)

    def load_chart(self, name):
        """name: "speedup", "chunk_size", "report_time" or "report_timeline".
        Returns the chart's data as a dict, or None if that file doesn't exist yet."""
        path = self.charts_folder / f"{name}.json"
        return self.read_json(path) if path.exists() else None

    # ---------- exporting ----------

    def export_csv(self, path):
        """Writes the whole history (one row per experiment) to a CSV file."""
        history = self.load_history()
        if not history:
            return
        with open(path, "w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(history[0].keys()))
            writer.writeheader()
            writer.writerows(history)

    # ---------- small helpers ----------

    def read_json(self, path):
        with open(path) as file:
            return json.load(file)

    def write_json(self, path, data, indent=None):
        with open(path, "w") as file:
            json.dump(data, file, indent=indent)


# Quick test: from the Project folder run  python -m Engines.ResultsEngine
# (saves into a temporary folder, so your real SavedResults stays untouched)
if __name__ == "__main__":
    import tempfile

    import numpy as np
    from Engines.FakeExperiment import run_fake_experiment
    from Engines.MonitoringEngine import MonitoringEngine

    data = np.zeros((100000, 2))

    def fake_run(engine, mode, workers, chunk_size, total_time, many_tasks=False):
        """Saves one fake experiment with a chosen total time."""
        config = {
            "data": data,
            "parameters": {"Number of clusters (K)": 5, "Maximum iterations": 100, "Random seed": 42},
            # the defaults for workers and chunk size are also sent in Sequential mode
            "execution": {"Execution Mode": mode, "Number of Workers": workers, "Chunk Size": chunk_size,
                          "Task Scheduling": "Static", "Number of Repetitions": 1,
                          "Load Balancing": "Disabled", "Dask Fault Tolerance": "Disabled"},
        }
        monitor = MonitoringEngine(total_tasks=5, mode=mode)
        run_fake_experiment(monitor, 5)
        final_data = monitor.get_final_data()
        final_data["total_time"] = total_time   # fake times, so the charts have something to show
        final_data["iterations"] = 12
        if many_tasks:   # 1000 made-up task records, to test the 200-task limit
            final_data["records"] = [
                {"task_id": i, "worker_id": 100 + i % 4, "start": i * 0.01, "end": i * 0.01 + 0.02,
                 "status": "done", "error": None} for i in range(1000)]
        return engine.save_experiment(config, final_data)

    engine = ResultsEngine(tempfile.mkdtemp())
    fake_run(engine, "Sequential", 4, 500, 40.0)         # id 1  (Sequential defaults must be ignored)
    fake_run(engine, "Multi-Core", 1, 100, 42.0)         # id 2
    fake_run(engine, "Multi-Core", 2, 100, 22.0)         # id 3
    fake_run(engine, "Multi-Core", 4, 100, 12.0, True)   # id 4
    fake_run(engine, "Multi-Core", 4, 1000, 9.0)         # id 5   different chunk size
    fake_run(engine, "Multi-Core", 4, 10000, 11.0)       # id 6   different chunk size
    fake_run(engine, "Distributed", 4, 100, 15.0)        # id 7

    print("Sequential row   :", engine.load_history()[0])
    print("speedup.json     :", engine.load_chart("speedup"))      # Multi-Core, chunk 100: workers 1, 2, 4
    print("chunk_size.json  :", engine.load_chart("chunk_size"))   # Multi-Core, 4 workers: chunks 100, 1000, 10000

    engine.save_report_data(time_ids=[1, 4, 7], timeline_id=4)
    print("report_time.json :", engine.load_chart("report_time"))
    timeline = engine.load_chart("report_timeline")
    print("timeline         :", {k: v for k, v in timeline.items() if k != "rows"}, "| rows:", len(timeline["rows"]))

    only_sequential = ResultsEngine(tempfile.mkdtemp())
    fake_run(only_sequential, "Sequential", 4, 500, 40.0)
    print("only Sequential  :", only_sequential.load_chart("speedup")["rows"], only_sequential.load_chart("chunk_size")["rows"])

    monitor = MonitoringEngine(total_tasks=5, mode="Multi-Core")
    monitor.stop()
    run_fake_experiment(monitor, 5)
    print("stopped run saved?", engine.save_experiment({}, monitor.get_final_data()) is not None)
