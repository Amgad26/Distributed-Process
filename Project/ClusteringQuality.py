import glob
import hashlib
import json
import os

import numpy as np

HISTORY_PATH = "Project/SavedResults/history.json"
DATA_FOLDERS = ["SavedResults", "."]   # the 1,000,000 file may sit next to Main.py


def fingerprint(data):
    # same as ResultsEngine._data_fingerprint, so a CSV matches the data_hash of its runs
    contiguous = np.ascontiguousarray(np.asarray(data))
    return hashlib.sha256(contiguous.tobytes()).hexdigest()[:16]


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


def sse(data, centers, block=200_000):
    """Sum of squared distances from every point to its nearest center."""
    centers = np.asarray(centers, dtype=float)
    total = 0.0
    for start in range(0, len(data), block):
        part = data[start:start + block]
        dist = ((part[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        total += dist.min(axis=1).sum()
    return total


def main():
    with open(HISTORY_PATH) as f:
        history = json.load(f)
    runs = list(history.values()) if isinstance(history, dict) else list(history)
    datasets = load_datasets(DATA_FOLDERS)

    cache = {}
    groups = {}
    for run in runs:
        found = datasets.get(run["data_hash"])
        if found is None or not run.get("centroids"):
            continue
        key = (run["data_hash"], tuple(map(tuple, run["centroids"])))
        if key not in cache:
            cache[key] = sse(found[1], run["centroids"])
        groups.setdefault((found[0], run["points"], run["clusters"]), []).append((run, cache[key]))

    print(f"{'file':>24} {'points':>8} {'K':>3} {'mode':>12} {'workers':>8} {'iter':>5} {'SSE':>18}")
    for (name, points, k), items in sorted(groups.items(), key=lambda g: (g[0][1], g[0][2])):
        seen = set()
        for run, value in sorted(items, key=lambda x: (x[0]["mode"], x[0]["workers"])):
            row = (run["mode"], run["workers"], run["iterations"], round(value, 3))
            if row in seen:
                continue
            seen.add(row)
            print(f"{name:>24} {points:>8} {k:>3} {run['mode']:>12} {run['workers']:>8} {run['iterations']:>5} {value:>18,.1f}")
        values = [v for _, v in items]
        spread = (max(values) - min(values)) / max(values) * 100
        print(f"{'':>24} -> difference between runs: {spread:.6f}%")
        print()

    skipped = [r["id"] for r in runs if r["data_hash"] not in datasets]
    if skipped:
        print(f"{len(skipped)} runs skipped: no CSV file in {' or '.join(DATA_FOLDERS)} matches their data.")


main()
