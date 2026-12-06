"""Measuring imbalance and balancing the load (brief section 6.2).

Words used here
  busy time        seconds a worker spent computing tasks
  wall time        seconds one K-Means iteration took, seen from the main process
  utilization      busy time of all workers / (number of workers * wall time)
  imbalance ratio  longest busy time / average busy time   (1.0 = perfectly balanced)
  overhead         wall time - busy time of the busiest worker. An ESTIMATE of the time
                   spent creating tasks, sending data and collecting the results.

Load-balancing strategy (static scheduling only): after every iteration we measure
how many points per second each worker processed, and in the next iteration the
faster workers get more points. Dynamic scheduling already balances the load by
itself (a free worker takes the next task), so the option changes nothing there.
"""


def split_equal(n_tasks, n_workers):
    """Plain static split: neighbouring tasks, the same number for every worker.

    split_equal(10, 4) -> [[0, 1, 2], [3, 4, 5], [6, 7], [8, 9]]
    With more workers than tasks, the extra workers get an empty list.
    """
    base, extra = divmod(n_tasks, n_workers)
    assignment = []
    next_task = 0
    for worker in range(n_workers):
        count = base + (1 if worker < extra else 0)
        assignment.append(list(range(next_task, next_task + count)))
        next_task += count
    return assignment


def split_by_speed(chunks, speeds):
    """Load-balanced static split: each worker's share of the points follows its speed.

    chunks  list of (start, end)
    speeds  one number per worker (points per second, measured in the last iteration)

    Worker i owns a slice of the data proportional to speeds[i]. A task goes to the
    worker whose slice contains the middle of the task.
    """
    total_points = sum(end - start for start, end in chunks)
    total_speed = sum(speeds)

    slice_ends = []                 # slice_ends[i] = where worker i's slice ends
    running = 0.0
    for speed in speeds:
        running += total_points * speed / total_speed
        slice_ends.append(running)

    assignment = [[] for _ in speeds]
    worker = 0
    done_points = 0
    for task_index, (start, end) in enumerate(chunks):
        middle = done_points + (end - start) / 2
        while worker < len(speeds) - 1 and middle > slice_ends[worker]:
            worker += 1
        assignment[worker].append(task_index)
        done_points += end - start
    return assignment


def measure_speeds(records, worker_ids):
    """Points per second of every worker, from the task records of one iteration.
    A worker that ran nothing gets the average speed (we know nothing about it)."""
    speeds = []
    for worker_id in worker_ids:
        mine = [r for r in records if r["worker_id"] == worker_id]
        busy = sum(r["end"] - r["start"] for r in mine)
        points = sum(r["chunk_end"] - r["chunk_start"] for r in mine)
        speeds.append(points / busy if busy > 0 else None)
    known = [s for s in speeds if s is not None]
    average = sum(known) / len(known) if known else 1.0
    return [average if s is None else s for s in speeds]


def busy_times(records, worker_ids):
    """Busy seconds of every worker (0 for a worker that ran nothing)."""
    return [sum(r["end"] - r["start"] for r in records if r["worker_id"] == worker_id)
            for worker_id in worker_ids]


def imbalance_ratio(busy):
    """Longest busy time divided by the average busy time."""
    average = sum(busy) / len(busy)
    return max(busy) / average if average > 0 else 1.0


def run_metrics(records, iteration_times, worker_ids):
    """The numbers for one whole run (imbalance is computed per iteration, then averaged).

    records          all task records (each has an "iteration" key)
    iteration_times  wall time of every finished iteration
    """
    total_busy = overhead = ratios = 0.0
    for iteration, wall in enumerate(iteration_times):
        busy = busy_times([r for r in records if r["iteration"] == iteration], worker_ids)
        total_busy += sum(busy)
        overhead += max(0.0, wall - max(busy))
        ratios += imbalance_ratio(busy)
    return {
        "utilization": total_busy / (len(worker_ids) * sum(iteration_times)),
        "imbalance_ratio": ratios / len(iteration_times),
        "overhead_estimate": overhead,
    }
