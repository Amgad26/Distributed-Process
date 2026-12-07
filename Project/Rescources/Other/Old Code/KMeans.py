import os
import time
from multiprocessing import Pool

import numpy as np
from dask.distributed import Client, LocalCluster, as_completed

# def compute_multiprocess(
#     self,
#     n_processes=None,
#     chunk_size=1000,
#     max_iter=100,
#     monitor=None,
#     scheduling="dynamic",
#     load_balancing=False,
# ):
#     workers = n_processes or (os.cpu_count() or 1)
#     centroids = self.centroids.copy()
#     chunks = KMeans.make_chunks(len(self.X), chunk_size)
#     self.task_logs = []
#     self.fault_events = []
#     task_id = 0
#     iterations = 0
#
#     scheduler = TaskScheduler(scheduling)
#     balancer = LoadBalancer(load_balancing)
#     assignment = scheduler.plan_iteration(len(chunks), workers)
#     seen_workers = []
#
#     if scheduler.mode == "static":
#         pools = [Pool(1) for _ in range(workers)]
#         try:
#             for i in range(max_iter):
#                 if self._is_stop(monitor):
#                     break
#
#                 iterations += 1
#                 total_sums = np.zeros((self.n_clusters, self.X.shape[1]))
#                 total_counts = np.zeros(self.n_clusters)
#                 iter_records = []
#
#                 tasks = []
#                 for start, end in chunks:
#                     task_id += 1
#                     tasks.append((task_id, i, self.X[start:end], centroids, self.n_clusters))
#
#                 # Submit all tasks to their assigned worker pools first so they run in parallel
#                 async_results = []
#                 for slot, group in enumerate(assignment):
#                     pool = pools[slot % len(pools)]
#                     for idx in group:
#                         if 0 <= idx < len(tasks):
#                             async_results.append(pool.apply_async(_run_chunk, (tasks[idx],)))
#
#                 # Collect results across all pools
#                 for r in async_results:
#                     res, record = r.get()
#                     self._worker_finished(record, monitor)
#                     iter_records.append(record)
#
#                     w_id = record.get("worker_id")
#                     if w_id is not None and w_id not in seen_workers:
#                         seen_workers.append(w_id)
#
#                     if res is not None:
#                         part_sums, part_counts = res
#                         total_sums += part_sums
#                         total_counts += part_counts
#
#                     if self._is_stop(monitor):
#                         break
#
#                 if self._is_stop(monitor):
#                     break
#
#                 centroids, similar = self._update_centroids(centroids, total_sums, total_counts)
#                 if similar:
#                     break
#
#                 if balancer.enabled and seen_workers:
#                     speeds = balancer.measure_speeds(iter_records, seen_workers)
#                     assignment = scheduler.plan_iteration(
#                         len(chunks),
#                         len(seen_workers),
#                         chunks=chunks,
#                         speeds=speeds,
#                         load_balancer=balancer,
#                     )
#         finally:
#             for p in pools:
#                 p.terminate()
#             for p in pools:
#                 p.join()
#     else:
#         with Pool(workers) as p:
#             for i in range(max_iter):
#                 if self._is_stop(monitor):
#                     break
#
#                 iterations += 1
#                 total_sums = np.zeros((self.n_clusters, self.X.shape[1]))
#                 total_counts = np.zeros(self.n_clusters)
#
#                 tasks = []
#                 for start, end in chunks:
#                     task_id += 1
#                     tasks.append((task_id, i, self.X[start:end], centroids, self.n_clusters))
#
#                 for res, record in p.imap_unordered(_run_chunk, tasks):
#                     self._worker_finished(record, monitor)
#                     if res is not None:
#                         part_sums, part_counts = res
#                         total_sums += part_sums
#                         total_counts += part_counts
#
#                     if self._is_stop(monitor):
#                         break
#
#                 centroids, similar = self._update_centroids(centroids, total_sums, total_counts)
#                 if similar or self._is_stop(monitor):
#                     break
#
#     if monitor is not None:
#         monitor.final_report(iterations, centroids)
#
#     return centroids

def _run_chunk(args):
    task_id, iteration, chunk, centroids, n_clusters = args
    start = time.time()
    worker_id = os.getpid()
    try:
        res = KMeans.fit(chunk, centroids, n_clusters)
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
    }
    return res, record

class KMeans:
    def __init__(self, X, n_clusters, seed):
        self.X = X
        self.n_clusters = n_clusters
        rng = np.random.default_rng(seed)
        self.centroids = rng.uniform(np.amin(X, axis=0), np.amax(X, axis=0) , size=(self.n_clusters, X.shape[1]))
        self.task_logs = []


    @staticmethod
    def euclidean_distance(point, centroids):
        return np.sqrt(np.sum((centroids - point) ** 2, axis=1))

    @staticmethod
    def fit(chunk, centroids, n_clusters):
        partial_sums = np.zeros((n_clusters, chunk.shape[1]))
        counts = np.zeros(n_clusters)

        for x in chunk:
            dist = KMeans.euclidean_distance(x, centroids)
            idx = int(np.argmin(dist))
            partial_sums[idx] += x
            counts[idx] += 1

        return partial_sums, counts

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
        self.task_logs.append(record)
        if monitor is not None:
            monitor.record_task(record)

    def _is_stop(self, monitor):
        return bool(monitor is not None and getattr(monitor, "stop_requested", False))

    def compute_sequential(self, max_iter=100, monitor=None):
        centroids = self.centroids.copy()
        self.task_logs = []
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
                partial_sums, counts = res
                centroids, similar = self._update_centroids(centroids, partial_sums, counts)
                if similar or self._is_stop(monitor):
                    break

        if monitor is not None:
            centroids = np.asarray(centroids).tolist()
            monitor.final_report(iterations, centroids)

        return centroids
    

    def compute_multiprocess(self, n_processes=None, chunk_size=1000, max_iter=100, monitor=None):
        centroids = self.centroids.copy()
        chunks = [self.X[i: i + chunk_size] for i in range(0, len(self.X), chunk_size)]
        self.task_logs = []
        task_id = 0
        iterations = 0

        with Pool(n_processes) as p:
            for i in range(max_iter):
                if self._is_stop(monitor):
                    break

                iterations += 1
                total_sums = np.zeros((self.n_clusters, self.X.shape[1]))
                total_counts = np.zeros(self.n_clusters)

                tasks = []
                for chunk in chunks:
                    task_id += 1
                    tasks.append((task_id, i, chunk, centroids, self.n_clusters))

                for res, record in p.imap_unordered(_run_chunk, tasks):
                    self._worker_finished(record, monitor)
                    if res is not None:
                        part_sums, part_counts = res
                        total_sums += part_sums
                        total_counts += part_counts

                    if self._is_stop(monitor):
                        break

                centroids, similar = self._update_centroids(centroids, total_sums, total_counts)
                if similar or self._is_stop(monitor):
                    break

        if monitor is not None:
            monitor.final_report(iterations, centroids)

        return centroids

    def compute_distributed(self, n_workers=None, chunk_size=1000, max_iter=100, client=None , monitor=None):
        centroids = self.centroids.copy()
        chunks = [self.X[i: i + chunk_size] for i in range(0, len(self.X), chunk_size)]
        self.task_logs = []
        task_id = 0
        iterations = 0

        if client:
            cluster = None
            active_client = client
        else:
            cluster = LocalCluster(n_workers=n_workers, processes=True, threads_per_worker=1)
            active_client = Client(cluster)

        try:
            for i in range(max_iter):
                if self._is_stop(monitor):
                    break


                iterations += 1
                total_sums = np.zeros((self.n_clusters, self.X.shape[1]))
                total_counts = np.zeros(self.n_clusters)

                tasks = []
                for chunk in chunks:
                    task_id += 1

                    tasks.append(active_client.submit(_run_chunk, (task_id, i, chunk, centroids, self.n_clusters)))


                for task in as_completed(tasks):
                    res, record = task.result()
                    self._worker_finished(record, monitor)

                    if res is not None:
                        part_sums, part_counts = res
                        total_sums += part_sums
                        total_counts += part_counts

                    if self._is_stop(monitor):
                        active_client.cancel(tasks)
                        break


                centroids, similar = self._update_centroids(centroids, total_sums, total_counts)
                if similar or self._is_stop(monitor):
                    break
        finally:
            if not client:
                if active_client is not None:
                    active_client.close()
                if cluster is not None:
                    cluster.close()

        # if monitor is not None:
        #     monitor.final_report(iterations, centroids)

        if monitor is not None:
            try:
                monitor.final_report(iterations, np.asarray(centroids).tolist(), ssd=total_ssd)
            except Exception as e:
                print("[final_report error]:", repr(e))

        return centroids


def run_kmeans(config, monitor):
    X = config["data"]

    parameters = config["parameters"]
    n_clusters = parameters["Number of clusters (K)"]
    max_iter = parameters["Maximum iterations"]
    seed = parameters["Random seed"]

    execution = config["execution"]
    mode = execution["Execution Mode"]
    n_workers = execution["Number of Workers"]
    chunk_size = execution["Chunk Size"]

    km = KMeans(X=X, n_clusters=n_clusters, seed=seed)

    if mode.strip().lower() == "sequential":
        centroids = km.compute_sequential(max_iter, monitor)

    elif mode.strip().lower() == "multi_core":
        centroids = km.compute_multiprocess(n_workers, chunk_size, max_iter, monitor)

    else:
        centroids = km.compute_distributed(n_workers, chunk_size, max_iter, None, monitor)

    return centroids, km.task_logs

# flag = False
# if old_mode != new_mode:
#     if new_mode == "Sequential" or old_mode == "Sequential":
#         flag = same_problem(old_run, run)
#     elif new_mode in ("Multi-Core", "Distributed") and old_mode in ("Multi-Core", "Distributed"):
#         flag = same_parallel_scale(old_run, run)
#
# if flag:
#     if old_id not in self.similar_map[run_id]["report_time"]:
#         self.similar_map[run_id]["report_time"].append(old_id)
#     if run_id not in self.similar_map[old_id]["report_time"]:
#         self.similar_map[old_id]["report_time"].append(run_id)
#
# for field, key in checks:
#     if same_except(old_run, run, field) and old_run.get(field) != run.get(field):
#         if old_id not in self.similar_map[run_id][key]:
#             self.similar_map[run_id][key].append(old_id)
#         if run_id not in self.similar_map[old_id][key]:
#             self.similar_map[old_id][key].append(run_id)




