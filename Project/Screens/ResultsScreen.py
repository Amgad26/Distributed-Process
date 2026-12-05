from GUIBuilder import (
    COLORS,
    SIZES,
    make_button,
    make_card,
    make_label,
    make_table,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QScrollArea,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

HISTORY_HEADERS = [
    "ID", "Mode", "Points", "Workers", "Chunk Size",
    "Time (s)", "Peak RAM (MB)", "Iterations", "Date",
]

# colors for the bars of chart 1
BAR_COLORS = [COLORS["primary"], COLORS["accent"], COLORS["success"]]


def text_or_dash(value):
    return "-" if value is None else str(value)


class ResultsScreen(QWidget):
    """Results screen: four charts, the history table and the CSV export button.

    It only draws what the ResultsEngine gives it. Call show_results() to
    reload everything (after a new experiment was saved, or when the screen opens).
    """

    def __init__(self, results_engine):
        super().__init__()
        self.results_engine = results_engine
        self.setObjectName("resultsScreen")

        # the whole page scrolls, because the four charts and the table don't fit on one screen
        content = QWidget()
        content.setObjectName("resultsContent")
        content.setStyleSheet(f"QWidget#resultsContent {{ background-color: {COLORS['background']}; }}")

        self.results_layout = QVBoxLayout(content)
        self.results_layout.setContentsMargins(20, 20, 20, 20)
        self.results_layout.setSpacing(18)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll_area.setWidget(content)

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(scroll_area)

        # screen title
        self.title_label = make_label(
            "Results",
            SIZES["title_font_size"],
            COLORS["label_text"],
            bold_type = "bold",
        )
        self.results_layout.addWidget(self.title_label)

        self.create_chart_cards()
        self.create_history_table()

        self.show_results()   # fill the screen with whatever is already saved

    # ---------- building the screen ----------

    def create_chart_cards(self):
        # (key, card title, card description)
        charts = [
            ("time", "Execution time by mode", "Total time of the reference run of each mode."),
            ("speedup", "Speedup and efficiency", "Runs that differ only in the number of workers."),
            ("chunk", "Effect of chunk size", "Runs that differ only in the chunk size."),
            ("timeline", "Worker timeline", "Which worker ran which task, and when."),
        ]

        # one matplotlib figure per chart, found by key: self.figures["time"]
        self.figures = {}
        self.canvases = {}

        for key, title, description in charts:
            figure = Figure(figsize = (8, 3), dpi = 100, facecolor = COLORS["surface"], layout = "constrained")
            canvas = FigureCanvasQTAgg(figure)
            canvas.setMinimumHeight(320)
            self.figures[key] = figure
            self.canvases[key] = canvas

            card = make_card(
                title, description,
                SIZES["heading_font_size"], SIZES["label_font_size"],
                COLORS["label_text"], COLORS["subtitle_text"],
                title_alignment = Qt.AlignmentFlag.AlignLeft,
                description_alignment = Qt.AlignmentFlag.AlignLeft,
                widget = canvas,
            )
            self.results_layout.addWidget(card)

    def create_history_table(self):
        # header row: title on the left, export button on the right
        header_row = QWidget()
        header_layout = QHBoxLayout(header_row)
        header_layout.setContentsMargins(0, 0, 0, 0)

        self.history_label = make_label(
            "Experiment History",
            SIZES["heading_font_size"],
            COLORS["label_text"],
            bold_type = "bold",
        )
        self.export_button = make_button("Export to CSV")
        self.export_button.clicked.connect(self.export_csv)

        header_layout.addWidget(self.history_label)
        header_layout.addStretch()
        header_layout.addWidget(self.export_button)
        self.results_layout.addWidget(header_row)

        self.history_table = make_table([], HISTORY_HEADERS)
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        # the date column is wider than the others, so it sizes itself to its text
        self.history_table.horizontalHeader().setSectionResizeMode(
            len(HISTORY_HEADERS) - 1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.history_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.history_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setMinimumHeight(300)   # inside a scroll area it would collapse otherwise
        self.results_layout.addWidget(self.history_table)

    # ---------- loading the data ----------

    def show_results(self):
        engine = self.results_engine

        self.draw_time_chart(engine.load_chart("report_time"))
        self.draw_speedup_chart(engine.load_chart("speedup"))
        self.draw_chunk_chart(engine.load_chart("chunk_size"))
        self.draw_timeline_chart(engine.load_chart("report_timeline"))

        history = engine.load_history()
        self.show_history(history)
        self.export_button.setEnabled(len(history) > 0)

    # ---------- the four charts ----------

    def draw_time_chart(self, data):
        """Chart 1: one bar per mode (static report data)."""
        rows = data["rows"] if data else []
        if not rows:
            self.show_no_data("time")
            return

        figure = self.figures["time"]
        figure.clear()
        ax = figure.add_subplot(111)

        colors = [BAR_COLORS[i % len(BAR_COLORS)] for i in range(len(rows))]
        bars = ax.bar([row["label"] for row in rows], [row["time"] for row in rows], color = colors)
        ax.bar_label(bars, fmt = "%.1f s", color = COLORS["label_text"])
        ax.set_ylabel("Time (s)")

        self.finish_chart("time")

    def draw_speedup_chart(self, data):
        """Chart 2: speedup (left) and efficiency (right) against the number of workers."""
        rows = data["rows"] if data else []
        if not rows:
            self.show_no_data("speedup")
            return

        figure = self.figures["speedup"]
        figure.clear()
        speedup_ax = figure.add_subplot(121)
        efficiency_ax = figure.add_subplot(122)

        workers = [row["workers"] for row in rows]
        ideal = [number / data["baseline_workers"] for number in workers]
        efficiency = [row["efficiency"] for row in rows]

        speedup_ax.plot(workers, [row["speedup"] for row in rows], marker = "o",
                        color = COLORS["primary"], label = "Measured")
        speedup_ax.plot(workers, ideal, linestyle = "--", color = COLORS["muted_text"], label = "Ideal")
        speedup_ax.set_title("Speedup")
        speedup_ax.legend()

        efficiency_ax.plot(workers, efficiency, marker = "o", color = COLORS["accent"])
        efficiency_ax.axhline(1.0, linestyle = "--", color = COLORS["muted_text"])
        efficiency_ax.set_ylim(0, max(1.1, max(efficiency) * 1.1))
        efficiency_ax.set_title("Efficiency")

        for ax in (speedup_ax, efficiency_ax):
            ax.set_xlabel("Workers")
            ax.set_xticks(workers)

        figure.suptitle(
            f"{data['mode']}, {data['points']:,} points, chunk size {data['chunk_size']:,}",
            fontsize = 10, color = COLORS["subtitle_text"],
        )
        self.finish_chart("speedup")

    def draw_chunk_chart(self, data):
        """Chart 3: total time against the chunk size."""
        rows = data["rows"] if data else []
        if not rows:
            self.show_no_data("chunk")
            return

        figure = self.figures["chunk"]
        figure.clear()
        ax = figure.add_subplot(111)

        # the chunk sizes are spread over several orders of magnitude, so they get equal spacing
        positions = range(len(rows))
        ax.plot(positions, [row["time"] for row in rows], marker = "o", color = COLORS["primary"])
        ax.set_xticks(positions)
        ax.set_xticklabels([f"{row['chunk_size']:,}" for row in rows])
        ax.set_xlabel("Chunk size")
        ax.set_ylabel("Time (s)")
        ax.set_title(f"{data['mode']}, {data['workers']} workers, {data['points']:,} points",
                     fontsize = 10, color = COLORS["subtitle_text"])

        self.finish_chart("chunk")

    def draw_timeline_chart(self, data):
        """Chart 4: one row per worker, one bar per task (the first tasks of one run)."""
        rows = data["rows"] if data else []
        if not rows:
            self.show_no_data("timeline")
            return

        figure = self.figures["timeline"]
        figure.clear()
        ax = figure.add_subplot(111)

        # each row of the data is [task_id, worker, start, end, status]
        worker_names = sorted({row[1] for row in rows}, key = lambda name: int(name[1:]))
        for index, name in enumerate(worker_names):
            done = [(row[2], row[3] - row[2]) for row in rows if row[1] == name and row[4] == "done"]
            failed = [(row[2], row[3] - row[2]) for row in rows if row[1] == name and row[4] != "done"]
            ax.broken_barh(done, (index - 0.4, 0.8), facecolors = COLORS["primary"])
            ax.broken_barh(failed, (index - 0.4, 0.8), facecolors = COLORS["danger"])

        ax.set_yticks(range(len(worker_names)))
        ax.set_yticklabels(worker_names)
        ax.invert_yaxis()   # W1 on top
        ax.set_xlabel("Time (s)")
        ax.set_title(f"{data['mode']}, {data['workers']} workers, first {len(rows)} tasks",
                     fontsize = 10, color = COLORS["subtitle_text"])

        self.finish_chart("timeline")

    # ---------- chart helpers ----------

    def show_no_data(self, key):
        figure = self.figures[key]
        figure.clear()
        ax = figure.add_subplot(111)
        ax.text(0.5, 0.5, "No data yet", ha = "center", va = "center",
                fontsize = 13, color = COLORS["muted_text"], transform = ax.transAxes)
        ax.axis("off")
        self.canvases[key].draw_idle()

    def finish_chart(self, key):
        """Gives every axes of the figure the app's colors, then redraws it."""
        figure = self.figures[key]
        for ax in figure.axes:
            ax.set_facecolor(COLORS["surface"])
            ax.tick_params(colors = COLORS["subtitle_text"])
            ax.xaxis.label.set_color(COLORS["subtitle_text"])
            ax.yaxis.label.set_color(COLORS["subtitle_text"])
            ax.title.set_color(COLORS["label_text"])
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            for side in ("left", "bottom"):
                ax.spines[side].set_color(COLORS["border"])
        self.canvases[key].draw_idle()

    # ---------- history table ----------

    def show_history(self, history):
        self.history_table.setRowCount(len(history))

        for row, run in enumerate(reversed(history)):   # newest first
            values = [
                run["id"],
                run["mode"],
                f"{run['points']:,}",
                run["workers"],
                text_or_dash(run["chunk_size"]),
                run["total_time"],
                run["peak_ram_mb"],
                text_or_dash(run["iterations"]),
                run["timestamp"],
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.history_table.setItem(row, column, item)

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export history", "history.csv", "CSV files (*.csv)")
        if path:
            self.results_engine.export_csv(path)


# Preview with made-up experiments: from the Project folder run  python -m Screens.ResultsScreen
if __name__ == "__main__":
    import sys
    import tempfile

    import numpy as np
    from Engines.ResultsEngine import ResultsEngine
    from PyQt6.QtWidgets import QApplication

    def make_demo_engine():
        """A temporary engine filled with fake experiments (your real SavedResults stays untouched)."""
        engine = ResultsEngine(tempfile.mkdtemp())
        data = np.zeros((100000, 2))

        def add_run(mode, workers, chunk_size, total_time):
            config = {
                "data": data,
                "parameters": {"Number of clusters (K)": 5, "Maximum iterations": 100, "Random seed": 42},
                "execution": {"Execution Mode": mode, "Number of Workers": workers, "Chunk Size": chunk_size,
                              "Task Scheduling": "Static", "Load Balancing": "Disabled",
                              "Dask Fault Tolerance": "Disabled"},
            }
            records = [{"task_id": i, "worker_id": 100 + i % workers, "start": (i // workers) * 0.05,
                        "end": (i // workers) * 0.05 + 0.04, "status": "failed" if i == 7 else "done",
                        "error": None} for i in range(300)]
            engine.save_experiment(config, {
                "stopped": False, "total_time": total_time, "peak_ram_mb": 300.0, "completed": 299,
                "failed": 1, "iterations": 12, "records": records})

        add_run("Sequential", 1, 100, 40.0)        # id 1
        add_run("Multi-Core", 1, 100, 42.0)        # id 2
        add_run("Multi-Core", 2, 100, 22.0)        # id 3
        add_run("Multi-Core", 4, 100, 12.0)        # id 4
        add_run("Multi-Core", 4, 1000, 9.0)        # id 5
        add_run("Multi-Core", 4, 10000, 11.0)      # id 6
        add_run("Distributed", 4, 100, 15.0)       # id 7
        engine.save_report_data(time_ids = [1, 4, 7], timeline_id = 4)
        return engine

    app = QApplication(sys.argv)
    screen = ResultsScreen(make_demo_engine())
    screen.setStyleSheet(f"QWidget#resultsScreen {{ background-color: {COLORS['background']}; }}")
    screen.resize(1100, 800)
    screen.show()
    sys.exit(app.exec())
