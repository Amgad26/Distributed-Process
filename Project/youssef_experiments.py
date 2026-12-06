"""Experiments for chunk size, scheduling and load balancing (brief sections 6.1 to 6.3).

Run from the Project folder, for example:
  python youssef_experiments.py --study chunk --points 10000 100000 1000000
  python youssef_experiments.py --study scheduling --points 100000 --workers 1 2 4 8
  python youssef_experiments.py --study balance --points 100000 --slow-worker-factor 3

Every configuration runs 3 times (brief section 7) and the table shows the averages.
The same table is appended to youssef_results.csv.
"""

import argparse
import csv
import os
import time
from dataclasses import replace

import numpy as np

from Algorithms.KMeans import KMeans
from Engines.MonitoringEngine import MonitoringEngine
import youssef_scheduling as scheduling
from youssef_load_balancing import busy_times, run_metrics

REPETITIONS = 3
CSV_FILE = "youssef_results.csv"


def make_dataset(n_points, seed=42):
    """Like the app's generated dataset: whole numbers from 0 to 999, 2 columns."""
    return np.random.default_rng(seed).integers(0, 1000, size=(n_points, 2))


def average(values):
    return sum(values) / len(values)


def sequential_reference(points, params):
    """The team's sequential K-Means, run 3 times: (centers, iterations, average seconds)."""
    seconds = []
    for _ in range(REPETITIONS):
        model = KMeans(points, params.n_clusters, params.seed)
        start = time.perf_counter()
        centers = np.asarray(model.compute_sequential(params.max_iter))
        seconds.append(time.perf_counter() - start)
    return centers, len(model.task_logs), average(seconds)      # one task log per iteration


def measure(points, params, reference):
    """Runs one configuration 3 times. Returns (row of averages, the last run)."""
    centers, iterations, sequential_seconds = reference
    runs = []
    for _ in range(REPETITIONS):
        monitor = MonitoringEngine(0, params.mode)       # the app's own monitor: gives the peak RAM
        monitor.start()
        result = scheduling.run_scheduled_kmeans(points, params, monitor)
        monitor.finish()
        result.update(run_metrics(result["records"], result["iteration_times"], result["worker_ids"]))
        result["peak_ram_mb"] = monitor.peak_ram
        result["same"] = (result["iterations"] == iterations
                          and np.allclose(result["centers"], centers, rtol=0, atol=1e-8))
        runs.append(result)

    row = {"points": len(points), "K": params.n_clusters, "mode": params.mode,
           "scheduling": params.scheduling, "load_balancing": params.load_balancing,
           "workers": runs[0]["n_workers"], "chunk_size": params.chunk_size,
           "tasks": runs[0]["n_tasks"], "iterations": runs[0]["iterations"]}
    for name in ("total_time", "startup_time", "utilization", "imbalance_ratio",
                 "overhead_estimate", "peak_ram_mb"):
        row[name] = average([run[name] for run in runs])
    row["speedup"] = sequential_seconds / row["total_time"]
    row["efficiency"] = row["speedup"] / row["workers"]
    row["same_as_sequential"] = all(run["same"] for run in runs)
    return row, runs[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--study", choices=["chunk", "scheduling", "balance"], required=True)
    parser.add_argument("--points", type=int, nargs="+", default=[100_000])
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--workers", type=int, nargs="+", default=[4])
    parser.add_argument("--chunk-size", type=int, default=10_000,
                        help="chunk size of the scheduling and balance studies")
    parser.add_argument("--chunks", type=int, nargs="+", default=[100, 1000, 10_000, 50_000],
                        help="chunk sizes of the chunk study")
    parser.add_argument("--modes", nargs="+", choices=["multiprocessing", "dask"],
                        default=["multiprocessing", "dask"])
    parser.add_argument("--max-iter", type=int, default=5)
    parser.add_argument("--slow-worker-factor", type=float, default=1.0,
                        help="EXPERIMENT ONLY, balance study: worker 1 is this many times slower")
    args = parser.parse_args()

    slow = args.slow_worker_factor if args.study == "balance" else 1.0
    base = scheduling.RunParams(n_clusters=args.k, max_iter=args.max_iter,
                                chunk_size=args.chunk_size, slow_worker_factor=slow)
    configurations = []
    for mode in args.modes:
        for workers in args.workers:
            params = replace(base, mode=mode, n_workers=workers)
            if args.study == "chunk":
                configurations += [replace(params, chunk_size=size) for size in args.chunks]
            elif args.study == "scheduling":
                configurations += [replace(params, scheduling=kind) for kind in scheduling.SCHEDULING_TYPES]
            else:   # static scheduling without and with load balancing
                configurations += [replace(params, scheduling="static", load_balancing=balanced)
                                   for balanced in (False, True)]

    rows = []
    for n_points in args.points:
        points = make_dataset(n_points)
        reference = sequential_reference(points, base)
        print(f"N={n_points}: sequential {reference[2]:.3f} s, {reference[1]} iterations")
        for params in configurations:
            row, last_run = measure(points, params, reference)
            rows.append(row)
            if args.study == "balance":
                busy = busy_times(last_run["records"], last_run["worker_ids"])
                print(f"  {params.mode} load balancing {'on ' if params.load_balancing else 'off'}: "
                      f"busy seconds per worker {[round(b, 2) for b in busy]}")

    print()
    print(f"{'points':>8} {'mode':15} {'sched':7} {'LB':3} {'w':>2} {'chunk':>6} {'tasks':>5} "
          f"{'time s':>8} {'start s':>7} {'speedup':>7} {'effic':>5} {'util':>5} {'imbal':>5} "
          f"{'ovh s':>6} {'RAM MB':>6} {'same':>4}")
    for r in rows:
        print(f"{r['points']:>8} {r['mode']:15} {r['scheduling']:7} "
              f"{'on' if r['load_balancing'] else 'off':3} {r['workers']:>2} {r['chunk_size']:>6} "
              f"{r['tasks']:>5} {r['total_time']:>8.3f} {r['startup_time']:>7.2f} {r['speedup']:>7.2f} "
              f"{r['efficiency']:>5.2f} {r['utilization']:>5.2f} {r['imbalance_ratio']:>5.2f} "
              f"{r['overhead_estimate']:>6.2f} {r['peak_ram_mb']:>6.0f} "
              f"{'yes' if r['same_as_sequential'] else 'NO':>4}")

    new_file = not os.path.exists(CSV_FILE)
    with open(CSV_FILE, "a", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved in {CSV_FILE}")


if __name__ == "__main__":      # required on Windows, also protects the Dask LocalCluster
    main()
