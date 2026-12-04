import json
from datetime import datetime
from pathlib import Path

# Project/SavedResults/ (this file is in Project/Engine/)
DEFAULT_FOLDER = Path(__file__).resolve().parent.parent / "SavedResults"

ALGORITHM_NAME = "K-Means Clustering"

# Two experiments are "the same setup" if all of these settings are equal.
# Chart 2 compares runs that differ only in "workers", chart 3 only in "chunk_size".
SETTINGS = [
    "mode", "points", "dimensions", "clusters", "max_iterations", "seed",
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
      tasks/<id>.json         task records of one experiment
      charts/
        speedup.json          chart 2, rebuilt after every saved experiment
        chunk_size.json       chart 3, rebuilt after every saved experiment
        report_time.json      chart 1, static (made once by save_report_data)
        report_timeline.json  chart 4, static (made once by save_report_data)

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

    def save_experiment(self, config, final_data, algorithm_output=None):
        """Call this when an experiment ends.

        config           the dict from the Configuration screen
        final_data       monitor.get_final_data()
        algorithm_output optional, e.g. {"iterations": 12, "sse": 345.6}

        Returns the saved summary, or None if the run was stopped (stopped runs are not saved).
        """
        if final_data["stopped"]:
            return None

        history = self.load_history()
        experiment_id = max((entry["id"] for entry in history), default=0) + 1

        summary = self.build_summary(experiment_id, config, final_data, algorithm_output)
        history.append(summary)

        self.write_json(self.history_file, history, indent=2)
        self.save_task_records(experiment_id, final_data["records"])
        self.update_chart_files(history)

        return summary

    def build_summary(self, experiment_id, config, final_data, algorithm_output):
        parameters = config["parameters"]
        execution = config["execution"]
        data = config["data"]   # 2D numpy array: rows = points, columns = dimensions

        mode = execution["Execution Mode"]
        is_sequential = (mode == "Sequential")
        output = algorithm_output or {}

        # .get: a missing key gives None instead of crashing
        return {
            "id": experiment_id,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "algorithm": ALGORITHM_NAME,
            "mode": mode,

            # settings
            "points": data.shape[0],
            "dimensions": data.shape[1],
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

            # results of the algorithm itself (None until the algorithm provides them)
            "iterations": output.get("iterations"),
            "sse": output.get("sse"),
        }

    def save_task_records(self, experiment_id, records):
        """Stores the records compactly: workers renamed W1, W2... and times relative to the start."""
        start_of_run = min((r["start"] for r in records), default=0)
        worker_names = {}   # worker_id -> "W1", "W2", ... in order of first appearance
        rows = []
        for record in records:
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
        """Rebuilds chart 2 and chart 3 from the whole history."""
        self.write_json(self.charts_folder / "speedup.json", self.build_workers_chart(history))
        self.write_json(self.charts_folder / "chunk_size.json", self.build_chunk_size_chart(history))

    def build_workers_chart(self, history):
        """Chart 2: the biggest set of runs that share everything except the number of workers."""
        runs = largest_group(history, "workers")
        ordered = sorted(runs.values(), key=lambda run: run["workers"])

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

    def build_chunk_size_chart(self, history):
        """Chart 3: the biggest set of runs that share everything except the chunk size."""
        chunked_runs = [run for run in history if run["chunk_size"] is not None]   # Sequential has no chunks
        if not chunked_runs:
            return {"mode": None, "points": None, "workers": None, "rows": []}

        runs = largest_group(chunked_runs, "chunk_size")
        ordered = sorted(runs.values(), key=lambda run: run["chunk_size"])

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
        timeline_id  id of the experiment shown in chart 4 (worker timeline)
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

    # ---------- small helpers ----------

    def read_json(self, path):
        with open(path) as file:
            return json.load(file)

    def write_json(self, path, data, indent=None):
        with open(path, "w") as file:
            json.dump(data, file, indent=indent)


# Quick test: from the Project folder run  python -m Engine.ResultsEngine
# (saves into a temporary folder, so your real SavedResults stays untouched)
if __name__ == "__main__":
    import tempfile

    import numpy as np
    from Engines.FakeExperiment import run_fake_experiment
    from Engines.MonitoringEngine import MonitoringEngine

    engine = ResultsEngine(tempfile.mkdtemp())
    data = np.zeros((100000, 2))

    def fake_run(mode, workers, chunk_size, total_time):
        """Saves one fake experiment with a chosen total time."""
        config = {
            "data": data,
            "parameters": {"Number of clusters (K)": 5, "Maximum iterations": 100, "Random seed": 42},
            "execution": {"Execution Mode": mode, "Number of Workers": workers, "Chunk Size": chunk_size,
                          "Task Scheduling": "Static", "Number of Repetitions": 1,
                          "Load Balancing": "Disabled", "Dask Fault Tolerance": "Disabled"},
        }
        monitor = MonitoringEngine(total_tasks=5, mode=mode)
        run_fake_experiment(monitor, 5)
        final_data = monitor.get_final_data()
        final_data["total_time"] = total_time   # fake times, so the charts have something to show
        return engine.save_experiment(config, final_data, {"iterations": 12, "sse": 345.6})

    fake_run("Sequential", 1, 100, 40.0)     # id 1
    fake_run("Multi-Core", 1, 100, 42.0)     # id 2
    fake_run("Multi-Core", 2, 100, 22.0)     # id 3
    fake_run("Multi-Core", 4, 100, 12.0)     # id 4
    fake_run("Multi-Core", 4, 1000, 9.0)     # id 5   different chunk size
    fake_run("Multi-Core", 4, 10000, 11.0)   # id 6   different chunk size
    fake_run("Distributed", 4, 100, 15.0)    # id 7   other mode: must NOT appear in the charts below

    print("History rows:", len(engine.load_history()))

    # the newest run is Distributed (one run only), but the charts show the BIGGEST sets:
    print("speedup.json   :", engine.load_chart("speedup"))        # Multi-Core, chunk 100: workers 1, 2, 4
    print("chunk_size.json:", engine.load_chart("chunk_size"))     # Multi-Core, 4 workers: chunks 100, 1000, 10000

    fake_run("Multi-Core", 4, 10000, 10.5)   # id 8   replaces id 6 (same settings, newer wins)
    print("chunk_size.json:", engine.load_chart("chunk_size"))     # chunk 10000 is now 10.5

    engine.save_report_data(time_ids=[1, 4, 7], timeline_id=4)
    print("report_time.json:", engine.load_chart("report_time"))
    timeline = engine.load_chart("report_timeline")
    print("report_timeline.json:", {k: v for k, v in timeline.items() if k != "rows"}, "rows:", len(timeline["rows"]))

    # a stopped run is not saved
    monitor = MonitoringEngine(total_tasks=5, mode="Multi-Core")
    monitor.stop()
    run_fake_experiment(monitor, 5)
    print("stopped run saved?", engine.save_experiment({}, monitor.get_final_data()) is not None)
