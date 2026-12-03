"""Pretends to run an experiment so the monitor and screens can be built
and tested without the real algorithms. Delete or ignore this file later."""

import multiprocessing
import random
import threading
import time

from Engines.MonitoringEngine import MonitoringEngine

FAKE_WORKER_IDS = [101, 102, 103, 104]   # stand-ins for os.getpid() values


def run_fake_task(monitor, task_id, fail_chance=0.05):
    """Simulates one task and reports it to the monitor, like a real worker would."""
    start = time.time()
    time.sleep(random.uniform(0.05, 0.2))       # pretend to work
    end = time.time()

    failed = random.random() < fail_chance
    monitor.record_task({
        "task_id": task_id,
        "worker_id": random.choice(FAKE_WORKER_IDS),
        "start": start,
        "end": end,
        "status": "failed" if failed else "done",
        "error": "fake error" if failed else None,
    })


def run_fake_experiment(monitor, total_tasks):
    """Runs all fake tasks. Stops early if the Stop button was pressed.
    (monitor.start() and monitor.finish() are called by the runner.)"""
    for task_id in range(total_tasks):
        if monitor.stop_requested:
            break
        run_fake_task(monitor, task_id)


def burn_cpu_and_memory():
    """Runs in a separate process: holds ~200 MB and keeps a core busy for 4 seconds."""
    data = bytearray(200 * 1024 * 1024)
    end = time.time() + 4
    while time.time() < end:
        sum(range(10000))


# Test: from the Project folder run  python -m Engine.FakeExperiment
# The experiment runs in one thread while the main thread reads snapshots,
# just like the GUI timer will do later.
if __name__ == "__main__":
    monitor = MonitoringEngine(total_tasks=40, mode="Multi-Core")

    # A child process, so you can see that RAM includes worker processes
    multiprocessing.Process(target=burn_cpu_and_memory).start()

    def work():
        run_fake_experiment(monitor, 40)
        monitor.finish()

    monitor.start()
    threading.Thread(target=work).start()

    time.sleep(0.1)
    while not monitor.finished:
        snap = monitor.get_snapshot()
        print(f"{snap['progress']:5.1f}%  done={snap['completed']}  failed={snap['failed']}  "
              f"cpu={snap['cpu']:5.1f}%  ram={snap['ram']:.2f}%  peak={snap['peak_ram']:.0f} MB")
        time.sleep(0.5)

    print("FINAL:", monitor.get_snapshot())
