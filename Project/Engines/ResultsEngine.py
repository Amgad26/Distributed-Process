import csv
import json
from datetime import datetime
from pathlib import Path
from numpy.random import randint

# Relative to the folder the app is started from (normally Project/)
DEFAULT_FOLDER = "Project/SavedResults"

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
    """Receives a finished experiment from MainWindow. Plain Python, no PyQt."""

    def __init__(self):
        self.config = None       # the settings the user chose (from the Configuration screen)
        self.final_data = None   # what happened during the run (from monitor.get_final_data())

    def save_experiment(self, config, final_data):
        """Called by MainWindow when the user clicks the Results button."""
        if final_data["stopped"]:   # stopped runs are not saved
            return

        self.config = config
        self.final_data = final_data

        # next steps will go here

    # ---------- getting the data sent by the monitor ----------

    def get_settings(self):
        """The settings of the run, as one flat dict (taken from config)."""
        parameters = self.config["parameters"]
        execution = self.config["execution"]

        mode = execution["Execution Mode"]
        # The Config screen sends default workers/chunk size even in Sequential mode: ignore them
        is_sequential = (mode == "Sequential")

        # .get: a missing key gives None instead of crashing
        return {
            "mode": mode,
            "points": len(self.config["data"]),   # rows of the 2D numpy array
            "clusters": parameters.get("Number of clusters (K)"),
            "max_iterations": parameters.get("Maximum iterations"),
            "seed": parameters.get("Random seed"),
            "workers": 1 if is_sequential else execution.get("Number of Workers"),
            "chunk_size": None if is_sequential else execution.get("Chunk Size"),
            "scheduling": None if is_sequential else execution.get("Task Scheduling"),
            "load_balancing": None if is_sequential else execution.get("Load Balancing"),
            "fault_tolerance": None if is_sequential else execution.get("Dask Fault Tolerance"),
        }

    def get_measurements(self):
        """What happened during the run, as one flat dict (taken from final_data)."""
        data = self.final_data

        return {
            "total_time": round(data["total_time"], 3),
            "peak_ram_mb": round(data["peak_ram_mb"], 1),
            "tasks_completed": data["completed"],
            "tasks_failed": data["failed"],
            "iterations": data.get("iterations"),   # None if the algorithm never reported
            "centroids": data.get("centroids"),     # None if the algorithm never reported
        }

    def get_task_records(self):
        """One record per task: {"task_id", "worker_id", "start", "end", "status", "error"}."""
        return self.final_data["records"]
