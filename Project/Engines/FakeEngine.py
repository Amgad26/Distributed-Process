import csv
import sys
from PyQt6.QtWidgets import QApplication
from Screens.ResultsScreen import ResultsScreen


class DummyResultsEngine:
    """Fake engine with realistic K-Means experiment data for UI/chart testing."""

    def __init__(self):
        self.history = [
            {
                "id": 4913,
                "timestamp": "2026-12-05 22:48:24",
                "mode": "Sequential",
                "points": 1000,
                "clusters": 5,
                "max_iterations": 100,
                "seed": 42,
                "workers": 1,
                "chunk_size": None,
                "scheduling": None,
                "load_balancing": None,
                "fault_tolerance": None,
                "total_time": 0.192,
                "peak_ram_mb": 192.2,
                "tasks_completed": 19,
                "tasks_failed": 0,
                "iterations": 19,
                "centroids": [],
            },
            {
                "id": 4914,
                "timestamp": "2026-12-05 22:50:10",
                "mode": "Multi-Core",
                "points": 1000,
                "clusters": 5,
                "max_iterations": 100,
                "seed": 42,
                "workers": 4,
                "chunk_size": 250,
                "scheduling": "Static",
                "load_balancing": None,
                "fault_tolerance": None,
                "total_time": 0.085,
                "peak_ram_mb": 215.4,
                "tasks_completed": 76,
                "tasks_failed": 0,
                "iterations": 19,
                "centroids": [],
            },
            {
                "id": 4915,
                "timestamp": "2026-12-05 22:52:05",
                "mode": "Distributed",
                "points": 1000,
                "clusters": 5,
                "max_iterations": 100,
                "seed": 42,
                "workers": 4,
                "chunk_size": 250,
                "scheduling": "Dynamic",
                "load_balancing": None,
                "fault_tolerance": "Recovered",
                "total_time": 0.140,
                "peak_ram_mb": 268.0,
                "tasks_completed": 76,
                "tasks_failed": 1,
                "iterations": 19,
                "centroids": [],
            },
        ]

    def load_history(self):
        return self.history

    def load_chart(self, chart_name, id=None):
        if chart_name == "report_time":
            return {
                "rows": [
                    {"label": "Sequential", "time": 0.192},
                    {"label": "Multi-Core", "time": 0.085},
                    {"label": "Distributed", "time": 0.140},
                ]
            }

        if chart_name == "speedup":
            # baseline_workers = 1 -> ideal speedup is [1, 2, 4]
            rows = [
                {"workers": 1, "speedup": 1.00, "efficiency": 1.00},
                {"workers": 2, "speedup": 1.75, "efficiency": 0.875},
                {"workers": 4, "speedup": 2.26, "efficiency": 0.565},
            ]
            return {
                "mode": "Multi-Core",
                "points": 1000,
                "chunk_size": 250,
                "baseline_workers": 1,
                "rows": rows,
            }

        if chart_name == "chunk_size":
            return {
                "mode": "Multi-Core",
                "workers": 4,
                "points": 1000,
                "rows": [
                    {"chunk_size": 100, "time": 0.160},
                    {"chunk_size": 500, "time": 0.085},
                    {"chunk_size": 1000, "time": 0.092},
                    {"chunk_size": 5000, "time": 0.130},
                ],
            }

        if chart_name == "report_timeline":
            # Each row: [task_id, worker_name, start_sec, end_sec, status]
            # Note: worker names use "W1", "W2"... to match ResultsScreen's current int(name[1:]) sort
            return {
                "mode": "Multi-Core",
                "workers": 4,
                "rows": [
                    [1, "W1", 0.00, 0.03, "done"],
                    [2, "W2", 0.00, 0.04, "done"],
                    [3, "W3", 0.01, 0.03, "failed"],
                    [4, "W4", 0.01, 0.05, "done"],
                    [5, "W1", 0.03, 0.07, "done"],
                    [6, "W2", 0.04, 0.08, "done"],
                    [7, "W3", 0.03, 0.07, "done"],
                    [8, "W4", 0.05, 0.085, "done"],
                ],
            }

        return {"rows": []}

    def export_csv(self, path):
        if not self.history:
            return
        fieldnames = list(self.history[0].keys())
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(self.history)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ResultsScreen(DummyResultsEngine())
    window.resize(1000, 800)
    window.show()
    sys.exit(app.exec())
