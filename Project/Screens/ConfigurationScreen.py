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
    read_input_value,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

SEQUENTIAL, MULTI_CORE, DISTRIBUTED = EXECUTION_MODES


class ConfigurationScreen(QWidget):
    # emitted when Start is clicked; carries the whole configuration dict
    experiment_started = pyqtSignal(dict)
    
    def __init__(self):
        super().__init__()
        self.algorithm = None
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
        self.generate_button = make_button(
            "Generate Dataset",
            COLORS["primary"],
            COLORS["button_text"],
        )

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
        mode_input = self.execution_inputs["Execution Mode"]
        mode_input.currentTextChanged.connect(self._update_execution_fields)
        self._update_execution_fields(mode_input.currentText())
        
        self.start_button_panel = QWidget()
        self.start_button_layout = QVBoxLayout(self.start_button_panel)
        self.start_button_layout.setContentsMargins(18, 4, 0, 0)
        self.start_button_layout.setSpacing(10)

        self.start_button = make_button(
            "Start Experiment",
            COLORS["primary"],
            COLORS["button_text"],
        )
        
        self.start_button_layout.addWidget(self.start_button)
        self.start_button.clicked.connect(lambda: self.experiment_started.emit(self.get_experiment_config()))

        # ---------- Assemble ----------
        self.configuration_layout.addWidget(self.title_panel)
        self.configuration_layout.addWidget(self.dataset_card)
        self.configuration_layout.addWidget(self.parameters_card)
        self.configuration_layout.addWidget(self.execution_card)
        self.configuration_layout.addWidget(self.start_button_panel)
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

    def _update_execution_fields(self, mode):
        """Disable the settings that don't apply to the chosen execution mode."""
        parallel = (mode != SEQUENTIAL)
        distributed = (mode == DISTRIBUTED)

        for name in ("Number of Workers", "Chunk Size", "Task Scheduling", "Load Balancing"):
            self.execution_inputs[name].setEnabled(parallel)

        self.execution_inputs["Dask Fault Tolerance"].setEnabled(distributed)

    def get_experiment_config(self):
        """Collect every current value, ready to pass to your runner."""
        return {
            "algorithm": self.algorithm,
            "parameters": {k: read_input_value(w) for k, w in self.parameter_inputs.items()},
            "execution": {k: read_input_value(w) for k, w in self.execution_inputs.items()},
        }
