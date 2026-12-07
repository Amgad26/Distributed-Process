from Project.Algorithms.load_balancing import LoadBalancer
class TaskScheduler:
    def __init__(self, mode = "static"):
        self.mode = mode.lower().strip()

    def plan_iteration(self, n_tasks, n_workers, chunks=None, speeds=None, load_balancer=None):
        if self.mode == "dynamic":
            return None
        if (
                load_balancer is not None
                and getattr(load_balancer, "enabled", False)
                and chunks is not None
                and speeds is not None
        ):
            return LoadBalancer.split_by_speed(chunks, speeds)
        return LoadBalancer.split_equal(n_tasks, n_workers)
