class LoadBalancer:
    def __init__(self, flag = False):
        self.enabled = bool(flag)

    @staticmethod
    def split_equal(n_tasks, n_workers):
        base, extra = divmod(max(0, n_tasks), n_workers)
        assignment = []
        next_task = 0
        for w in range(n_workers):
            count = base + (1 if w < extra else 0)
            assignment.append(list(range(next_task, next_task + count)))
            next_task += count
        return assignment

    @staticmethod
    def split_by_speed(chunks, speeds):
        total_points = sum(end - start for start, end in chunks)
        total_speed = sum(speeds)

        slice_ends = []
        running = 0.0
        for s in speeds:
            running += total_points * (s / total_speed)
            slice_ends.append(running)

        assignment = [[] for _ in speeds]
        worker = 0
        done_points = 0
        for task_index, (start, end) in enumerate(chunks):
            middle = done_points + max(0, end - start) / 2
            while worker < len(speeds) - 1 and middle > slice_ends[worker]:
                worker += 1
            assignment[worker].append(task_index)
            done_points += max(0, end - start)
        return assignment

    @staticmethod
    def measure_speeds(records, worker_ids):
        speeds = []
        for w_id in worker_ids:
            mine = [r for r in records if r.get("worker_id") == w_id and r.get("status") == "done"]
            busy = sum(max(0.0, float(r["end"]) - float(r["start"])) for r in mine)
            pts = sum(int(r.get("n_points", 0)) for r in mine)
            speeds.append((pts / busy) if busy > 0.0 else None)

        known = [s for s in speeds if s is not None]
        fallback = (sum(known) / len(known)) if known else 1.0
        return [fallback if s is None else s for s in speeds]

    @staticmethod
    def busy_times(records, worker_ids):
        return [
            sum(max(0.0, float(r["end"]) - float(r["start"])) for r in records if r.get("worker_id") == w_id)
            for w_id in worker_ids
        ]

    @staticmethod
    def imbalance_ratio(busy):
        if not busy:
            return 1.0
        avg = sum(busy) / len(busy)
        return (max(busy) / avg) if avg > 0.0 else 1.0