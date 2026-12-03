from GUIBuilder import ALGORITHMS, COLORS, SIZES, make_button, make_card, make_label
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QVBoxLayout,
    QWidget,
)


class AlgorithmsScreen(QWidget):
    
    algorithm_selected = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.algorithms_layout = QVBoxLayout(self)
        self.algorithms_layout.setContentsMargins(0, 0, 0, 0)
        self.algorithms_layout.setSpacing(18)
        
        self.setObjectName("algorithmsScreen")
        
        # title label
        self.title_label = make_label(
            "Choose An Algorithm",
            SIZES["title_font_size"],
            COLORS["label_text"],
            bold_type = "bold"
        )
        
        self.title_label.setContentsMargins(0, 10, 0, 0)
        self.algorithms_layout.addWidget(self.title_label)
        
        # subtitle label
        self.subtitle_label = make_label(
            "Select an algorithm from the list below to view its details and execute it.",
            SIZES["subtitle_font_size"],
            COLORS["subtitle_text"],
            bold_type = "normal"
        )
        
        self.subtitle_label.setContentsMargins(0, 0, 0, 40)
        self.algorithms_layout.addWidget(self.subtitle_label)

        # self.algorithms_layout.addStretch()
        
        # available algorithms list
        available_algorithms_panel = QWidget()
        available_algorithms_layout = QVBoxLayout()
        available_algorithms_panel.setObjectName("algorithmsPanel")
        
        available_algorithms = ALGORITHMS
        algorithms_descriptions = ["Partition a large collection of numerical points into K clusters by iteratively assigning points and updating cluster centers.",
                                   "Analyze large networks using breadth-first search, shortest paths, PageRank, and degree centrality.",
                                   "Simulate financial investment scenarios to estimate average return, loss probability, Value at Risk, and worst-case outcomes."]
        
        
        for i in range(len(available_algorithms)):
            
            select_button = make_button(
                "Select",
                COLORS["success"],
                COLORS["button_text"],
            )
            
            if available_algorithms[i] != "K-Means Clustering":
                select_button.setEnabled(False)
            
            select_button.clicked.connect(
                lambda checked = False, algorithm = available_algorithms[i]:
                    self.algorithm_selected.emit(algorithm)
            )
            
            make_card_widget = make_card(
                available_algorithms[i],
                algorithms_descriptions[i],
                SIZES["heading_font_size"],
                SIZES["subtitle_font_size"],
                COLORS["subtitle_text"],
                COLORS["label_text"],
                title_alignment = Qt.AlignmentFlag.AlignLeft,
                description_alignment = Qt.AlignmentFlag.AlignLeft,
                widget = select_button
            )
            available_algorithms_layout.addWidget(make_card_widget)

        available_algorithms_panel.setLayout(available_algorithms_layout)
        
        self.algorithms_layout.addWidget(available_algorithms_panel)
        self.algorithms_layout.addStretch()
