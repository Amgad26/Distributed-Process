import glob
import hashlib
import json
import os

import numpy as np
from sklearn.cluster import KMeans as SklearnKMeans

HISTORY_PATH = "Project/SavedResults/history.json"
DATA_FOLDERS = ["SavedResults", "."]   # the 1,000,000 file may sit next to Main.py
TOLERANCE = 1e-6                       # allowed difference between two sets of centers


def fingerprint(data):
    # same as the data_hash the app saves, so a CSV matches the runs made with it
    return hashlib.sha256(np.ascontiguousarray(np.asarray(data)).tobytes()).hexdigest()[:16]


def load_datasets(folders):
    datasets = {}
    for folder in folders:
        for path in glob.glob(os.path.join(folder, "*.csv")):
            try:
                data = np.loadtxt(path, delimiter=",", skiprows=1, ndmin=2)
            except Exception:
                continue
            datasets[fingerprint(data)] = (os.path.basename(path), data)
    return datasets


def initial_centers(data, k, seed):
    # exactly how the app picks them (Algorithms/NKMeans.py)
    rng = np.random.default_rng(seed)
    return rng.uniform(np.amin(data, axis=0), np.amax(data, axis=0), size=(k, data.shape[1]))


def main():
    with open(HISTORY_PATH) as f:
        history = json.load(f)
    runs = list(history.values()) if isinstance(history, dict) else list(history)
    datasets = load_datasets(DATA_FOLDERS)

    groups = {}
    for run in runs:
        if run["data_hash"] in datasets and run.get("centroids"):
            key = (run["data_hash"], run["clusters"], run["seed"], run["max_iterations"])
            groups.setdefault(key, []).append(run)

    print(f"{'file':>24} {'K':>3} {'mode':>12} {'workers':>8} {'iter':>5} {'sklearn iter':>13} "
          f"{'vs sklearn':>12} {'vs 1st run':>11}  result")
    problems = 0
    for (data_hash, k, seed, max_iter), items in sorted(groups.items(), key=lambda g: (len(datasets[g[0][0]][1]), g[0][1])):
        name, data = datasets[data_hash]
        start = initial_centers(data, k, seed)
        model = SklearnKMeans(n_clusters=k, init=start, n_init=1, algorithm="lloyd",
                              max_iter=max_iter, tol=0.0).fit(data)
        reference = np.asarray(items[0]["centroids"], dtype=float)
        shown = set()
        for run in sorted(items, key=lambda r: (r["mode"], r["workers"])):
            centers = np.asarray(run["centroids"], dtype=float)
            vs_sklearn = float(np.max(np.abs(centers - model.cluster_centers_)))
            vs_first = float(np.max(np.abs(centers - reference)))
            ok = vs_sklearn < TOLERANCE and vs_first < TOLERANCE and run["iterations"] == model.n_iter_
            problems += not ok
            row = (run["mode"], run["workers"], run["iterations"], round(vs_sklearn, 9), round(vs_first, 9))
            if row in shown:
                continue
            shown.add(row)
            print(f"{name:>24} {k:>3} {run['mode']:>12} {run['workers']:>8} {run['iterations']:>5} "
                  f"{model.n_iter_:>13} {vs_sklearn:>12.2e} {vs_first:>11.2e}  {'PASS' if ok else 'CHECK'}")
        print()

    skipped = [r["id"] for r in runs if r["data_hash"] not in datasets]
    if skipped:
        print(f"{len(skipped)} runs skipped: no CSV file in {' or '.join(DATA_FOLDERS)} matches their data.")
    print("All runs match scikit-learn." if problems == 0 else f"{problems} run(s) differ, see CHECK above.")


main()
