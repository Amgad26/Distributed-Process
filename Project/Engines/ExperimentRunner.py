import threading
from math import ceil

from Engines.FakeExperiment import run_fake_experiment
from Engines.MonitoringEngine import MonitoringEngine


def calculate_total_tasks(config):
    """How many tasks the whole experiment will have at most (used by the progress bar).

    K-Means: every iteration runs one task per chunk, and we don't know how many
    iterations it will need, so we count the maximum.
    """
    parameters = config["parameters"]
    execution = config["execution"]

    if execution["Execution Mode"] == "Sequential":
        tasks_per_iteration = 1   # no chunks in sequential mode (confirm with Khamis)
    else:
        tasks_per_iteration = ceil(
            parameters["Number of points"] / execution["Chunk Size"]
        )

    return tasks_per_iteration * parameters["Maximum iterations"] * execution["Number of Repetitions"]
    


def experiment_start(config):
    """Called when the Start button is pressed.

    Creates the monitor, starts the experiment in its own thread (so the window
    stays responsive) and returns the monitor for the Live Monitor screen.
    """
    mode = config["execution"]["Execution Mode"]
    total_tasks = calculate_total_tasks(config)

    # ----- fake experiment: replace this block with the real algorithm (phase 7) -----
    
    # The fake experiment is slow per task, so it never runs more tasks than 60 times.
    total_tasks = min(total_tasks, 60)
    
    monitor = MonitoringEngine(total_tasks, mode)
    
    thread = threading.Thread(target=run_fake_experiment, args=(monitor, total_tasks), daemon=True)
    thread.start()

    return monitor
