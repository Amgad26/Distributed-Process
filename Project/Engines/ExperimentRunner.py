import math
import threading

from Engines.FakeExperiment import run_fake_experiment
from Engines.MonitoringEngine import MonitoringEngine
from GUIBuilder import EXECUTION_MODES

SEQUENTIAL, MULTI_CORE, DISTRIBUTED = EXECUTION_MODES

# NOTE: revise this 
def calculate_total_tasks(config, mode):
    """How many tasks one mode will have at most (used by the progress bar).

    Every K-Means iteration runs one task per chunk, and we don't know how many
    iterations it will need, so we count the maximum.
    """
    execution = config["execution"]

    if mode == SEQUENTIAL:
        tasks_per_iteration = 1   # no chunks in sequential mode (confirm with Khamis)
    else:
        tasks_per_iteration = math.ceil(config["data"].shape[0]  / execution["Chunk Size"])

    return (
        tasks_per_iteration
        * config["parameters"]["Maximum iterations"]
        * execution["Number of Repetitions"] # NOTE: this is just a place holder until I know what "NUmber of Repetitions" means 
    )


def run_algorithm(mode, config, monitor):
    """Runs K-Means in ONE mode and reports every finished task to the monitor.

    Fake for now. Phase 7: replace this body with the real algorithm, which must
    call monitor.record_task(record) per task and check monitor.stop_requested.
    """
    run_fake_experiment(monitor, monitor.total_tasks)


class Experiment:
    """One experiment = the same K-Means run in all three modes, one after the other.

    Every mode gets its own MonitoringEngine, kept in self.monitors, so the
    Results engine can compare them later (self.monitors["Sequential"].records, ...).
    The Live Monitor screen shows self.current_monitor.
    """

    def __init__(self, config):
        self.config = config
        self.monitors = {}            # mode -> MonitoringEngine
        self.current_monitor = None   # the mode that is running now
        self.finished = False         # True when all modes are done, or the run was stopped
        self.stopped = False          # True if it ended because of the Stop button
        self.stop_requested = False

    def start(self):
        # own thread, so the window stays responsive
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        """Called by the Stop button: stops the running mode and skips the remaining ones."""
        self.stop_requested = True
        if self.current_monitor is not None:
            self.current_monitor.stop()

    def _run(self):
        try:
            for mode in EXECUTION_MODES:
                if self.stop_requested:
                    break
                self._run_mode(mode)
        finally:
            # always runs, even if something crashed, so the screen never gets stuck
            self.stopped = self.stop_requested
            self.finished = True

    def _run_mode(self, mode):
        total_tasks = calculate_total_tasks(self.config, mode)
        total_tasks = min(total_tasks, 30)   # NOTE: fake only, remove with the fake experiment (The fake experiment is slow per task, so it never runs more tasks than this per mode)

        monitor = MonitoringEngine(total_tasks, mode)
        self.monitors[mode] = monitor
        self.current_monitor = monitor
        if self.stop_requested:   # Stop was pressed just before this mode began
            monitor.stop()

        monitor.start()
        try:
            run_algorithm(mode, self.config, monitor)
        finally:
            monitor.finish()

def experiment_start(config):
    """Called when the Start button is pressed. Starts the experiment and returns it."""
    experiment = Experiment(config)
    experiment.start()
    return experiment
