import threading
from math import ceil

from MonitoringEngine import MonitoringEngine
from Project.Algorithms.KMeans import run_kmeans
# from FakeExperiment import run_fake_experiment

def calculate_total_tasks(config):
    """How many tasks the whole experiment will have at most (used by the progress bar).

    K-Means: every iteration runs one task per chunk, and we don't know how many
    iterations it will need, so we count the maximum.
    """
    parameters = config["parameters"]
    execution = config["execution"]
    points = len(config["data"])   # rows of the 2D numpy array

    if execution["Execution Mode"] == "Sequential":
        tasks_per_iteration = 1   # no chunks in sequential mode (confirm with Khamis)
    else:
        tasks_per_iteration = ceil(points / execution["Chunk Size"])
        
    return tasks_per_iteration * parameters["Maximum iterations"]
    


def experiment_start(config):
    """Called when the Start button is pressed.

    Creates the monitor, starts the experiment in its own thread (so the window
    stays responsive) and returns the monitor for the Live Monitor screen.
    """
    mode = config["execution"]["Execution Mode"]
    total_tasks = calculate_total_tasks(config)

    monitor = MonitoringEngine(total_tasks, mode)

    # ----- This is for when we integrate the real algorithm -----
    # the experiment runs in its own thread, so the window stays responsive
    def run():
        monitor.start()
        try:
            run_kmeans(config, monitor)
        finally:
            monitor.finish()   # always runs, so the screen never gets stuck

    threading.Thread(target=run, daemon=True).start()
    
    return monitor


    # ----- fake experiment: replace this block with the real algorithm (phase 7) -----
    
    # The fake experiment is slow per task, so it never runs more tasks than 60 times.
    # total_tasks = min(total_tasks, 60)
    
    # thread = threading.Thread(target=run_fake_experiment, args=(monitor, total_tasks), daemon=True)
    # thread.start()

