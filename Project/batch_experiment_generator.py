import json
import time
import pprint

import numpy as np

from Engines.ExperimentRunner import experiment_start
from Engines.ResultsEngine import ResultsEngine

# CHART_NUM = 4
# CONFIG_FILE_PATH = f"Project/SavedResults/Batch Experiments Configs/chart{CHART_NUM}.json"

CONFIG_FILE_PATH = f"Project/SavedResults/Batch Experiments Configs/extra.json"

# MODE = "PRINT"
MODE = "SAVE"

def build_config(entry):
    """Turns one JSON entry into the config dict that experiment_start expects."""
    config = dict(entry)

    seed = config.pop("seed")
    size = config.pop("data_size")

    rng = np.random.default_rng(seed)
    config["data"] = rng.uniform(1, 1000, size=(size, 2))
    return config


if __name__ == "__main__":
    with open(CONFIG_FILE_PATH) as file:
        entries = json.load(file)

    results = ResultsEngine()

    for number, entry in enumerate(entries, start=1):
        print(f"Running experiment {number} of {len(entries)}...")

        config = build_config(entry)
        monitor = experiment_start(config)

        # experiment_start returns immediately, so wait for the run to end
        while not monitor.finished:
            time.sleep(0.5)

        # a crashed run never calls final_report(), so iterations stays None
        if monitor.iterations is None:
            print(f"Experiment {number} failed, not saved.")
            continue

        if MODE == "PRINT":
            pprint.pprint(monitor.get_final_data())
        else:
            results.save_experiment(config, monitor.get_final_data())

        print(f"Experiment {number} saved.")
