import os

import numpy as np
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from AlgorithmParameter import ALGORITHM_PARAMETERS, EXECUTION_PARAMETERS
from GUIBuilder import (
    COLORS,
    EXECUTION_MODES,
    SIZES,
    ask_values,
    clear_layout,
    fill_parameter_grid,
    make_button,
    make_card,
    make_label,
    read_input_value,
    show_message,
)

SEQUENTIAL, MULTI_CORE, DISTRIBUTED = EXECUTION_MODES

from os.path import exists


class ConfigurationScreen(QWidget):
    # emitted when Start is clicked; carries the whole configuration dict
    experiment_started = pyqtSignal(dict)
    back_button_clicked = pyqtSignal()
    dataset_changed = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.algorithm = None
        self.DATASET_PATH = ""
        self.dataset = None
        self.parameter_inputs = {}
        self.execution_inputs = {}

        self.setObjectName("configurationScreen")

        self.configuration_layout = QVBoxLayout(self)
        self.configuration_layout.setContentsMargins(20, 20, 20, 20)
        self.configuration_layout.setSpacing(18)

        # ---------- Title ----------
        self.title_panel = QWidget()
        self.title_layout = QVBoxLayout(self.title_panel)
        self.title_layout.setContentsMargins(0, 0, 0, 0)
        self.title_layout.setSpacing(4)

        self.title_label = make_label(
            "Configure an experiment",
            SIZES["title_font_size"],
            COLORS["label_text"],
            bold_type="bold",
        )

        self.subtitle_label = make_label(
            "Prepare your dataset, and define how the workload will run.",
            SIZES["subtitle_font_size"],
            COLORS["subtitle_text"],
            bold_type="normal",
        )

        self.title_layout.addWidget(self.title_label)
        self.title_layout.addWidget(self.subtitle_label)

        # ---------- Dataset card ----------
        self.upload_button = make_button(
            "Upload Dataset",
            COLORS["primary"],
            COLORS["button_text"],
        )
        
        self.upload_button.clicked.connect(self.upload_dataset)
        
        self.generate_button = make_button(
            "Generate Dataset",
            COLORS["primary"],
            COLORS["button_text"],
        )
        
        self.generate_button.clicked.connect(self.generate_dataset)

        self.dataset_buttons_layout = QHBoxLayout()
        self.dataset_buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.dataset_buttons_layout.setSpacing(12)
        self.dataset_buttons_layout.addWidget(self.upload_button)
        self.dataset_buttons_layout.addWidget(self.generate_button)
        self.dataset_buttons_layout.addStretch()  # keep buttons on the left

        self.dataset_hint_label = make_label(
            "Supported: 'CSV' problem-specific data file.",
            SIZES["label_font_size"],
            COLORS["muted_text"],
            bold_type="normal",
            alignment=Qt.AlignmentFlag.AlignLeft,
        )

        self.dataset_content = QWidget()
        dataset_content_layout = QVBoxLayout(self.dataset_content)
        dataset_content_layout.setContentsMargins(0, 4, 0, 0)
        dataset_content_layout.setSpacing(10)
        dataset_content_layout.addLayout(self.dataset_buttons_layout)
        dataset_content_layout.addWidget(self.dataset_hint_label)

        self.dataset_card = make_card(
            "Prepare your dataset",
            "Load an existing file or generate a synthetic dataset for the experiment.",
            SIZES["heading_font_size"],
            SIZES["subtitle_font_size"],
            COLORS["label_text"],       # title color
            COLORS["subtitle_text"],    # description color
            title_alignment=Qt.AlignmentFlag.AlignLeft,
            description_alignment=Qt.AlignmentFlag.AlignLeft,
            widget=self.dataset_content,
        )

        # ---------- Parameters card ----------
        self.parameters_panel = QWidget()
        self.parameters_layout = QGridLayout(self.parameters_panel)
        self.parameters_layout.setContentsMargins(0, 4, 0, 0)
        self.parameters_layout.setHorizontalSpacing(24)
        self.parameters_layout.setVerticalSpacing(16)
        self.parameters_layout.setColumnStretch(0, 1)
        self.parameters_layout.setColumnStretch(1, 1)

        self.parameters_card = make_card(
            "Experiment parameters",
            "Configure the parameters for the selected algorithm.",
            SIZES["heading_font_size"],
            SIZES["subtitle_font_size"],
            COLORS["label_text"],
            COLORS["subtitle_text"],
            title_alignment=Qt.AlignmentFlag.AlignLeft,
            description_alignment=Qt.AlignmentFlag.AlignLeft,
            widget=self.parameters_panel,
        )

        # ---------- Execution card ----------
        self.execution_panel = QWidget()
        self.execution_layout = QGridLayout(self.execution_panel)
        self.execution_layout.setContentsMargins(0, 4, 0, 0)
        self.execution_layout.setHorizontalSpacing(24)
        self.execution_layout.setVerticalSpacing(16)
        self.execution_layout.setColumnStretch(0, 1)
        self.execution_layout.setColumnStretch(1, 1)

        self.execution_card = make_card(
            "Execution settings",
            "Choose how the workload runs and how work is split across workers.",
            SIZES["heading_font_size"],
            SIZES["subtitle_font_size"],
            COLORS["label_text"],
            COLORS["subtitle_text"],
            title_alignment=Qt.AlignmentFlag.AlignLeft,
            description_alignment=Qt.AlignmentFlag.AlignLeft,
            widget=self.execution_panel,
        )

        fill_parameter_grid(self.execution_layout, EXECUTION_PARAMETERS, self.execution_inputs)
        
        # disable the execution inputs when the execution mode is sequential
        execution_mode_input = self.execution_inputs["Execution Mode"]
        if isinstance(execution_mode_input, QComboBox):
            execution_mode_input.currentTextChanged.connect(self.update_execution_inputs)
            self.update_execution_inputs(execution_mode_input.currentText())
        
        self.buttons_panel = QWidget()
        self.buttons_layout = QHBoxLayout(self.buttons_panel)
        self.buttons_layout.setContentsMargins(18, 4, 0, 0)
        self.buttons_layout.setSpacing(10)

        self.start_button = make_button(
            "Start Experiment",
            COLORS["primary"],
            COLORS["button_text"],
        )
        
        self.back_button = make_button(
            "Back",
            COLORS["primary"],
            COLORS["button_text"],
        )
        
        self.buttons_layout.addWidget(self.start_button)
        self.start_button.clicked.connect(self.on_next_clicked)
        
        self.buttons_layout.addWidget(self.back_button)
        self.back_button.clicked.connect(lambda: self.back_button_clicked.emit())
        
        self.buttons_layout.addStretch()  # keep buttons on the left
        
        # ---------- Assemble ----------
        self.configuration_layout.addWidget(self.title_panel)
        self.configuration_layout.addWidget(self.dataset_card)
        self.configuration_layout.addWidget(self.parameters_card)
        self.configuration_layout.addWidget(self.execution_card)
        self.configuration_layout.addWidget(self.buttons_panel)
        self.configuration_layout.addStretch()

    def set_algorithm(self, algorithm):
        self.algorithm = algorithm
        clear_layout(self.parameters_layout)
        self.parameter_inputs.clear()
        fill_parameter_grid(
            self.parameters_layout,
            ALGORITHM_PARAMETERS[self.algorithm],
            self.parameter_inputs,
        )

    def update_execution_inputs(self, execution_mode):
        """Disables the execution inputs that aren't needed for a certain mode."""
        
        dist_only = ["Task Scheduling", "Dask Fault Tolerance", "Load Balancing"]
        
        if execution_mode != DISTRIBUTED:
            for name, widget in self.execution_inputs.items():
                widget.setEnabled(name not in dist_only)
        
            if execution_mode == SEQUENTIAL:
                for name, widget in self.execution_inputs.items():
                    widget.setEnabled(name == "Execution Mode")
        
        else:
            for name, widget in self.execution_inputs.items():
                widget.setEnabled(True)
        
            
            
                
            
        
    def upload_dataset(self):
        # we pass four arguments to getOpenFileName: parent, title, directory, filter
        # this method return two things (file path, file filter)
        path, _ = QFileDialog.getOpenFileName(self, "Select CSV File", "/", "CSV Files (*.csv)")
        if not path:
            # self.show_message("No file selected", "Please select a CSV file to upload.")
            return

        try:
            data = np.loadtxt(path, delimiter=",", skiprows=1, ndmin=2)
        except Exception as e:
            show_message(self, "Invalid file", f"Could not read the CSV file:\n{e}")
            return

        if not (100 <= len(data) <= 1_000_000):
            show_message(self, "Invalid dataset size",
                            f"The dataset has {len(data):,} points. "
                            "It must contain between 100 and 1,000,000 points.")
            return

        self.DATASET_PATH = path
        self.dataset = data
        self.dataset_changed.emit(f"{os.path.basename(path)} ({len(data):,} points)")
        show_message(self, "Dataset uploaded",
                        f"Dataset uploaded successfully from {path}.",
                        icon = QMessageBox.Icon.Information)

    def generate_dataset(self):
        values = ask_values(
            "Generate Dataset",
            rows=[
                ("Number of points", 1000, 100, 1_000_000),
                ("Range minimum", 0, -10000, 10000),
                ("Range maximum", 1000, -10000, 1_000_000),
            ],
            message = "Choose the number of points and the range of values",
            parent = self,
        )
        
        if values is None:
            return
        
        num_points, low, high = values
        range_min, range_max = min(low, high), max(low, high)
        
        self.dataset = np.random.randint(min(range_min, range_max), max(range_min, range_max), size=(num_points, 2), )
        self.DATASET_PATH = f"Generated: {num_points} points in range [{range_min}, {range_max}]"
        
        self.dataset_changed.emit(f"Generated ({num_points:,} points, range: {range_min} - {range_max})")
        show_message(self, "Dataset generated", f"Dataset generated successfully with {num_points} points in range [{range_min}, {range_max}]." , icon = QMessageBox.Icon.Information)

        # # checking if the dataset file already exists
        # if not exists("Project/SavedResults/test_dataset.csv"):
        #     with open("Project/SavedResults/test_dataset.csv", "w") as f:
        #         f.write("x,y\n")
        #         for point in self.dataset:
        #             f.write(f"{point[0]},{point[1]}\n")
            
    def on_next_clicked(self):
        if self.dataset is None:
            show_message(self, "No Dataset", "Please generate or upload a dataset first.")
            return
        
        # if not self.validate_inputs():
        #     return
        
        self.experiment_started.emit(self.get_experiment_config())
        
    # def validate_inputs(self):
    #     n_workers = self.execution_inputs["Number of Workers"].value()
    #     n_chunks = self.execution_inputs["Chunk Size"].value()
        
    #     if n_workers > n_chunks:
    #         accepted = self.show_message(
    #             "Too many workers",
    #             f"You chose {n_workers} workers but only {n_chunks} chunks.\n"
    #             f"Extra workers would sit idle.\n\n"
    #             f"Press OK to run with {n_chunks} workers instead, "
    #             f"or Cancel to go back and change the settings yourself.",
    #             cancel_button = True
    #         )
            
    #         if not accepted:
    #             return False
            
    #         n_workers = n_chunks
    #         self.execution_inputs["Number of Workers"].setValue(n_workers)
        
    #     return True
   
    def get_experiment_config(self):
        """Collect every current value, ready to pass to your runner."""
        return {
            "data": self.dataset,
            "parameters": {k: read_input_value(w) for k, w in self.parameter_inputs.items()},
            "execution": {k: read_input_value(w) for k, w in self.execution_inputs.items()},
        }
