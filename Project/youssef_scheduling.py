"""Static and dynamic task scheduling for multiprocessing and Dask (brief section 6.1).

STATIC   Before an iteration starts we already decided which worker runs which task.
DYNAMIC  Tasks wait in a queue; a worker gets the next one when it becomes free.

The whole dataset is sent to every worker ONCE (Pool initializer, or Dask scatter).
After that a task carries only its chunk range and the current centers.

Every function that runs inside a worker is at the top level of this file, because
on Windows each new process imports this file again to find it.
"""

import multiprocessing
import os
import queue
import time
from dataclasses import dataclass

import numpy as np

from Algorithms.KMeans import KMeans        # the team's K-Means (imports dask)
from youssef_chunking import make_chunks
from youssef_load_balancing import measure_speeds, split_by_speed, split_equal

import distributed

SCHEDULING_TYPES = ("static", "dynamic")


# ===========================================================================
# Run parameters
# ===========================================================================
@dataclass
class RunParams:
    mode: str = "multiprocessing"     # "multiprocessing" or "dask"
    n_clusters: int = 5
    max_iter: int = 100
    seed: int = 42
    n_workers: int = 4
    chunk_size: int = 1000            # OUR chunk size: data points per task
    scheduling: str = "dynamic"       # "static" or "dynamic"
    load_balancing: bool = False
    slow_worker_factor: float = 1.0   # EXPERIMENT ONLY: 1.0 = off, 3.0 = worker 1 is 3x slower


def params_from_config(config):
    """Turns the dict of ConfigurationScreen.get_experiment_config() into RunParams.
    The key names come from AlgorithmParameter.py."""
    parameters, execution = config["parameters"], config["execution"]
    return RunParams(
        mode="dask" if execution["Execution Mode"] == "Distributed" else "multiprocessing",
        n_clusters=parameters["Number of clusters (K)"],
        max_iter=parameters["Maximum iterations"],
        seed=parameters["Random seed"],
        n_workers=execution["Number of Workers"],
        chunk_size=execution["Chunk Size"],
        scheduling=execution["Task Scheduling"].lower(),
        load_balancing=execution["Load Balancing"] == "Enabled",
    )


# ===========================================================================
# Code that runs INSIDE a worker
# ===========================================================================
def compute_task(points, task, centers, extra_slowness=1.0):
    """Runs one task and measures it.

    task            (task_id, iteration, chunk_start, chunk_end)
    extra_slowness  EXPERIMENT ONLY. 3.0 = sleep so the task takes three times
                    longer, to imitate a slow worker. 1.0 = normal.
    Returns (partial_sums, counts, record). The record has the keys of the team's
    MonitoringEngine.record_task, plus iteration, chunk_start and chunk_end.
    """
    task_id, iteration, chunk_start, chunk_end = task
    start = time.time()                    # wall clock: comparable between processes
    timer = time.perf_counter()            # precise stopwatch for the duration
    try:
        sums, counts = KMeans.fit(points[chunk_start:chunk_end], centers, len(centers))
        status, error = "done", None
    except Exception as problem:
        sums, counts, status, error = None, None, "failed", str(problem)

    if extra_slowness > 1.0:
        time.sleep((extra_slowness - 1.0) * (time.perf_counter() - timer))

    record = {"task_id": task_id, "worker_id": os.getpid(), "start": start,
              "end": start + (time.perf_counter() - timer), "status": status, "error": error,
              "iteration": iteration, "chunk_start": chunk_start, "chunk_end": chunk_end}
    return sums, counts, record


# Each multiprocessing worker process keeps its own copy of these two values.
_worker_points = None
_worker_slot = None       # 0, 1, 2, ... : "which worker am I"


def _init_worker(points, fixed_slot, ready_counter, process_ids):
    """Pool initializer: runs once in every new worker process."""
    global _worker_points, _worker_slot
    _worker_points = points                      # the dataset arrives here, once
    with ready_counter.get_lock():
        _worker_slot = ready_counter.value if fixed_slot is None else fixed_slot
        process_ids[_worker_slot] = os.getpid()
        ready_counter.value += 1


def _process_task(numbered_task):
    index, task, centers, slow_factor = numbered_task
    slowness = slow_factor if _worker_slot == 0 else 1.0     # only worker 0 can be slowed
    return index, compute_task(_worker_points, task, centers, slowness)


def _dask_task(points, task, centers, slow_address, slow_factor):
    slowness = slow_factor if distributed.get_worker().address == slow_address else 1.0
    return compute_task(points, task, centers, slowness)


# ===========================================================================
# Multiprocessing
# ===========================================================================
class MultiprocessingRunner:
    """Keeps the worker processes alive for all iterations of one run.

    static   n_workers separate Pools of ONE process each. Tasks put into pool 2
             can only ever run in process 2, so the split is really fixed.
    dynamic  one Pool of n_workers processes with one shared task queue.
    """

    def __init__(self, points, n_workers, scheduling, slow_worker_factor=1.0):
        started = time.perf_counter()
        self.n_workers = n_workers
        self.scheduling = scheduling
        self.slow_worker_factor = slow_worker_factor
        self.pools = []

        context = multiprocessing.get_context("spawn")     # the only method Windows has
        ready = context.Value("i", 0)                      # counts workers that finished starting
        process_ids = context.Array("q", n_workers)        # process id of every worker
        try:
            if scheduling == "static":
                for slot in range(n_workers):
                    self.pools.append(context.Pool(1, _init_worker, (points, slot, ready, process_ids)))
            else:
                self.pools.append(context.Pool(n_workers, _init_worker, (points, None, ready, process_ids)))

            # Wait until every worker is ready, so a slow start is not counted as imbalance.
            deadline = time.time() + 120
            while ready.value < n_workers:
                if time.time() > deadline:
                    raise RuntimeError("Worker processes did not start. Is your script missing "
                                       "the  if __name__ == '__main__':  guard?")
                time.sleep(0.01)
            self.worker_ids = list(process_ids)            # in slot order
        except BaseException:
            self.close()
            raise
        self.startup_time = time.perf_counter() - started

    def execute(self, tasks, centers, assignment=None, on_result=None, should_stop=None):
        """Runs all tasks of one iteration.

        Returns (results, stopped); results[i] belongs to tasks[i]
        (None if it never finished because Stop was pressed).
        """
        results = [None] * len(tasks)
        numbered = [(index, task, centers, self.slow_worker_factor)
                    for index, task in enumerate(tasks)]

        if self.scheduling == "static":
            finished = queue.Queue()    # the two callbacks put finished results here
            for slot, task_indexes in enumerate(assignment):
                for index in task_indexes:
                    self.pools[slot].apply_async(_process_task, (numbered[index],),
                                                 callback=finished.put, error_callback=finished.put)
            waiting = len(tasks)
            while waiting > 0:
                if should_stop is not None and should_stop():
                    return results, True
                try:
                    answer = finished.get(timeout=0.2)
                except queue.Empty:
                    continue
                if isinstance(answer, BaseException):
                    raise answer
                index, value = answer
                results[index] = value
                waiting -= 1
                if on_result is not None:
                    on_result(value)
        else:
            # chunksize=1 is multiprocessing's OWN setting (tasks handed out per request).
            # It is not our project's chunk size.
            for index, value in self.pools[0].imap_unordered(_process_task, numbered, chunksize=1):
                results[index] = value
                if on_result is not None:
                    on_result(value)
                if should_stop is not None and should_stop():
                    return results, True
        return results, False

    def close(self):
        for pool in self.pools:
            pool.terminate()
        for pool in self.pools:
            pool.join()
        self.pools = []


# ===========================================================================
# Dask
# ===========================================================================
class DaskRunner:
    """Runs the tasks on a Dask cluster (a LocalCluster unless a client is given).

    static   every task is pinned to one worker: workers=[address], allow_other_workers=False
    dynamic  no restriction: Dask's default scheduler decides

    Fault tolerance with static pinning: a task pinned to a dead worker would wait
    forever. So execute() notices that a pinned worker disappeared, cancels its
    unfinished tasks and pins them to the workers that are still alive.
    """

    CHECK_EVERY = 0.5       # seconds between "is my worker still alive?" checks

    def __init__(self, points, n_workers, scheduling, slow_worker_factor=1.0, client=None):
        started = time.perf_counter()
        self.scheduling = scheduling
        self.slow_worker_factor = slow_worker_factor
        self.cluster = None
        self.client = client
        self.owns_client = client is None
        try:
            if self.owns_client:
                self.cluster = distributed.LocalCluster(
                    n_workers=n_workers, threads_per_worker=1, processes=True,
                    dashboard_address=":0")         # any free port
                self.client = distributed.Client(self.cluster)
                self.client.wait_for_workers(n_workers, timeout=120)
            self._read_workers()
            self.slow_address = self.addresses[0]
            # send the dataset once; broadcast=True gives every worker its own copy
            self.data = self.client.scatter(points, broadcast=True, hash=False)
        except BaseException:
            self.close()
            raise
        self.startup_time = time.perf_counter() - started

    def _read_workers(self):
        process_ids = self.client.run(os.getpid)          # address -> process id
        self.addresses = sorted(process_ids)
        self.worker_ids = [process_ids[address] for address in self.addresses]
        self.n_workers = len(self.addresses)
        self.workers_changed = False

    def _submit(self, task, centers, address):
        options = {"pure": False}                         # never reuse an old result
        if address is not None:
            options.update(workers=[address], allow_other_workers=False)
        return self.client.submit(_dask_task, self.data, task, centers,
                                  self.slow_address, self.slow_worker_factor, **options)

    def execute(self, tasks, centers, assignment=None, on_result=None, should_stop=None):
        """Same contract as MultiprocessingRunner.execute."""
        if self.workers_changed:
            self._read_workers()
        results = [None] * len(tasks)

        pinned_to = [None] * len(tasks)
        if self.scheduling == "static":
            for slot, task_indexes in enumerate(assignment):
                for index in task_indexes:
                    # the % only matters if a worker was lost since the plan was made
                    pinned_to[index] = self.addresses[slot % len(self.addresses)]

        pending = {self._submit(task, centers, pinned_to[i]): i for i, task in enumerate(tasks)}
        next_check = 0.0
        while pending:
            if should_stop is not None and should_stop():
                self.client.cancel(list(pending))
                return results, True
            if self.scheduling == "static" and time.time() >= next_check:
                self._move_tasks_of_dead_workers(pending, pinned_to, tasks, centers)
                next_check = time.time() + self.CHECK_EVERY

            finished = [future for future in pending if future.done()]
            if finished:
                # gather() raises the task's error if there is one
                for future, value in zip(finished, self.client.gather(finished)):
                    results[pending.pop(future)] = value
                    if on_result is not None:
                        on_result(value)
            else:
                time.sleep(0.01)
        return results, False

    def _move_tasks_of_dead_workers(self, pending, pinned_to, tasks, centers):
        alive = sorted(self.client.scheduler_info(n_workers=-1)["workers"])
        stuck = [(future, index) for future, index in pending.items()
                 if not future.done() and pinned_to[index] not in alive]
        if not stuck:
            return
        if not alive:
            raise RuntimeError("All Dask workers are gone")
        self.workers_changed = True
        print(f"[static scheduling] a worker disappeared: moving {len(stuck)} task(s) "
              f"to the {len(alive)} remaining worker(s)", flush=True)
        for number, (future, index) in enumerate(stuck):
            del pending[future]
            self.client.cancel([future])
            pinned_to[index] = alive[number % len(alive)]
            pending[self._submit(tasks[index], centers, pinned_to[index])] = index

    def close(self):
        if self.owns_client:
            if self.client is not None:
                self.client.close()
            if self.cluster is not None:
                self.cluster.close()
            self.client = self.cluster = None


# ===========================================================================
# The whole K-Means run
# ===========================================================================
def make_runner(params, points, client=None):
    if params.n_workers < 1:
        raise ValueError("n_workers must be at least 1")
    if params.scheduling not in SCHEDULING_TYPES:
        raise ValueError(f"scheduling must be one of {SCHEDULING_TYPES}, got {params.scheduling!r}")
    if params.mode == "multiprocessing":
        return MultiprocessingRunner(points, params.n_workers, params.scheduling,
                                     params.slow_worker_factor)
    if params.mode == "dask":
        return DaskRunner(points, params.n_workers, params.scheduling,
                          params.slow_worker_factor, client)
    raise ValueError(f"mode must be 'multiprocessing' or 'dask', got {params.mode!r}")


def run_scheduled_kmeans(points, params, monitor=None, client=None):
    """A complete K-Means run in multiprocessing or Dask mode.

    monitor  optional MonitoringEngine: record_task() is called for every task and
             stop_requested is read before every iteration and after every task
    client   optional existing Dask client (otherwise a LocalCluster is created)
    """
    model = KMeans(points, params.n_clusters, params.seed)    # the team's K-Means
    centers = model.centroids.copy()                          # same start as every mode
    runner = make_runner(params, points, client)
    try:
        chunks = make_chunks(len(points), params.chunk_size)
        assignment = None
        if params.scheduling == "static":
            assignment = split_equal(len(chunks), runner.n_workers)

        def on_result(value):
            if monitor is not None:
                monitor.record_task(value[2])

        def should_stop():
            return bool(monitor is not None and monitor.stop_requested)

        records, iteration_times = [], []
        stopped = converged = False
        run_started = time.perf_counter()
        for iteration in range(params.max_iter):
            if should_stop():
                stopped = True
                break
            iteration_started = time.perf_counter()
            first_task_id = 1 + iteration * len(chunks)          # task ids never repeat in a run
            tasks = [(first_task_id + number, iteration, start, end)
                     for number, (start, end) in enumerate(chunks)]
            results, stopped = runner.execute(tasks, centers, assignment, on_result, should_stop)
            if stopped:
                break                # never update the centers from half an iteration

            sums = np.zeros(centers.shape)
            counts = np.zeros(len(centers))
            for task_sums, task_counts, record in results:      # task order: same numbers every run
                if record["status"] != "done":
                    raise RuntimeError(f"Task {record['task_id']} failed: {record['error']}")
                sums += task_sums
                counts += task_counts
                records.append(record)
            if counts.sum() != len(points):
                raise RuntimeError(f"{counts.sum():.0f} points counted, expected {len(points)}")

            # the team's own update rule and convergence test
            centers, converged = model._update_centroids(centers, sums, counts)
            iteration_times.append(time.perf_counter() - iteration_started)
            if converged:
                break

            # static load balancing: plan the next iteration from the speeds just measured
            if params.scheduling == "static" and params.load_balancing:
                speeds = measure_speeds([r[2] for r in results], runner.worker_ids)
                assignment = split_by_speed(chunks, speeds)

        return {
            "centers": centers,
            "iterations": len(iteration_times),
            "stopped": stopped,
            "records": records,
            "iteration_times": iteration_times,
            "total_time": time.perf_counter() - run_started,    # the iterations only
            "startup_time": runner.startup_time,                # starting workers + sending the data
            "n_tasks": len(chunks),                             # per iteration
            "n_workers": runner.n_workers,
            "worker_ids": list(runner.worker_ids),
        }
    finally:
        runner.close()


# ===========================================================================
# Entry point for the app
# ===========================================================================
def run_kmeans_with_scheduling(config, monitor):
    """Same signature and return value as run_kmeans(config, monitor) in KMeans.py."""
    if config["execution"]["Execution Mode"] == "Sequential":
        parameters = config["parameters"]
        model = KMeans(config["data"], parameters["Number of clusters (K)"], parameters["Random seed"])
        centers = model.compute_sequential(parameters["Maximum iterations"], monitor)
        return centers, model.task_logs

    result = run_scheduled_kmeans(config["data"], params_from_config(config), monitor)
    if monitor is not None and not result["stopped"]:
        monitor.final_report(result["iterations"], result["centers"].tolist())   # a list: it is saved as JSON
    return result["centers"].tolist(), result["records"]
