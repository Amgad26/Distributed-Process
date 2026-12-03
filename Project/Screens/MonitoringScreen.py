from GUIBuilder import (
    COLORS,
    EXECUTION_MODES,
    SIZES,
    make_button,
    make_card,
    make_label,
    make_table,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class MonitoringScreen(QWidget):
    """Live Monitor screen.

    Call start_updating(experiment) and a QTimer will read the snapshot of the
    mode that is running now, every half second, and show the numbers. The screen
    only reads from the monitors, it never changes their numbers (except through
    the Stop button).
    """

    # emitted when the Back button is clicked; MainWindow shows the configuration screen
    back_clicked = pyqtSignal()
    # emitted when the Results button is clicked (will open the Results page later)
    results_clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("monitoringScreen")

        self.monitoring_layout = QVBoxLayout(self)
        self.monitoring_layout.setContentsMargins(20, 20, 20, 20)
        self.monitoring_layout.setSpacing(18)

        # screen title
        self.title_label = make_label(
            "Execution Monitoring",
            SIZES["title_font_size"],
            COLORS["label_text"],
            bold_type = "bold",
        )
        self.monitoring_layout.addWidget(self.title_label)

        self.create_progress_card()
        self.create_stat_cards()
        self.create_worker_table()
        self.create_buttons()

        # the timer that refreshes the screen (it starts in start_updating)
        self.experiment = None
        self.progress_is_red = False
        self.timer = QTimer(self)
        self.timer.setInterval(500)   # milliseconds
        self.timer.timeout.connect(self.refresh)

    def create_progress_card(self):
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(62)
        self.set_progress_color(COLORS["primary"])

        self.progress_card = make_card(
            "Mode: Multi-Core", "31 of 50 tasks",
            SIZES["heading_font_size"], SIZES["label_font_size"],
            COLORS["label_text"], COLORS["subtitle_text"],
            title_alignment = Qt.AlignmentFlag.AlignLeft,
            description_alignment = Qt.AlignmentFlag.AlignLeft,
            widget = self.progress_bar,
        )

        # keep the two labels so they can be updated later
        self.mode_label, self.progress_text_label = self.progress_card.findChildren(QLabel)

        self.monitoring_layout.addWidget(self.progress_card)

    def set_progress_color(self, color):
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{
                background-color: {COLORS['background']};
                border: 1px solid {COLORS['border']};
                border-radius: 8px;
                color: {COLORS['label_text']};
                text-align: center;
                min-height: 22px;
            }}
            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 7px;
            }}
        """)

    def create_stat_cards(self):
        # (key, card title, hardcoded value)
        stats = [
            ("active_workers", "Active Workers", "4"),
            ("elapsed", "Elapsed Time", "12.4 s"),
            ("completed", "Completed Tasks", "31"),
            ("cpu", "CPU Usage", "74%"),
            ("ram", "RAM Usage", "58%"),
            ("failed", "Failed Tasks", "1"),
        ]

        self.stat_cards = QWidget()
        stat_cards_layout = QGridLayout(self.stat_cards)
        stat_cards_layout.setContentsMargins(0, 0, 0, 0)
        stat_cards_layout.setSpacing(12)

        # the big number label of each card, found by key: self.stat_labels["cpu"].setText(...)
        self.stat_labels = {}

        for index, (key, title, value) in enumerate(stats):
            card = make_card(
                title, value,
                SIZES["heading_font_size"], SIZES["stat_font_size"],
                COLORS["subtitle_text"], COLORS["label_text"],
            )
            self.stat_labels[key] = card.findChildren(QLabel)[1]  # [0] is the title

            # 3 cards per row
            stat_cards_layout.addWidget(card, index // 3, index % 3)

        self.monitoring_layout.addWidget(self.stat_cards)

    def create_worker_table(self):
        self.worker_table_label = make_label(
            "Worker Status",
            SIZES["heading_font_size"],
            COLORS["label_text"],
            bold_type = "bold",
        )
        self.monitoring_layout.addWidget(self.worker_table_label)

        headers = ["Worker", "Tasks Done", "Busy Time (s)", "Status"]
        rows = [
            ["", 0, 0, ""],
            ["", 0, 0, ""],
            ["", 0, 0, ""],
            ["", 0, 0, ""],
        ]
        self.worker_table = make_table(rows, headers)

        # columns share the full width, and cells can't be edited by the user
        self.worker_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.worker_table.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )
        self.worker_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.worker_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.worker_table.verticalHeader().setVisible(False)

        # stretch=1: the table takes all the leftover vertical space
        self.monitoring_layout.addWidget(self.worker_table, 1)

    def create_buttons(self):
        self.buttons_row = QWidget()
        buttons_layout = QHBoxLayout(self.buttons_row)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        buttons_layout.setSpacing(12)

        self.stop_button = make_button(
            "Stop Experiment",
            COLORS["danger"],
            COLORS["button_text"],
            hover_color = COLORS["danger"],
        )
        self.stop_button.clicked.connect(self.on_stop_clicked)

        # green button that takes the Stop button's place when an experiment completes
        self.results_button = make_button(
            "Results",
            COLORS["success"],
            COLORS["button_text"],
            hover_color = COLORS["success"],
        )
        self.results_button.clicked.connect(self.results_clicked)
        self.results_button.hide()

        # only enabled once the experiment has ended (completed or stopped)
        self.back_button = make_button("Back")
        self.back_button.setToolTip("Return to the configuration screen")
        self.back_button.setEnabled(False)
        self.back_button.clicked.connect(self.back_clicked)

        buttons_layout.addWidget(self.stop_button)
        buttons_layout.addWidget(self.results_button)
        buttons_layout.addWidget(self.back_button)
        buttons_layout.addStretch()

        self.monitoring_layout.addWidget(self.buttons_row)

    # ---------- live updating ----------

    def start_updating(self, experiment):
        self.experiment = experiment

        # reset what the previous experiment left behind
        self.set_progress_color(COLORS["primary"])
        self.progress_is_red = False
        self.stop_button.show()
        self.stop_button.setEnabled(True)
        self.results_button.hide()
        self.back_button.setEnabled(False)

        self.timer.start()
        self.refresh()   # show the starting numbers right away

    def on_stop_clicked(self):
        self.stop_button.setEnabled(False)   # feedback: the click was received
        if self.experiment is not None:
            self.experiment.stop()

    def refresh(self):
        # read "finished" BEFORE the snapshot, so the last tick shows the final numbers
        is_finished = self.experiment.finished

        # the mode that is running now (None until the first mode has started)
        monitor = self.experiment.current_monitor
        if monitor is not None:
            self.show_snapshot(monitor.get_snapshot())

        if is_finished:
            self.timer.stop()
            self.stop_button.hide()
            self.back_button.setEnabled(True)
            # a stopped run has no results worth showing, a completed one does
            if not self.experiment.stopped:
                self.results_button.show()

    def show_snapshot(self, snapshot):
        mode_number = EXECUTION_MODES.index(snapshot["mode"]) + 1
        self.mode_label.setText(
            f"Mode {mode_number} of {len(EXECUTION_MODES)}: {snapshot['mode']}"
        )
        self.progress_bar.setValue(int(snapshot["progress"]))

        progress_text = f"{snapshot['completed']} of {snapshot['total_tasks']} tasks"
        if snapshot["stopped"]:
            progress_text = "Stopped: " + progress_text
            if not self.progress_is_red:          # change the color only once
                self.set_progress_color(COLORS["danger"])
                self.progress_is_red = True
        self.progress_text_label.setText(progress_text)

        self.stat_labels["active_workers"].setText(str(snapshot["active_workers"]))
        self.stat_labels["completed"].setText(str(snapshot["completed"]))
        self.stat_labels["failed"].setText(str(snapshot["failed"]))
        self.stat_labels["cpu"].setText(f"{snapshot['cpu']:.0f}%")
        self.stat_labels["ram"].setText(f"{snapshot['ram']:.1f}%")
        self.stat_labels["elapsed"].setText(f"{snapshot['elapsed']:.1f} s")

        self.show_workers(snapshot["workers"])

    def show_workers(self, workers):
        self.worker_table.setRowCount(len(workers))

        # workers are named W1, W2, ... in the order they first appeared
        for row, stats in enumerate(workers.values()):
            values = [
                f"W{row + 1}",
                stats["tasks_done"],
                f"{stats['busy_time']:.1f}",
                stats["status"]]
            
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.worker_table.setItem(row, column, item)
