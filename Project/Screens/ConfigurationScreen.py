from PyQt6.QtWidgets import QVBoxLayout, QWidget


class ConfigurationScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.configuration_layout = QVBoxLayout(self)
        self.configuration_layout.setContentsMargins(0, 0, 0, 0)
        self.configuration_layout.setSpacing(18)
        
        self.setObjectName("configurationScreen")
        
    def set_algorithm(self, algorithm):
        self.algorithm = algorithm

        