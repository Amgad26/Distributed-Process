"""Tests for task scheduling, load balancing and chunk size.

From the folder that contains Project:
  python -m unittest discover -s Project -p "test_youssef_part.py" -v
The 1,000,000-point test is slow and runs only if the variable RUN_SLOW is 1.
"""

import os
import unittest

import numpy as np
import youssef_scheduling as scheduling
from Algorithms.KMeans import KMeans
from youssef_chunking import make_chunks
from youssef_load_balancing import (
    imbalance_ratio,
    run_metrics,
    split_by_speed,
    split_equal,
)

RUN_SLOW = os.environ.get("RUN_SLOW") == "1"


def blobs(n_points, seed=1):
    """Decimal (not whole) numbers around 5 places, so rounding differences can show up."""
    rng = np.random.default_rng(seed)
    places = rng.uniform(0, 100, size=(5, 2))
    return places[rng.integers(0, 5, n_points)] + rng.normal(0, 6, size=(n_points, 2))


def sequential_reference(points, max_iter=8):
    """The team's sequential K-Means: (centers, number of iterations)."""
    model = KMeans(points, 5, 42)
    centers = np.asarray(model.compute_sequential(max_iter))
    return centers, len(model.task_logs)          # one task log per iteration


class ChunkingTests(unittest.TestCase):
    def test_even_split(self):
        self.assertEqual(make_chunks(8, 4), [(0, 4), (4, 8)])

    def test_uneven_split_loses_and_repeats_no_point(self):
        self.assertEqual(make_chunks(10, 4), [(0, 4), (4, 8), (8, 10)])
        for n_points, size in [(10_000, 3_333), (100_001, 1_000), (1_000_000, 50_000)]:
            seen = np.zeros(n_points, dtype=int)
            for start, end in make_chunks(n_points, size):
                seen[start:end] += 1
            self.assertTrue(np.all(seen == 1))

    def test_chunk_larger_than_data_gives_one_task(self):
        self.assertEqual(make_chunks(5, 100), [(0, 5)])

    def test_invalid_chunk_size(self):
        with self.assertRaises(ValueError):
            make_chunks(10, 0)


class BalancingTests(unittest.TestCase):
    def test_split_equal(self):
        self.assertEqual(split_equal(10, 4), [[0, 1, 2], [3, 4, 5], [6, 7], [8, 9]])
        self.assertEqual(split_equal(2, 4), [[0], [1], [], []])

    def test_split_by_speed_gives_faster_workers_more(self):
        assignment = split_by_speed(make_chunks(1000, 10), [1.0, 3.0])
        self.assertEqual([len(tasks) for tasks in assignment], [25, 75])
        self.assertEqual(sorted(assignment[0] + assignment[1]), list(range(100)))

    def test_imbalance_ratio(self):
        self.assertAlmostEqual(imbalance_ratio([2.0, 2.0]), 1.0)
        self.assertAlmostEqual(imbalance_ratio([3.0, 1.0]), 1.5)

    def test_bad_runner_arguments(self):
        with self.assertRaises(ValueError):
            scheduling.make_runner(scheduling.RunParams(n_workers=0), blobs(100))
        with self.assertRaises(ValueError):
            scheduling.make_runner(scheduling.RunParams(scheduling="random"), blobs(100))
        with self.assertRaises(ValueError):
            scheduling.make_runner(scheduling.RunParams(mode="threads"), blobs(100))


class ParallelTests:
    """Compares a parallel run with the team's sequential K-Means.
    Runs once for multiprocessing and once for Dask (the two classes below)."""
    mode = None

    @classmethod
    def setUpClass(cls):
        cls.points = blobs(10_000)                 # the smallest required dataset
        cls.expected = sequential_reference(cls.points)

    def run_and_compare(self, points=None, expected=None, **settings):
        points = self.points if points is None else points
        centers, iterations = self.expected if expected is None else expected
        values = dict(mode=self.mode, max_iter=8, n_workers=2, chunk_size=700)
        values.update(settings)
        result = scheduling.run_scheduled_kmeans(points, scheduling.RunParams(**values))
        np.testing.assert_allclose(result["centers"], centers, rtol=0, atol=1e-8)
        self.assertEqual(result["iterations"], iterations)
        # one record per task, and in every iteration each point exactly once
        self.assertEqual(len(result["records"]), result["n_tasks"] * result["iterations"])
        for iteration in range(result["iterations"]):
            seen = np.zeros(len(points), dtype=int)
            for r in result["records"]:
                if r["iteration"] == iteration:
                    seen[r["chunk_start"]:r["chunk_end"]] += 1
            self.assertTrue(np.all(seen == 1))
        return result

    def test_static_matches_sequential(self):
        self.run_and_compare(scheduling="static")

    def test_dynamic_matches_sequential(self):
        self.run_and_compare(scheduling="dynamic")

    def test_static_load_balanced_matches_sequential(self):
        self.run_and_compare(scheduling="static", load_balancing=True)

    def test_chunk_size_that_does_not_divide_the_data(self):
        self.run_and_compare(scheduling="dynamic", chunk_size=3_333)

    def test_one_worker(self):
        for kind in scheduling.SCHEDULING_TYPES:
            result = self.run_and_compare(scheduling=kind, n_workers=1)
            self.assertEqual(len({r["worker_id"] for r in result["records"]}), 1)

    def test_more_workers_than_chunks(self):
        for kind in scheduling.SCHEDULING_TYPES:
            result = self.run_and_compare(scheduling=kind, n_workers=4, chunk_size=6_000)
            self.assertEqual(result["n_tasks"], 2)

    def test_chunk_larger_than_dataset(self):
        result = self.run_and_compare(scheduling="dynamic", chunk_size=50_000)
        self.assertEqual(result["n_tasks"], 1)

    def test_static_pins_tasks_to_workers(self):
        params = scheduling.RunParams(mode=self.mode, scheduling="static", n_workers=2,
                                      chunk_size=1_000, max_iter=3)
        result = scheduling.run_scheduled_kmeans(self.points, params)
        for r in result["records"]:
            slot = 0 if r["chunk_start"] < 5_000 else 1       # equal split: first half to worker 1
            self.assertEqual(r["worker_id"], result["worker_ids"][slot])

    def test_load_balancing_with_a_slow_worker(self):
        runs = [self.run_and_compare(scheduling="static", chunk_size=500, max_iter=4,
                                     load_balancing=balanced, slow_worker_factor=4.0,
                                     expected=sequential_reference(self.points, 4))
                for balanced in (False, True)]
        ratios = [run_metrics(run["records"], run["iteration_times"], run["worker_ids"])["imbalance_ratio"]
                  for run in runs]
        self.assertGreater(ratios[0], 1.3)           # the slow worker causes a clear imbalance
        self.assertLess(ratios[1], ratios[0])        # load balancing reduces it


class MultiprocessingTests(ParallelTests, unittest.TestCase):
    mode = "multiprocessing"


class DaskTests(ParallelTests, unittest.TestCase):
    mode = "dask"


class DaskWorkerLossTests(unittest.TestCase):
    """Kills one worker in the middle of a run (what the fault-tolerance demo does)."""

    def test_the_result_is_still_correct(self):
        import psutil
        distributed = scheduling.distributed
        points = blobs(30_000)
        centers, iterations = sequential_reference(points, 5)
        for kind in scheduling.SCHEDULING_TYPES:
            with distributed.LocalCluster(n_workers=3, threads_per_worker=1,
                                          dashboard_address=":0") as cluster, \
                    distributed.Client(cluster) as client:

                class KillingMonitor:
                    """Kills the last worker as soon as the first task result arrives."""
                    stop_requested = False
                    killed = False

                    def record_task(self, record):
                        if not self.killed:
                            self.killed = True
                            process_ids = client.run(os.getpid)       # address -> process id
                            psutil.Process(process_ids[max(process_ids)]).kill()

                monitor = KillingMonitor()
                params = scheduling.RunParams(mode="dask", scheduling=kind, n_workers=3,
                                              chunk_size=500, max_iter=5)
                result = scheduling.run_scheduled_kmeans(points, params, monitor, client)
            with self.subTest(scheduling=kind):
                self.assertTrue(monitor.killed)
                self.assertEqual(result["iterations"], iterations)
                np.testing.assert_allclose(result["centers"], centers, rtol=0, atol=1e-8)


class AppTests(unittest.TestCase):
    """The function the app calls (the shape of ConfigurationScreen.get_experiment_config())."""

    @staticmethod
    def config(mode):
        return {"data": blobs(3_000),
                "parameters": {"Number of clusters (K)": 5, "Maximum iterations": 4, "Random seed": 42},
                "execution": {"Execution Mode": mode, "Number of Workers": 2, "Task Scheduling": "Static",
                              "Chunk Size": 500, "Load Balancing": "Disabled",
                              "Dask Fault Tolerance": "Disabled"}}

    class Monitor:
        def __init__(self, stop_after=None):
            self.records, self.reports, self.stop_requested = [], [], False
            self.stop_after = stop_after

        def record_task(self, record):
            self.records.append(record)
            if self.stop_after is not None and len(self.records) >= self.stop_after:
                self.stop_requested = True

        def final_report(self, iterations, centers):
            self.reports.append((iterations, centers))

    def test_modes_and_results_reach_the_monitor(self):
        for mode in ("Sequential", "Multi-Core"):
            monitor = self.Monitor()
            scheduling.run_kmeans_with_scheduling(self.config(mode), monitor)
            self.assertGreater(len(monitor.records), 0)
            self.assertEqual(len(monitor.reports), 1)
            self.assertIsInstance(monitor.reports[0][1], list)      # JSON can save a list

    def test_stop_button(self):
        for kind in ("Static", "Dynamic"):
            config = self.config("Multi-Core")
            config["execution"]["Task Scheduling"] = kind
            monitor = self.Monitor(stop_after=2)
            scheduling.run_kmeans_with_scheduling(config, monitor)
            self.assertLess(len(monitor.records), 6 * 4)            # 6 tasks x 4 iterations
            self.assertEqual(monitor.reports, [])


class DatasetSizeTests(unittest.TestCase):
    @unittest.skipUnless(RUN_SLOW, "slow: set RUN_SLOW=1 to run the 1,000,000-point test")
    def test_1_000_000_points(self):
        points = blobs(1_000_000)                  # the largest required dataset
        centers, iterations = sequential_reference(points, 2)
        for mode in ("multiprocessing", "dask"):
            for kind in scheduling.SCHEDULING_TYPES:
                with self.subTest(mode=mode, scheduling=kind):
                    result = scheduling.run_scheduled_kmeans(points, scheduling.RunParams(
                        mode=mode, scheduling=kind, max_iter=2, n_workers=4, chunk_size=33_333))
                    np.testing.assert_allclose(result["centers"], centers, rtol=0, atol=1e-8)
                    self.assertEqual(result["iterations"], iterations)


if __name__ == "__main__":
    unittest.main()