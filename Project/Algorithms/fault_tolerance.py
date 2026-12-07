import time
import os
import signal

class DaskFaultTolerance:
    def __init__(self, client, monitor=None):
        self.client = client
        self.monitor = monitor
        self.events = []

    def get_alive_workers(self):
        try:
            workers = (self.client.scheduler_info(n_workers=-1) or {}).get("workers", {})
            return sorted(workers.keys())
        except Exception:
            return []

    def record_event(self, event_type, iteration, task, detail, dead_worker=None):
        task_id, _, start, end = task
        event = {
            "timestamp": time.time(),
            "type": event_type,
            "iteration": iteration,
            "task_id": task_id,
            "chunk_start": start,
            "chunk_end": end,
            "dead_worker": dead_worker,
            "detail": detail,
        }
        self.events.append(event)
        if self.monitor is not None and hasattr(self.monitor, "record_event"):
            self.monitor.record_event(event)
        return event

    def should_reschedule(self, fut, pinned_addr, alive_addrs, exc=None):
        if pinned_addr is not None and pinned_addr not in alive_addrs:
            return True, f"Pinned worker {pinned_addr} is no longer active"
        if exc is not None:
            return True, f"Task raised {type(exc).__name__}: {exc}"
        status = getattr(fut, "status", None)
        if status in ("error", "cancelled", "lost"):
            return True, f"Future ended with status={status}"
        return False, ""

    @staticmethod
    def choose_target_address(scheduling, spec_idx, alive_addrs):
        if scheduling == "static" and alive_addrs:
            return alive_addrs[spec_idx % len(alive_addrs)]
        return None

    @staticmethod
    def kill_worker(client):
        try:
            info = client.scheduler_info(n_workers=-1) or {}
            workers = sorted((info.get("workers") or {}).keys())
        except Exception:
            return None, None

        # --- EDIT: need at least 2 workers so surviving workers can finish/reschedule ---
        if len(workers) < 2:
            return None, None
        # --- END EDIT ---

        addr = workers[0]
        pid = None
        try:
            res = client.run(os.getpid, workers=[addr])
            pid = res.get(addr) if isinstance(res, dict) else None
        except Exception:
            pid = None

        if pid is not None:
            try:
                os.kill(pid, signal.SIGTERM)
            except Exception:
                pass

        return addr, pid
