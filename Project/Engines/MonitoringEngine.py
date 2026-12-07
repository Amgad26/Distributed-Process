import threading
import time
from pprint import pprint

import psutil

# A worker counts as "Active" if it finished a task less than this many seconds ago
ACTIVE_SECONDS = 3


class MonitoringEngine:
    """Collects task records while an experiment runs and builds snapshots.

    Plain Python, no PyQt. The algorithm calls record_task() for every
    finished task, and the Live Monitor screen calls get_snapshot() on a timer.

    Several threads use this object at once (the experiment, the CPU/RAM
    sampler, and the GUI timer), so every method that reads or changes the
    shared numbers does it inside `with self.lock:`.
    """

    def __init__(self, total_tasks, mode=""):
        self.total_tasks = total_tasks   # used for the progress bar
        self.mode = mode                 # "Sequential", "Multi-Core", "Distributed"

        # Run state
        self.start_time = None
        self.end_time = None
        self.finished = False
        self.stop_requested = False      # the algorithm should check this and stop
        self.stopped = False             # True if the run ended because of the Stop button

        # Task data
        self.records = []                # every task record received (used by the Results engine)
        self.completed = 0
        self.failed = 0
        self.dead_workers = []
        
        # Filled by final_report() when the algorithm finishes
        self.iterations = None
        self.centroids = None
        self.ssd = None

        # Per-worker stats for the worker table: worker_id -> numbers
        self.workers = {}

        # System stats, updated by the sampler thread
        self.cpu = 0.0                   # % of the whole machine
        self.ram = 0.0                   # % of system RAM used by us + our worker processes
        self.peak_ram = 0.0              # highest RAM seen, in MB (for the report)

        self.lock = threading.Lock()
        self._stop_sampling = threading.Event()
        

    # ---------- controls ----------

    def start(self):
        self.start_time = time.time()
        # daemon=True: the thread dies automatically when the app closes
        threading.Thread(target=self._sample_system, daemon=True).start()

    def finish(self):
        """Call when the experiment is over (completed or stopped)."""
        self.end_time = time.time()
        self.stopped = self.stop_requested
        self.finished = True
        self._stop_sampling.set()        # tells the sampler thread to exit

    def stop(self):
        """Called by the Stop button. The algorithm decides when to actually stop."""
        self.stop_requested = True

    # ---------- data coming from the algorithm ----------

    def record_task(self, record):
        """record = {"task_id", "worker_id", "start", "end", "status", "error"}"""
        with self.lock:
            self.records.append(record)

            # Create the worker's row the first time we see it
            worker = self.workers.setdefault(
                record["worker_id"], {"tasks_done": 0, "busy_time": 0.0, "last_end": 0.0}
            )
            worker["last_end"] = record["end"]   # used to decide Active / Idle

            if record["status"] == "done":
                self.completed += 1
                worker["tasks_done"] += 1
            else:
                self.failed += 1

            worker["busy_time"] += record["end"] - record["start"]
    
    def final_report(self, iterations, centroids, ssd=None):
        """The algorithm calls this once, when K-Means finishes:
        how many iterations it needed"""
        with self.lock:
            # int() turn numpy numbers into plain Python ones, so they can be saved to JSON
            self.iterations = int(iterations)
            self.centroids = centroids
            self.ssd = ssd

    # ---------- CPU / RAM sampling (runs in its own thread) ----------

    def _sample_system(self):
        me = psutil.Process()
        total_memory = psutil.virtual_memory().total
        psutil.cpu_percent()             # the first call always returns 0, so prime it

        while not self._stop_sampling.is_set():
            # The workers are child processes, so add up our process and all its children
            used = 0
            for process in [me] + me.children(recursive=True):
                try:
                    used += process.memory_info().rss
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass                 # a worker died between listing and reading: skip it

            cpu = psutil.cpu_percent()

            with self.lock:
                self.cpu = cpu
                self.ram = used / total_memory * 100
                self.peak_ram = max(self.peak_ram, used / 1024 ** 2)

            self._stop_sampling.wait(0.5)    # sleep 0.5s, but wake up early if told to stop

    # ---------- data going to the Results engine ----------
    def get_final_data(self):
        """Everything the Results engine needs. Call it after finish()."""
        # pprint(self.workers)
        with self.lock:
            return {
                "mode": self.mode,
                "total_time": self.get_elapsed(),
                "peak_ram_mb": self.peak_ram,
                "completed": self.completed,
                "failed": self.failed,
                "stopped": self.stopped,
                "records": list(self.records),   # every task record (copy of the list)
                "iterations": self.iterations,
                "centroids": self.centroids,
                "ssd": self.ssd
            }

    # ---------- data going to the screen ----------

    def get_elapsed(self):
        # No lock here: only called from get_snapshot(), which already holds it
        if self.start_time is None:
            return 0.0
        # Stop the clock once the experiment is finished
        end = self.end_time if self.finished else time.time()
        return end - self.start_time

    def get_progress(self):
        """Progress in percent (0 to 100). Also called from inside the lock."""
        # A completed run jumps to 100%, a stopped run stays where it was
        if self.finished and not self.stopped:
            return 100.0
        if self.total_tasks == 0:
            return 0.0
        return min(100.0, self.completed / self.total_tasks * 100)

    def get_snapshot(self):
        with self.lock:
            # copy each worker's numbers (so the screen never changes our data) and add its status
            now = time.time()
            workers = {}
            for worker_id, stats in self.workers.items():
                row = dict(stats)
                is_active = (now - stats["last_end"] < ACTIVE_SECONDS) and not self.finished

                if worker_id in self.dead_workers:
                    row["status"] = "Dead"
                else:
                    row["status"] = "Active" if is_active else "Idle"
                
                workers[worker_id] = row

            return {
                "mode": self.mode,
                "elapsed": self.get_elapsed(),
                "progress": self.get_progress(),
                "active_workers": sum(1 for worker in workers.values() if worker.get("status") != "Dead"),
                "completed": self.completed,
                "failed": self.failed,
                "total_tasks": self.total_tasks,
                "stopped": self.stopped,
                "cpu": self.cpu,
                "ram": self.ram,
                "peak_ram": self.peak_ram,
                "workers": workers,
            }

    def record_event(self, event):
        """Gets called when reporting a dead worker"""
        self.dead_workers.append(event["dead_worker"])
