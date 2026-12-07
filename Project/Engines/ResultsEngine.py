import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

import numpy as np
from numpy.random import randint

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_FOLDER = BASE_DIR / "SavedResults"
HISTORY_FILE = "history.json"
SIMILAR_MAP_FILE = "similar_map.json"
WORKERS_FILE = "workers_data.json"
MAX_TIMELINE_TASKS = 150

SETTINGS = [
    "data_hash", "mode", "points", "clusters", "max_iterations", "seed",
    "workers", "chunk_size", "scheduling", "load_balancing", "fault_tolerance",
]

PROBLEM_FIELDS = [
    "data_hash",
    "points",
    "clusters",
    "max_iterations",
    "seed",
]

DIST_ONLY_FIELDS = {"scheduling", "load_balancing", "fault_tolerance"}


def same_problem(run_a, run_b):
    """True if two runs share the same dataset and K-Means parameters."""
    return all(run_a.get(key) == run_b.get(key) for key in PROBLEM_FIELDS)

def same_parallel_scale(run_a, run_b):
    """True if two parallel runs share problem fields plus workers and chunk_size."""
    return same_problem(run_a, run_b) and (
        run_a.get("workers") == run_b.get("workers")
        and run_a.get("chunk_size") == run_b.get("chunk_size")
    )

def _normalized_value(run, key):
    if key in DIST_ONLY_FIELDS and run.get("mode") != "Distributed":
        return "-"
    return run.get(key)

def same_except(run, reference, varying):
    return all(
        _normalized_value(run, key) == _normalized_value(reference, key)
        for key in SETTINGS
        if key != varying
    )

class ResultsEngine:
    """Receives a finished experiment from MainWindow. Plain Python, no PyQt."""

    def _read_json(self, path, default):
        if not path.exists() or path.stat().st_size == 0:
            return default
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            return default
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return default

    def __init__(self):
        self.folder_path = Path(DEFAULT_FOLDER)
        if not self.folder_path.exists(): self.folder_path.mkdir(parents=True)
        self.history_file = self.folder_path / Path(HISTORY_FILE)
        self.similar_map_file = self.folder_path / Path(SIMILAR_MAP_FILE)
        self.workers_file = self.folder_path / Path(WORKERS_FILE)
        self.config = None  # the settings the user chose (from the Configuration screen)
        self.final_data = None  # what happened during the run (from monitor.get_final_data())

        self.history = self._read_json(self.history_file, {})
        self.similar_map = {}
        self.workers_data = self._read_json(self.workers_file, {})
        self.rebuild_similar_map()

    def rebuild_similar_map(self):
        all_history = dict(self.history)
        self.similar_map = {}
        self.history = {}

        for run_id, run in all_history.items():
            sid = str(run_id)
            run_copy = dict(run)
            run_copy["id"] = str(run_copy.get("id", sid))
            self.map_new_run(run_copy)
            self.history[sid] = run_copy

    def _write_json_files(self, path=None):
        out_dir = Path(path) if path is not None else self.folder_path
        out_dir.mkdir(parents=True, exist_ok=True)

        (out_dir / HISTORY_FILE).write_text(
            json.dumps(
                self.history,
                indent=2,
                default=lambda obj: obj.tolist() if hasattr(obj, "tolist") else obj,
            ),
            encoding="utf-8",
        )
        (out_dir / SIMILAR_MAP_FILE).write_text(
            json.dumps(self.similar_map, indent=2),
            encoding="utf-8",
        )
        pruned_workers = {
            str(rid): rows[:MAX_TIMELINE_TASKS]
            for rid, rows in self.workers_data.items()
            if str(rid) in self.history
        }
        self.workers_data = pruned_workers
        (out_dir / WORKERS_FILE).write_text(
            json.dumps(
                self.workers_data,
                separators=(",", ":"),
                default=lambda obj: obj.tolist() if hasattr(obj, "tolist") else obj,
            ),
            encoding="utf-8",
        )

    def _get_id(self):
        if not self.history:
            return str(int(randint(100, 1000)))
        else:
            used_ids = {int(k) for k in self.history.keys()}
            new_id = int(randint(100, 1000))
            while new_id in used_ids:
                new_id = int(randint(100, 1000))
            return str(new_id)

    def _data_fingerprint(self, data):
        if data is None:
            return None
        arr = np.asarray(data)
        contiguous = np.ascontiguousarray(arr)
        return hashlib.sha256(contiguous.tobytes()).hexdigest()[:16]

    def save_experiment(self, config, final_data):
        """Called by MainWindow when the user clicks the Results button."""
        if final_data.get("stopped", False):  # stopped runs are not saved
            return

        self.config = config
        self.final_data = final_data

        run_id = self._get_id()

        record = {
            "id": str(run_id),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            **self.get_settings(),
            **self.get_measurements(),
        }

        run_id = str(record["id"])
        self.map_new_run(record)
        self.history[run_id] = record
        self.workers_data[run_id] = self.get_task_records()
        self._write_json_files()


    def map_new_run(self, run):
        """Called when a new run is created, before appending to self.history."""
        run_id = str(run["id"])
        self.similar_map[run_id] = {
            "report_time": [],
            "speedup": [],
            "chunk_size": [],
        }

        checks = [
            ("workers", "speedup"),
            ("chunk_size", "chunk_size"),
        ]

        new_mode = run.get("mode")

        for old_id, old_run in self.history.items():
            old_id = str(old_id)
            if old_id == run_id:
                continue
            self.similar_map.setdefault(
                old_id,
                {"report_time": [], "speedup": [], "chunk_size": []},
            )

            old_mode = old_run.get("mode")

            if same_problem(old_run, run):
                if old_id not in self.similar_map[run_id]["report_time"]:
                    self.similar_map[run_id]["report_time"].append(old_id)
                if run_id not in self.similar_map[old_id]["report_time"]:
                    self.similar_map[old_id]["report_time"].append(run_id)

            if old_mode == new_mode and same_problem(old_run, run):
                if old_id not in self.similar_map[run_id]["speedup"]:
                    self.similar_map[run_id]["speedup"].append(old_id)
                if run_id not in self.similar_map[old_id]["speedup"]:
                    self.similar_map[old_id]["speedup"].append(run_id)

            if old_mode == new_mode and same_except(old_run, run, "chunk_size"):
                if old_id not in self.similar_map[run_id]["chunk_size"]:
                    self.similar_map[run_id]["chunk_size"].append(old_id)
                if run_id not in self.similar_map[old_id]["chunk_size"]:
                    self.similar_map[old_id]["chunk_size"].append(run_id)


    # ---------- getting the data sent by the monitor ----------

    def get_settings(self):
        """The settings of the run, as one flat dict (taken from config)."""
        parameters = self.config["parameters"]
        execution = self.config["execution"]
        data = self.config.get("data")

        mode = execution["Execution Mode"]
        is_sequential = (mode == "Sequential")
        is_distributed = (mode == "Distributed")

        return {
            "mode": mode,
            "points": len(data) if data is not None else 0,
            "data_hash": self._data_fingerprint(data),
            "clusters": parameters.get("Number of clusters (K)"),
            "max_iterations": parameters.get("Maximum iterations"),
            "seed": parameters.get("Random seed"),
            "workers": 1 if is_sequential else execution.get("Number of Workers"),
            "chunk_size": "-" if is_sequential else execution.get("Chunk Size"),
            "scheduling": "-" if not is_distributed else execution.get("Task Scheduling"),
            "load_balancing": "-" if not is_distributed else execution.get("Load Balancing"),
            "fault_tolerance": "-" if not is_distributed else execution.get("Dask Fault Tolerance"),
        }

    def get_measurements(self):
        """What happened during the run, as one flat dict (taken from final_data)."""
        data = self.final_data

        out = {
            "total_time": round(data["total_time"], 3),
            "peak_ram_mb": round(data["peak_ram_mb"], 1),
            "tasks_completed": data["completed"],
            "tasks_failed": data["failed"],
            "iterations": data.get("iterations"),
            "centroids": data.get("centroids"),
            "ssd": data.get("ssd"),
        }
        if "fault_events" in data:
            out["fault_events"] = data.get("fault_events")
        return out

    def get_task_records(self):
        records = (self.final_data.get("records") or [])[:MAX_TIMELINE_TASKS]
        return [
            {
                "task_id": r.get("task_id"),
                "worker_id": r.get("worker_id"),
                "start": round(r["start"], 4) if r.get("start") is not None else None,
                "end": round(r["end"], 4) if r.get("end") is not None else None,
                "status": r.get("status"),
            }
            for r in records
            if isinstance(r, dict)
        ]

    def _find_run(self, run_id):
        return self.history.get(str(run_id))

    def load_chart(self, run_id, key, max_timeline_tasks=MAX_TIMELINE_TASKS):
        run_id = str(run_id)

        base_run = self._find_run(run_id)
        if base_run is None:
            return {"rows": []}

        if base_run["mode"] == "Sequential" and key == "chunk_size":
            return {"rows": []}

        runs = []

        if key != "report_timeline":
            ids = [run_id] + [str(i) for i in self.similar_map.get(run_id, {}).get(key, []) if str(i) != run_id]
            runs = [r for r in (self._find_run(i) for i in ids) if r is not None]


        if key == "report_time":
            modes = {"Sequential": [], "Multi-Core": [], "Distributed": []}
            for run in runs:
                modes[run["mode"]].append(float(run["total_time"]))

            rows = []
            for mode, times in modes.items():
                avg = round(sum(times) / len(times), 3) if times else 0
                rows.append({"label": mode, "time": avg})

            return {"rows": rows}

        elif key == "speedup":
            res = {"mode": base_run["mode"],"points": base_run["points"], "chunk_size": base_run["chunk_size"], "baseline_workers": 1, "rows": []}
            if base_run["mode"] == "Sequential":
                res["rows"].append({
                    "workers": 1,
                    "speedup": 1.0,
                    "efficiency": 1.0,
                })
                return res

            report_ids = [run_id] + [
                str(i) for i in self.similar_map.get(run_id, {}).get("report_time", []) if str(i) != run_id
            ]
            seq_times = [
                float(r["total_time"])
                for r in (self._find_run(i) for i in report_ids)
                if r is not None and r.get("mode") == "Sequential"
            ]

            if not seq_times:
                return res

            t1 = sum(seq_times) / len(seq_times)

            by_workers = {}
            for run in runs:
                if run.get("mode") != base_run["mode"]:
                    continue
                w = int(run["workers"])
                if w > 0:
                    by_workers.setdefault(w, []).append(float(run["total_time"]))

            for w in sorted(by_workers):
                tn = sum(by_workers[w]) / len(by_workers[w])
                speedup = round(t1 / tn, 3) if tn > 0 else 0.0
                efficiency = round(speedup / w, 3)
                res["rows"].append({
                    "workers": w,
                    "speedup": speedup,
                    "efficiency": efficiency,
                })

            return res

        elif key == "chunk_size":
            res = {"mode": base_run["mode"], "workers": base_run["workers"], "points": base_run["points"], "rows": []}
            chunks = {}
            for run in runs:
                c = run["chunk_size"]
                chunks.setdefault(c, []).append(float(run["total_time"]))

            for c, times in chunks.items():
                avg = round(sum(times) / len(times), 3) if times else 0
                res["rows"].append({"chunk_size": c, "time": avg})

            return res
        else:
            res = {"mode": base_run["mode"], "workers": base_run["workers"], "rows": []}
            for row in self.workers_data.get(run_id, [])[:max_timeline_tasks]:
                    res["rows"].append([
                        row.get("task_id"),
                        row.get("worker_id"),
                        row.get("start"),
                        row.get("end"),
                        row.get("status"),
                    ])
            return res

    def load_history(self):
        return self.history

    def export_csv(self, path):
        DEFAULT_H_HEADERS = [
            "run_id", "timestamp", "data_hash", "mode", "points", "clusters",
            "max_iterations", "seed", "workers", "chunk_size", "scheduling",
            "load_balancing", "fault_tolerance", "total_time", "peak_ram_mb",
            "tasks_completed", "tasks_failed", "iterations", "centroids",
        ]
        DEFAULT_W_HEADERS = ["run_id", "task_id", "worker_id", "start", "end"]

        out_dir = Path(path)
        out_dir.mkdir(parents=True, exist_ok=True)

        h_path = out_dir / "history.csv"
        w_path = out_dir / "workers.csv"

        h_rows = []
        w_rows = []
        for run_id, run in self.history.items():
            sid = str(run_id)
            h_rows.append({"run_id": sid, **{k: v for k, v in run.items() if k != "id"}})

            for task in self.workers_data.get(sid, []):
                if isinstance(task, dict):
                    w_rows.append({
                        "run_id": sid,
                        "task_id": task.get("task_id"),
                        "worker_id": task.get("worker_id"),
                        "start": task.get("start"),
                        "end": task.get("end")
                    })

        h_headers = list(dict.fromkeys(k for r in h_rows for k in r)) or DEFAULT_H_HEADERS
        with h_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=h_headers, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(h_rows)

        w_headers = list(dict.fromkeys(k for r in w_rows for k in r)) or DEFAULT_W_HEADERS
        with w_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=w_headers, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(w_rows)

    def get_all_experiments_data(self):
        pass
