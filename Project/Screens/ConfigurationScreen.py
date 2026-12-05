"""
1) make back button ✓
2) make generate dataset logic ✓
3) ui adjustments on configuration screen ✓
4) make upload dataset logic open file browser (take csv only) maybe make it as a dataframe and store it in a variable or numPy array ✓
5) remove execution mode combo box ✓
6) redesign the dashboard screen
7) name the application "Distributed Algorithm" ✓
8) choose an icon for the application ico. type file ✓
"""
import os

import numpy as np
from AlgorithmParameter import ALGORITHM_PARAMETERS, EXECUTION_PARAMETERS
from GUIBuilder import (
    COLORS,
    EXECUTION_MODES,
    SIZES,
    clear_layout,
    fill_parameter_grid,
    make_button,
    make_card,
    make_label,
    make_spin_box,
    read_input_value,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QMessageBox,
    QVBoxLayout,
    QWidget,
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
        """Disables the execution inputs when the execution mode is sequential."""
        enabled = execution_mode != SEQUENTIAL
        for name, widget in self.execution_inputs.items():
            if name != "Execution Mode":
                widget.setEnabled(enabled)
        
    def upload_dataset(self):
        # we pass four arguments to getOpenFileName: parent, title, directory, filter
        # this method return two things (file path, file filter)
        path, _ = QFileDialog.getOpenFileName(self, "Select CSV File", "/", "CSV Files (*.csv)")
        if not path:
            return self.show_message("No file selected", "Please select a CSV file to upload.")
        
        self.DATASET_PATH = path
        self.dataset = np.loadtxt(self.DATASET_PATH, delimiter=",", skiprows=1)
        
        self.dataset_changed.emit(f"{os.path.basename(path)} ({len(self.dataset):,} points)")
        self.show_message("Dataset uploaded", f"Dataset uploaded successfully from {self.DATASET_PATH}." , icon = QMessageBox.Icon.Information)
        # print(self.dataset)
        
    def generate_dataset(self):
        dialog = self.CustomDialog()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            num_points = dialog.spin_box.value()
            range_min = dialog.min_box.value()
            range_max = dialog.max_box.value()
            self.dataset = np.random.randint(min(range_min, range_max), max(range_min, range_max), size=(num_points, 2), )
            self.DATASET_PATH = f"Generated: {num_points} points in range [{range_min}, {range_max}]"
            
            self.dataset_changed.emit(f"Generated ({num_points:,} points, range [{range_min}, {range_max}])")
            self.show_message("Dataset generated", f"Dataset generated successfully with {num_points} points in range [{range_min}, {range_max}]." , icon = QMessageBox.Icon.Information)

        # # checking if the dataset file already exists
        # if not exists("Project/SavedResults/test_dataset.csv"):
        #     with open("Project/SavedResults/test_dataset.csv", "w") as f:
        #         f.write("x,y\n")
        #         for point in self.dataset:
        #             f.write(f"{point[0]},{point[1]}\n")
            
    def show_message(self, title, message, icon = QMessageBox.Icon.Warning , cancel_button = False):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(message)
        box.setIcon(icon)

        box.setStyleSheet(f"""
            QMessageBox {{
                background-color: {COLORS['background']};
            }}
            QLabel {{
                color: {COLORS['label_text']};
                font-size: {SIZES['label_font_size']}px;
            }}
        """)

        ok_button = make_button("OK")
        box.addButton(ok_button, QMessageBox.ButtonRole.AcceptRole)

        if cancel_button:
            cancel_button = make_button("Cancel")
            box.addButton(cancel_button, QMessageBox.ButtonRole.RejectRole)

        box.exec()
        return box.clickedButton() == ok_button
            
    def on_next_clicked(self):
        if self.dataset is None:
            self.show_message("No Dataset", "Please generate or upload a dataset first.")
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
        
    class CustomDialog(QDialog):
        def __init__(self):
            super().__init__()
            
            self.setWindowTitle("Generate Dataset")
            
            self.setStyleSheet(f"""
                QDialog {{
                    background-color: {COLORS['background']};
                }}
            """)
            
            self.ok_button = make_button("OK" , fill_the_space = True)
            self.ok_button.clicked.connect(self.accept)
            self.ok_button.setDefault(True)
            
            self.dialog_layout = QVBoxLayout()
            message = make_label(
                "Choose the number of points to generate for the dataset and the range of values (min, max)",
                SIZES["label_font_size"],
                COLORS["label_text"],
                bold_type = "normal",
                alignment = Qt.AlignmentFlag.AlignCenter,
            )
            
            self.spin_box = make_spin_box(1000 , 2 , 1_000_000)
            
            self.range_widget = QWidget()
            self.range_layout = QHBoxLayout(self.range_widget)
            self.min_box = make_spin_box(0, -10000, 10000)
            self.max_box = make_spin_box(1000, -1000, 1_000_000)
            self.range_layout.addWidget(self.min_box)
            self.range_layout.addWidget(self.max_box)
            
            self.dialog_layout.addWidget(message)
            self.dialog_layout.addWidget(self.spin_box)
            self.dialog_layout.addWidget(self.range_widget)
            self.dialog_layout.addWidget(self.ok_button)
            
            self.setLayout(self.dialog_layout)
