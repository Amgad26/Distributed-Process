from GUIBuilder import (
    ALGORITHMS,
    COLORS,
    EXECUTION_MODES,
    SIZES,
    make_card,
    make_label,
    make_table,
)
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
import psutil

class DashboardScreen(QWidget):
    def __init__(self):
        super().__init__()
        
        self.dashboard_layout = QVBoxLayout(self)
        self.dashboard_layout.setContentsMargins(0, 0, 0, 0)
        self.dashboard_layout.setSpacing(18)
        
        self.setObjectName("dashboardScreen")

        # application title
        self.title_label = make_label(
            "Application Name",
            SIZES["title_font_size"],
            COLORS["label_text"],
            bold_type = "bold",
        )
        self.title_label.setContentsMargins(20, 10, 10, 10)
        self.dashboard_layout.addWidget(self.title_label)

        # Available algorithms and system specifications
        self.available_algorithms_and_specifications = QWidget()
        self.available_algorithms_and_specifications_layout = QHBoxLayout(
            self.available_algorithms_and_specifications
        )
        self.available_algorithms_and_specifications_layout.setContentsMargins(10, 10, 10, 10)
        self.available_algorithms_and_specifications_layout.setSpacing(12)

        self.cpu_card = make_card(
            "CPU Cores", f"{psutil.cpu_count()}", SIZES["heading_font_size"], SIZES["stat_font_size"],
            COLORS["subtitle_text"], COLORS["label_text"]
        )
        self.system_memory_card = make_card(
            "System Memory", f"{psutil.virtual_memory().total / (1024**3):.1f} GB", SIZES["heading_font_size"], SIZES["stat_font_size"],
            COLORS["subtitle_text"], COLORS["label_text"]
        )
        self.available_algorithms_card = make_card(
            "Available Algorithms", f"{len(ALGORITHMS)}", SIZES["heading_font_size"], SIZES["stat_font_size"],
            COLORS["subtitle_text"], COLORS["label_text"]
        )
        self.executions_modes_card = make_card(
            "Executions", f"-", SIZES["heading_font_size"], SIZES["stat_font_size"],
            COLORS["subtitle_text"], COLORS["label_text"]
        )

        self.available_algorithms_and_specifications_layout.addWidget(self.cpu_card)
        self.available_algorithms_and_specifications_layout.addWidget(self.system_memory_card)
        self.available_algorithms_and_specifications_layout.addWidget(self.available_algorithms_card)
        self.available_algorithms_and_specifications_layout.addWidget(self.executions_modes_card)
        self.dashboard_layout.addWidget(self.available_algorithms_and_specifications)

        # Available algorithms and execution modes
        self.available_algorithms_and_executions = QWidget()
        self.available_algorithms_and_executions_layout = QHBoxLayout(
            self.available_algorithms_and_executions
        )
        self.available_algorithms_and_executions_layout.setContentsMargins(10, 10, 10, 10)
        self.available_algorithms_and_executions_layout.setSpacing(12)

        available_algorithms = ALGORITHMS
        
        available_algorithms_text = "\n".join(available_algorithms)
        
        available_algorithms_card = make_card(
            "Available Algorithms", available_algorithms_text,
            SIZES["heading_font_size"], SIZES["label_font_size"],
            COLORS["subtitle_text"], COLORS["label_text"]
        )

        available_executions_modes = EXECUTION_MODES
        available_executions_text = "\n".join(available_executions_modes)
        
        available_executions_card = make_card(
            "Available Executions Modes", available_executions_text,
            SIZES["heading_font_size"], SIZES["label_font_size"],
            COLORS["subtitle_text"], COLORS["label_text"]
        )

        self.available_algorithms_and_executions_layout.addWidget(available_algorithms_card)
        self.available_algorithms_and_executions_layout.addWidget(available_executions_card)
        
        self.dashboard_layout.addWidget(self.available_algorithms_and_executions)

        # Recent experiments
        self.recent_experiments = QWidget()
        self.recent_experiments_layout = QVBoxLayout(self.recent_experiments)
        self.recent_experiments_layout.setContentsMargins(0, 0, 0, 0)
        
        self.recent_experiments_label = make_label(
            "Recent Experiments",
            SIZES["heading_font_size"],
            COLORS["label_text"],
            bold_type = "bold",
        )
        
        self.recent_experiments_layout.addWidget(self.recent_experiments_label)

        column_headers = ["Algorithm", "Mode", "Size", "Workers", "Execution Time"]
        self.recent_experiments_table = make_table([], column_headers)
        self.recent_experiments_layout.addWidget(self.recent_experiments_table)
        
        self.dashboard_layout.addWidget(self.recent_experiments)
