PROBLEM_FIELDS = ["data_hash", "points", "clusters", "max_iterations", "seed"]
MIN_REPEATS = 3


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def compute_time(tasks):
    return sum(t["end"] - t["start"] for t in tasks)


def comm_overhead(run, tasks):
    """Seconds lost on sending data / collecting results / starting workers.
    total time minus the time the workers really spent computing (per worker)."""
    if run["mode"] == "Sequential" or not tasks:
        return None
    return max(run["total_time"] - compute_time(tasks) / run["workers"], 0.0)


def evaluate(history, workers_data):
    """One row per (problem, mode, workers, chunk size), averaged over the repeated runs.
    history: dict id -> run (or a list of runs), workers_data: dict id -> task records."""
    runs = list(history.values()) if isinstance(history, dict) else list(history)

    groups = {}
    for run in runs:
        problem = tuple(run.get(f) for f in PROBLEM_FIELDS)
        key = problem + (run["mode"], run["workers"], run["chunk_size"],
                         run.get("scheduling", "-"), run.get("load_balancing", "-"),
                         run.get("fault_tolerance", "-"))
        groups.setdefault(key, []).append(run)

    sequential_time = {}
    for key, group in groups.items():
        if key[len(PROBLEM_FIELDS)] == "Sequential":
            sequential_time[key[:len(PROBLEM_FIELDS)]] = mean(r["total_time"] for r in group)

    rows = []
    for key, group in groups.items():
        first = group[0]
        n = first["workers"]
        t_n = mean(r["total_time"] for r in group)
        t_1 = sequential_time.get(key[:len(PROBLEM_FIELDS)])

        speedup = t_1 / t_n if t_1 and t_n else None
        efficiency = speedup / n if speedup is not None else None

        tasks_of = lambda r: workers_data.get(str(r["id"]), [])
        overhead = mean(o for o in (comm_overhead(r, tasks_of(r)) for r in group) if o is not None)
        compute = mean(compute_time(tasks_of(r)) for r in group if tasks_of(r))

        rows.append({
            "mode": first["mode"],
            "points": first["points"],
            "clusters": first["clusters"],
            "workers": n,
            "chunk_size": first["chunk_size"],
            "scheduling": first.get("scheduling", "-"),
            "load_balancing": first.get("load_balancing", "-"),
            "fault_tolerance": first.get("fault_tolerance", "-"),
            "runs": len(group),
            "time": t_n,
            "speedup": speedup,
            "efficiency": efficiency,
            "memory_mb": mean(r["peak_ram_mb"] for r in group),
            "compute_time": compute,
            "overhead": overhead,
            "overhead_pct": overhead / t_n * 100 if overhead is not None and t_n else None,
            "iterations": mean(r["iterations"] for r in group if r.get("iterations") is not None),
        })

    rows.sort(key=lambda r: (r["points"], r["clusters"], r["mode"], r["workers"], str(r["chunk_size"])))
    return rows


def scalability(rows, mode, chunk_size=None):
    """Speedup as the workers grow and as the dataset grows.
    Returns (by_workers, by_size):
      by_workers[points][workers] = speedup
      by_size[workers][points] = speedup"""
    by_workers, by_size = {}, {}
    for r in rows:
        if r["mode"] != mode or r["speedup"] is None:
            continue
        if chunk_size is not None and r["chunk_size"] != chunk_size:
            continue
        by_workers.setdefault(r["points"], {})[r["workers"]] = r["speedup"]
        by_size.setdefault(r["workers"], {})[r["points"]] = r["speedup"]
    return by_workers, by_size


def missing_repeats(rows, minimum=MIN_REPEATS):
    """Rows that were run fewer than the required 3 times."""
    return [r for r in rows if r["runs"] < minimum]


def print_table(rows):
    def fmt(v, digits=3):
        return "-" if v is None else (f"{v:.{digits}f}" if isinstance(v, float) else str(v))

    header = ["mode", "points", "K", "workers", "chunk", "sched", "balance", "fault", "runs", "time", "S(n)", "E(n)", "RAM MB", "overhead s", "overhead %"]
    print("  ".join(f"{h:>10}" for h in header))
    for r in rows:
        line = [r["mode"], r["points"], r["clusters"], r["workers"], r["chunk_size"],
                r["scheduling"], r["load_balancing"], r["fault_tolerance"], r["runs"],
                fmt(r["time"]), fmt(r["speedup"]), fmt(r["efficiency"]),
                fmt(r["memory_mb"], 1), fmt(r["overhead"]), fmt(r["overhead_pct"], 1)]
        print("  ".join(f"{str(v):>10}" for v in line))
