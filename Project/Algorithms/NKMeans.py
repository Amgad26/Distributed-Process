import os
import time
from multiprocessing import get_context, Pool

import numpy as np
from dask.distributed import Client, LocalCluster, as_completed

from Algorithms.fault_tolerance import DaskFaultTolerance
from Algorithms.load_balancing import LoadBalancer
from Algorithms.scheduling import TaskScheduler


def _run_chunk_ref(chunk, task_id, iteration, centroids, n_clusters):
    return _run_chunk((task_id, iteration, chunk, centroids, n_clusters))

def _run_chunk(args):
    if len(args) == 6:
        task_id, iteration, chunk, centroids, n_clusters, slow_factor = args
    else:
        task_id, iteration, chunk, centroids, n_clusters = args
        slow_factor = 1.0

    start = time.time()
    t0 = time.perf_counter()

    try:
        from dask.distributed import get_worker
        worker_id = get_worker().address
    except Exception:
        worker_id = os.getpid()
    n_points = len(chunk)

    try:
        res = KMeans.fit(chunk, centroids, n_clusters)
        if slow_factor and slow_factor > 1.0:
            wait = time.perf_counter() - t0
            time.sleep((slow_factor - 1.0) * wait)
        status, error = "done", None
    except Exception as e:
        res, status, error = None, "failed", str(e)

    end = time.time()
    record = {
        "task_id": task_id,
        "worker_id": worker_id,
        "start": start,
        "end": end,
        "status": status,
        "error": error,
        "iteration": iteration,
        "n_points": n_points,
    }
    return res, record


class KMeans:
    def __init__(self, X, n_clusters, seed):
        self.X = np.asarray(X)
        self.n_clusters = int(n_clusters)
        rng = np.random.default_rng(seed)
        self.centroids = rng.uniform(np.amin(self.X, axis=0), np.amax(self.X, axis=0), size=(self.n_clusters, self.X.shape[1]))
        self.task_logs = []
        self.fault_events = []
        self.last_ssd = 0.0
        self.worker_ids = set()

    @staticmethod
    def make_chunks(n_points, chunk_size):
        if n_points < 0:
            raise ValueError("n_points must be non-negative")
        if chunk_size < 1:
            raise ValueError("chunk_size must be at least 1")
        return [(start, min(start + chunk_size, n_points)) for start in range(0, n_points, chunk_size)]

    @staticmethod
    def euclidean_distance(point, centroids):
        return np.sqrt(np.sum((centroids - point) ** 2, axis=1))

    @staticmethod
    def fit(chunk, centroids, n_clusters):
        partial_sums = np.zeros((n_clusters, chunk.shape[1]))
        counts = np.zeros(n_clusters)
        ssd = 0.0

        for x in chunk:
            dist = KMeans.euclidean_distance(x, centroids)
            idx = int(np.argmin(dist))
            partial_sums[idx] += x
            counts[idx] += 1
            ssd += float(dist[idx] ** 2)

        return partial_sums, counts, ssd

    def _update_centroids(self, centroids, sums, counts, tol=0.0001):
        clusters_centroids = []
        for idx in range(self.n_clusters):
            if counts[idx] > 0:
                clusters_centroids.append(sums[idx] / counts[idx])
            else:
                clusters_centroids.append(centroids[idx])

        clusters_centroids = np.asarray(clusters_centroids)
        similar = np.max(np.abs(centroids - clusters_centroids)) < tol
        return clusters_centroids, similar

    def _worker_finished(self, record, monitor):
        self.worker_ids.add(record["worker_id"])
        self.task_logs.append(record)
        if monitor is not None:
            monitor.record_task(record)

    def _is_stop(self, monitor):
        return bool(monitor is not None and getattr(monitor, "stop_requested", False))

    def _should_abort(self, client, monitor=None):
        return self._is_stop(monitor) or getattr(client, "status", None) == "closed"

    def _cancel_pending(self, client, pending):
        if not pending:
            return
        try:
            client.cancel(list(pending.keys()))
        except Exception:
            pass
        pending.clear()

    def compute_sequential(self, max_iter=100, monitor=None):
        centroids = self.centroids.copy()
        self.task_logs = []
        self.fault_events = []
        total_ssd = 0.0
        task_id = 0
        iterations = 0

        for i in range(max_iter):
            if self._is_stop(monitor):
                break

            iterations += 1
            task_id += 1
            res, record = _run_chunk((task_id, i, self.X, centroids, self.n_clusters))
            self._worker_finished(record, monitor)

            if res is not None:
                partial_sums, counts, part_ssd = res
                total_ssd = float(part_ssd)
                centroids, similar = self._update_centroids(centroids, partial_sums, counts)
                if similar or self._is_stop(monitor):
                    break

        self.last_ssd = total_ssd
        if monitor is not None:
            centroids = np.asarray(centroids).tolist()
            monitor.final_report(iterations, centroids, ssd=total_ssd)

        return centroids, total_ssd

    def compute_multiprocess(self, n_processes=None, chunk_size=1000, max_iter=100, monitor=None):
        centroids = self.centroids.copy()
        chunks = KMeans.make_chunks(len(self.X), chunk_size)
        self.task_logs = []
        self.fault_events = []
        total_ssd = 0.0
        task_id = 0
        iterations = 0

        with Pool(n_processes) as p:
            for i in range(max_iter):
                if self._is_stop(monitor):
                    break

                iterations += 1
                total_sums = np.zeros((self.n_clusters, self.X.shape[1]))
                total_counts = np.zeros(self.n_clusters)
                iter_ssd = 0.0

                tasks = []
                for start, end in chunks:
                    task_id += 1
                    tasks.append((task_id, i, self.X[start:end], centroids, self.n_clusters))

                for res, record in p.imap_unordered(_run_chunk, tasks):
                    self._worker_finished(record, monitor)
                    if res is not None:
                        part_sums, part_counts, part_ssd = res
                        total_sums += part_sums
                        total_counts += part_counts
                        iter_ssd += float(part_ssd)

                    if self._is_stop(monitor):
                        break

                total_ssd = iter_ssd
                centroids, similar = self._update_centroids(centroids, total_sums, total_counts)
                if similar or self._is_stop(monitor):
                    break

        self.last_ssd = total_ssd
        if monitor is not None:
            monitor.final_report(iterations, centroids, ssd=total_ssd)

        return centroids, total_ssd



    def compute_distributed(self, n_workers=None, chunk_size=1000, max_iter=100, client=None, monitor=None,
                            scheduling="dynamic", load_balancing=False, fault_tolerance=False):
        centroids = self.centroids.copy()
        chunks = KMeans.make_chunks(len(self.X), chunk_size)
        self.task_logs = []
        self.fault_events = []
        total_ssd = 0.0
        task_id = 0
        iterations = 0
        fault_mimicked = False
        last_killed_worker = None
        killed_workers = set()

        scheduler = TaskScheduler(scheduling)
        balancer = LoadBalancer(load_balancing)

        owns_cluster = client is None
        if owns_cluster:
            cluster = LocalCluster(
                n_workers=n_workers,
                processes=True,
                threads_per_worker=1,
                # nanny=False,
                dashboard_address=None,
            )
            active_client = Client(cluster)
        else:
            cluster = None
            active_client = client

        fault_handler = DaskFaultTolerance(active_client, monitor=monitor)
        chunk_futs = active_client.scatter([self.X[s:e] for s, e in chunks], hash=False)


        try:
            def get_surviving_workers():
                return [w for w in fault_handler.get_alive_workers() if w not in killed_workers]

            alive_addrs = get_surviving_workers() if scheduler.mode == "static" else []
            n_slots = len(alive_addrs) or (n_workers or (os.cpu_count() or 1))
            assignment = scheduler.plan_iteration(len(chunks), n_slots) if scheduler.mode == "static" else None

            chunk_to_slot = {}
            if assignment:
                for slot, idxs in enumerate(assignment):
                    for idx in idxs:
                        chunk_to_slot[idx] = slot

            for i in range(max_iter):
                if self._should_abort(active_client, monitor):
                    break

                iterations += 1
                total_sums = np.zeros((self.n_clusters, self.X.shape[1]))
                total_counts = np.zeros(self.n_clusters)
                iter_ssd = 0.0
                iter_records = []

                if scheduler.mode == "static" or killed_workers:
                    alive_addrs = get_surviving_workers()
                if scheduler.mode == "static" and alive_addrs:
                    assignment = scheduler.plan_iteration(len(chunks), len(alive_addrs))
                    chunk_to_slot = {
                        idx: slot
                        for slot, idxs in enumerate(assignment or [])
                        for idx in idxs
                    }

                pending = {}

                for chunk_idx, (start, end) in enumerate(chunks):
                    task_id += 1
                    slot = chunk_to_slot.get(chunk_idx, 0)
                    target_addr = None
                    if scheduler.mode == "static" and alive_addrs:
                        target_addr = fault_handler.choose_target_address("static", slot, alive_addrs)

                    if target_addr is not None:
                        fut = active_client.submit(
                            _run_chunk_ref, chunk_futs[chunk_idx], task_id, i, centroids, self.n_clusters,
                            workers=[target_addr], allow_other_workers=True, pure=False,
                        )
                    else:
                        fut = active_client.submit(
                            _run_chunk_ref, chunk_futs[chunk_idx], task_id, i, centroids, self.n_clusters,
                            pure=False,
                        )

                    pending[fut] = {
                        "task": (task_id, i, start, end),
                        "payload": (task_id, i, self.X[start:end], centroids, self.n_clusters),
                        "slot": slot,
                        "pinned_addr": target_addr,
                    }
                if self._should_abort(active_client, monitor):
                    self._cancel_pending(active_client, pending)
                    break

                ac = as_completed(list(pending.keys()))

                while pending:
                    if self._should_abort(active_client, monitor):
                        self._cancel_pending(active_client, pending)
                        break

                    try:
                        fut = next(ac)
                    except StopIteration:
                        break
                    except Exception:
                        continue

                    meta = pending.pop(fut)

                    fut_exc = None
                    res = None
                    record = None

                    try:
                        res, record = fut.result()
                    except Exception as e:
                        fut_exc = e

                    if fault_tolerance and (fut_exc is not None or meta["pinned_addr"] is not None):
                        alive_addrs = get_surviving_workers()
                        need_retry, reason = fault_handler.should_reschedule(
                            fut, meta["pinned_addr"], alive_addrs, exc=fut_exc
                        )
                    else:
                        need_retry, reason = False, ""

                    if fault_tolerance and (need_retry or fut_exc is not None):
                        if not reason and fut_exc is not None:
                            reason = f"Task raised {type(fut_exc).__name__}: {fut_exc}"

                        dead_addr = meta["pinned_addr"] or last_killed_worker
                        if scheduler.mode == "static" and alive_addrs:
                            new_addr = fault_handler.choose_target_address("static", meta["slot"], alive_addrs)
                        else:
                            new_addr = None

                        ev = fault_handler.record_event(
                            "reschedule",
                            i,
                            meta["task"],
                            reason,
                            dead_worker=dead_addr
                        )
                        self.fault_events.append(ev)

                        try:
                            fut.cancel()
                        except Exception:
                            pass

                        if self._should_abort(active_client, monitor):
                            break

                        if new_addr:
                            retry_fut = active_client.submit(
                                _run_chunk,
                                meta["payload"],
                                workers=[new_addr],
                                allow_other_workers=True,
                                pure=False,
                            )
                        else:
                            retry_fut = active_client.submit(_run_chunk, meta["payload"], pure=False)

                        meta["pinned_addr"] = new_addr
                        pending[retry_fut] = meta
                        ac.add(retry_fut)
                        continue

                    if fut_exc is not None:
                        raise fut_exc

                    self._worker_finished(record, monitor)
                    iter_records.append(record)

                    if res is not None:
                        part_sums, part_counts, part_ssd = res
                        total_sums += part_sums
                        total_counts += part_counts
                        iter_ssd += float(part_ssd)

                    if self._should_abort(active_client, monitor):
                        self._cancel_pending(active_client, pending)
                        break

                if self._should_abort(active_client, monitor):
                    break

                total_ssd = iter_ssd
                centroids, similar = self._update_centroids(centroids, total_sums, total_counts)
                if similar:
                    break

                if fault_tolerance and not fault_mimicked and iterations >= 1:
                    killed_addr, killed_pid = DaskFaultTolerance.kill_worker(active_client)
                    fault_mimicked = True
                    if killed_addr is not None:
                        last_killed_worker = killed_addr
                        killed_workers.add(killed_addr)
                        ev = fault_handler.record_event(
                            "worker_killed",
                            i,
                            (0, i, 0, 0),
                            f"Killed worker {killed_addr} (pid={killed_pid})",
                            dead_worker=killed_addr
                        )
                        self.fault_events.append(ev)

                if scheduler.mode == "static" and balancer.enabled:
                    alive_addrs = get_surviving_workers()
                    if alive_addrs:
                        speeds = balancer.measure_speeds(iter_records, alive_addrs)
                        assignment = scheduler.plan_iteration(
                            len(chunks), len(alive_addrs), chunks=chunks, speeds=speeds, load_balancer=balancer
                        )
                        chunk_to_slot = {
                            idx: slot
                            for slot, idxs in enumerate(assignment or [])
                            for idx in idxs
                        }

        except Exception as e:
            if type(e).__name__ == "ClosedClientError":
                pass
            else:
                import traceback
                print("[compute_distributed error]:", repr(e))
                traceback.print_exc()
                raise
        finally:
            if owns_cluster:
                if active_client is not None:
                    try:
                        active_client.close()
                    except Exception:
                        pass
                if cluster is not None:
                    try:
                        cluster.close()
                    except Exception:
                        pass

        self.last_ssd = total_ssd
        if monitor is not None:
            try:
                monitor.final_report(iterations, np.asarray(centroids).tolist(), ssd=total_ssd)
            except Exception as e:
                print("[final_report error]:", repr(e))

        return centroids, total_ssd
def run_kmeans(config, monitor=None):
    X = config["data"]

    parameters = config["parameters"]
    n_clusters = parameters["Number of clusters (K)"]
    max_iter = parameters["Maximum iterations"]
    seed = parameters["Random seed"]

    execution = config.get("execution", {})
    mode = str(execution.get("Execution Mode", "Sequential")).strip().lower()
    n_workers = execution.get("Number of Workers", 4)
    chunk_size = execution.get("Chunk Size", 100)
    scheduling = str(execution.get("Task Scheduling", "dynamic")).strip().lower()
    load_balancing = execution.get("Load Balancing") in (True, "Enabled", "enabled")
    fault_tolerance = execution.get("Dask Fault Tolerance") in (True, "Enabled", "enabled")

    km = KMeans(X=X, n_clusters=n_clusters, seed=seed)

    if mode == "sequential":
        centroids, ssd = km.compute_sequential(max_iter=max_iter, monitor=monitor)
    elif mode in ("multi_core", "multi-core", "multiprocessing"):
        centroids, ssd = km.compute_multiprocess(
            n_processes=n_workers,
            chunk_size=chunk_size,
            max_iter=max_iter,
            monitor=monitor,
        )
    else:
        centroids, ssd = km.compute_distributed(
            n_workers=n_workers,
            chunk_size=chunk_size,
            max_iter=max_iter,
            client=None,
            monitor=monitor,
            scheduling=scheduling,
            load_balancing=load_balancing,
            fault_tolerance=fault_tolerance
        )
        
    return centroids, ssd, km.task_logs
