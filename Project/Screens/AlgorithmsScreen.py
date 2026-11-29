from PyQt6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


class AlgorithmsScreen(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.algorithms_layout = QVBoxLayout(self)
        self.algorithms_layout.setContentsMargins(0, 0, 0, 0)
        self.algorithms_layout.setSpacing(18)
        
        self.setObjectName("algorithmsScreen")