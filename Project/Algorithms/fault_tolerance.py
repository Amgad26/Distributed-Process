import time
import os
import signal

class DaskFaultTolerance:
    def __init__(self, client, monitor=None):
        self.client = client
        self.monitor = monitor
        self.events = []

    def get_alive_workers(self):
        workers = self.client.scheduler_info(n_workers=-1).get("workers", {})
        return sorted(workers.keys())

    def record_event(self, event_type, iteration, task, detail, dead_worker=None,new_worker=None):
        task_id, _, start, end = task
        event = {
            "timestamp": time.time(),
            "type": event_type,
            "iteration": iteration,
            "task_id": task_id,
            "chunk_start": start,
            "chunk_end": end,
            "dead_worker": dead_worker,  # --- EDIT: include dead worker address ---
            "new_worker": new_worker,  # --- EDIT: include replacement/new worker address ---
            "detail": detail,
        }
        self.events.append(event)
        if self.monitor is not None and hasattr(self.monitor, "record_event"):
            self.monitor.record_event(event)
        return event

    def should_reschedule(self, fut, pinned_addr, alive_addrs):
        if pinned_addr is not None and pinned_addr not in alive_addrs:
            return True, f"Pinned worker {pinned_addr} is no longer active"
        if fut.status == "error":
            return True, f"Future failed with status={fut.status}"
        return False, ""

    @staticmethod
    def choose_target_address(scheduling, spec_idx, alive_addrs):
        if scheduling == "static" and alive_addrs:
            return alive_addrs[spec_idx % len(alive_addrs)]
        return None

    @staticmethod
    def kill_worker(client):
        pids = client.run(os.getpid)
        if not pids:
            return None, None

        addr = sorted(pids.keys())[0]
        pid = pids[addr]
        os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))
        return addr, pid
