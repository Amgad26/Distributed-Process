import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QScrollArea,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from GUIBuilder import (
    COLORS,
    SIZES,
    ask_values,
    make_button,
    make_card,
    make_label,
    make_spin_box,
    make_table, 
    show_message,
    ChartCanvas
)

from Engines.ResultsEngine import MAX_TIMELINE_TASKS

from datetime import datetime
from PyQt6.QtCore import QMarginsF, QRectF, QSizeF
from PyQt6.QtGui import QPageSize, QPainter, QPdfWriter

HISTORY_HEADERS = [
    "ID", "Mode", "Points", "Workers", "Chunk Size",
    "Time (s)", "Peak RAM (MB)", "Iterations", "SSD", "Date",
]

# colors for the bars of chart 1
BAR_COLORS = [COLORS["primary"], COLORS["accent"], COLORS["success"]]

CHART_KEY_MAP = {
    "time": "report_time",
    "speedup": "speedup",
    "chunk": "chunk_size",
    "timeline": "report_timeline",
}

SPINBOXS_DEFAULTS = {"time": 322,
                     "speedup": 932,
                     "chunk": 924,
                     "timeline": 264,}

# Enable/disable the baseline in chart 2 
ENABLE_BASELINE = False

REPORT_PATH = "Output/"

def text_or_dash(value, format=False):
    if format:
        return "-" if value is None else f"{value:,}"
        
    else:
        return "-" if value is None else str(value)
            


def format_chunk_size(chunk_size):
    if isinstance(chunk_size, int):
        return f"{chunk_size:,}"
    return "-" if chunk_size is None else str(chunk_size)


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
        self.content = QWidget()
        self.content.setObjectName("resultsContent")
        self.content.setStyleSheet(f"QWidget#resultsContent {{ background-color: {COLORS['background']}; }}")

        self.results_layout = QVBoxLayout(self.content)
        self.results_layout.setContentsMargins(20, 20, 20, 20)
        self.results_layout.setSpacing(18)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll_area.setWidget(self.content)

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(scroll_area)

        # screen title
        self.title_label = make_label(
            "Results",
            SIZES["title_font_size"],
            COLORS["label_text"],
            bold_type="bold",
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
        self.id_inputs = {}

        for key, title, description in charts:
            figure = Figure(figsize=(8, 3), dpi=100, facecolor=COLORS["surface"], layout="constrained")
            canvas = ChartCanvas(figure)
            canvas.setMinimumHeight(320)
            self.figures[key] = figure
            self.canvases[key] = canvas

            widget_panel = QWidget()
            widget_layout = QHBoxLayout(widget_panel)

            id_input = make_spin_box(SPINBOXS_DEFAULTS[key], 1, 1_000_000, 100)
            self.id_inputs[key] = id_input

            choose_id_button = make_button("Choose experiment ID")
            choose_id_button.clicked.connect(lambda _checked=False, k=key: self.get_id_input(k))

            widget_layout.addStretch()
            widget_layout.addWidget(id_input)
            widget_layout.addWidget(choose_id_button)

            card = make_card(
                title, description,
                SIZES["title_font_size"], SIZES["heading_font_size"],
                COLORS["label_text"], COLORS["subtitle_text"],
                title_alignment=Qt.AlignmentFlag.AlignLeft,
                description_alignment=Qt.AlignmentFlag.AlignLeft,
                widget=canvas,
                title_widget=widget_panel,
            )
            self.results_layout.addWidget(card)

        # how many tasks the timeline shows
        limit_row = QWidget()
        limit_layout = QHBoxLayout(limit_row)
        limit_layout.setContentsMargins(0, 0, 0, 10)

        self.timeline_limit_input = make_spin_box(MAX_TIMELINE_TASKS, 1, 5000, 90)

        limit_layout.addStretch()
        limit_layout.addWidget(make_label(
            "Tasks shown in timeline",
            SIZES["heading_font_size"],
            COLORS["label_text"],
        ))
        limit_layout.addWidget(self.timeline_limit_input)
        self.results_layout.addWidget(limit_row)


    def create_history_table(self):
        # header row: title on the left, export button on the right
        header_row = QWidget()
        header_layout = QHBoxLayout(header_row)
        header_layout.setContentsMargins(0, 0, 0, 0)

        self.history_label = make_label(
            "Experiment History",
            SIZES["heading_font_size"],
            COLORS["label_text"],
            bold_type="bold",
        )
        self.check_correctness_button = make_button("Check Correctness")
        self.check_correctness_button.clicked.connect(self.check_correctness)

        self.export_button = make_button("Export to CSV")
        self.export_button.clicked.connect(self.export_csv)

        self.report_button = make_button("Make Report")
        self.report_button.clicked.connect(self.make_report)

        header_layout.addWidget(self.history_label)
        header_layout.addStretch()
        header_layout.addWidget(self.check_correctness_button)
        header_layout.addWidget(self.export_button)
        header_layout.addWidget(self.report_button)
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

    def _get_history_records(self):
        history = self.results_engine.load_history()
        if isinstance(history, dict):
            return list(history.values())
        return list(history) if history else []

    def show_results(self):
        self.draw_time_chart({})
        self.draw_speedup_chart({})
        self.draw_chunk_chart({})
        self.draw_timeline_chart({})

        history = self._get_history_records()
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
        bars = ax.bar([row["label"] for row in rows], [row["time"] for row in rows], color=colors)
        ax.bar_label(bars, fmt="%.3f s", color=COLORS["label_text"])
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

        baseline = data.get("baseline_workers") or 1
        workers = [row["workers"] for row in rows]
        ideal = [number / baseline for number in workers]
        efficiency = [row["efficiency"] for row in rows]

        speedup_ax.plot(
            workers,
            [row["speedup"] for row in rows],
            marker="o",
            color=COLORS["primary"],
            label="Measured",
        )
        if ENABLE_BASELINE:
            speedup_ax.plot(
                workers,
                ideal,
                linestyle="--",
                color=COLORS["muted_text"],
                label="Ideal",
            )
        speedup_ax.set_title("Speedup")
        speedup_ax.legend()

        efficiency_ax.plot(workers, efficiency, marker="o", color=COLORS["accent"])

        if ENABLE_BASELINE:
            efficiency_ax.axhline(1.0, linestyle="--", color=COLORS["muted_text"])
            efficiency_ax.set_ylim(0, max(1.1, max(efficiency) * 1.1))
        
        efficiency_ax.set_title("Efficiency")

        for ax in (speedup_ax, efficiency_ax):
            ax.set_xlabel("Workers")
            ax.set_xticks(workers)

        chunk_str = format_chunk_size(data.get("chunk_size"))
        figure.suptitle(
            f"{data.get('mode', '')}, {data.get('points', 0):,} points, chunk size {chunk_str}",
            fontsize=10,
            color=COLORS["subtitle_text"],
        )
        self.finish_chart("speedup")

    def draw_chunk_chart(self, data):
        """Chart 3: total time against the chunk size."""
        rows = data["rows"] if data else []
        if not rows:
            self.show_no_data("chunk")
            return

        rows = sorted(rows, key=lambda row: float(row["chunk_size"]))

        figure = self.figures["chunk"]
        figure.clear()
        ax = figure.add_subplot(111)

        # the chunk sizes are spread over several orders of magnitude, so they get equal spacing
        positions = range(len(rows))
        ax.plot(positions, [row["time"] for row in rows], marker="o", color=COLORS["primary"])
        ax.set_xticks(positions)
        ax.set_xticklabels([format_chunk_size(row["chunk_size"]) for row in rows])
        ax.set_xlabel("Chunk size")
        ax.set_ylabel("Time (s)")
        ax.set_title(
            f"{data.get('mode', '')}, {text_or_dash(data.get('workers'))} workers, {data.get('points', 0):,} points",
            fontsize=10,
            color=COLORS["subtitle_text"],
        )

        self.finish_chart("chunk")

    def draw_timeline_chart(self, data):
        """Chart 4: worker timeline with task labels."""
        rows = data["rows"] if data else []
        if not rows:
            self.show_no_data("timeline")
            return

        figure = self.figures["timeline"]
        figure.clear()
        ax = figure.add_subplot(111)

        workers = sorted({row[1] for row in rows}, key=lambda name: str(name))
        y_pos = {name: i for i, name in enumerate(workers)}

        for task_id, worker, start, end, status in rows:
            start , end = float(start), float(end)
            duration = end - start
            color = COLORS["primary"] if status == "done" else COLORS["danger"]
            ax.barh(
                y_pos[worker],
                duration,
                left=start,
                height=0.5,
                color=color,
                edgecolor=COLORS["border"],
                linewidth=0.5,
            )
            ax.text(
                start + duration / 2,
                y_pos[worker],
                str(task_id),
                ha="center",
                va="center",
                fontsize=8,
                color="white",
            )

        worker_labels = [f"w{i + 1}" for i in range(len(workers))]
        
        ax.set_yticks(range(len(workers)))
        ax.set_yticklabels(worker_labels)
        ax.invert_yaxis()
        ax.set_xlabel("Time (s)")
        self.finish_chart("timeline")

    # ---------- chart helpers ----------

    def show_no_data(self, key):
        figure = self.figures[key]
        figure.clear()
        ax = figure.add_subplot(111)
        ax.text(
            0.5,
            0.5,
            "No data yet",
            ha="center",
            va="center",
            fontsize=13,
            color=COLORS["muted_text"],
            transform=ax.transAxes,
        )
        ax.axis("off")
        self.canvases[key].draw_idle()

    def finish_chart(self, key):
        """Gives every axes of the figure the app's colors, then redraws it."""
        figure = self.figures[key]
        for ax in figure.axes:
            ax.set_facecolor(COLORS["surface"])
            ax.tick_params(colors=COLORS["subtitle_text"])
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
            ssd = run.get("ssd")
            if ssd: 
                ssd = round(ssd)

            values = [
                run["id"],
                run["mode"],
                f"{run['points']:,}",
                run["workers"],
                text_or_dash(run["chunk_size"]),
                run["total_time"],
                run["peak_ram_mb"],
                text_or_dash(run["iterations"]),
                text_or_dash(ssd, format=True),
                run["timestamp"],
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.history_table.setItem(row, column, item)

        table = self.history_table
        needed = table.horizontalHeader().height() + table.verticalHeader().length() + 2 * table.frameWidth()

        table.setMinimumHeight(max(300, needed))   # grow so no row needs the table's own scrollbar                
            

    def export_csv(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Export Folder")
        if folder:
            self.results_engine.export_csv(folder)

    def check_correctness(self):
        values = ask_values(
            "Check Correctness",
            rows=[
                ("First experiment ID", 1, 1, 1_000_000),
                ("Second experiment ID", 1, 1, 1_000_000),
            ],
            message=(
                "Choose two experiments from the history table to compare their results.\n"
                "Both must have been run on the same dataset."
            ),
            parent=self,
        )
        if values is None:
            return

        id_one, id_two = values

        if id_one == id_two:
            show_message(self, "Invalid selection", "Please choose two different IDs.")
            return

        experiments = self._get_history_records()
        by_id = {int(exp["id"]): exp for exp in experiments}

        if id_one not in by_id or id_two not in by_id:
            show_message(self, "ID not found", "One of the IDs is not in the history table.")
            return

        c1 = by_id[id_one].get("centroids")
        c2 = by_id[id_two].get("centroids")

        if c1 is None or c2 is None:
            show_message(
                self,
                "Cannot compare",
                "One or both experiments did not report centroids.",
            )
            return

        if len(c1) != len(c2):
            show_message(
                self,
                "Cannot compare",
                f"The experiments used different cluster counts ({len(c1)} vs {len(c2)}).",
            )
            return

        c1 = np.array(sorted(c1))
        c2 = np.array(sorted(c2))

        if np.allclose(c1, c2, rtol=1e-6, atol=1e-6):
            show_message(
                self,
                "Very Good",
                "The centroids are the same.",
                icon=QMessageBox.Icon.Information,
            )
        else:
            show_message(
                self,
                "Bad",
                "The centroids are not the same.",
                icon=QMessageBox.Icon.Information,
            )
            
            
    def make_report(self):
        """Saves a picture of the whole results page as report_<timestamp>.pdf."""
        
        pixmap = self.content.grab()           # the full scrolled page, not just the visible part
        size = pixmap.deviceIndependentSize()  # size in normal pixels (handles high-DPI screens)

        name = f"Report_{datetime.now():%m-%d_%H-%M-%S}.pdf"
        path = REPORT_PATH + name

        writer = QPdfWriter(str(path))
        writer.setResolution(96)               # 1 pixel = 1 unit, so no scaling is needed
        writer.setPageMargins(QMarginsF(0, 0, 0, 0))
        # one long page the same size as the screenshot (96 px = 72 points)
        writer.setPageSize(QPageSize(QSizeF(size.width() * 0.75, size.height() * 0.75), QPageSize.Unit.Point))

        painter = QPainter(writer)
        painter.drawPixmap(QRectF(0, 0, size.width(), size.height()), pixmap, QRectF(pixmap.rect()))
        painter.end()                          # the PDF is only written once this is called

        show_message(self, "PDF saved", f"Saved to {path}", icon=QMessageBox.Icon.Information)
        
    # ---------- ID Widgets ----------

    def get_id_input(self, chart):
            exp_id = self.id_inputs[chart].value()
            chart_key = CHART_KEY_MAP[chart]

            if chart == "timeline":
                limit = self.timeline_limit_input.value()
                data = self.results_engine.load_chart(exp_id, chart_key, limit)

                raw_tasks = getattr(self.results_engine, "workers_data", {}).get(str(exp_id), [])[:limit]
                if raw_tasks and isinstance(raw_tasks[0], dict):
                    data = {
                        "rows": [
                            [
                                t.get("task_id"),
                                t.get("worker_id"),
                                t.get("start"),
                                t.get("end"),
                                t.get("status"),
                            ]
                            for t in raw_tasks
                        ]
                    }
            else:
                data = self.results_engine.load_chart(exp_id, chart_key)

            match chart:
                case "time":
                    self.draw_time_chart(data)
                case "speedup":
                    self.draw_speedup_chart(data)
                case "chunk":
                    self.draw_chunk_chart(data)
                case "timeline":
                    self.draw_timeline_chart(data)


