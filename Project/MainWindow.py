from GUIBuilder import COLORS, make_navigation_panel
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from Screens.DashboardScreen import DashboardScreen


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Welcome to the Application")
        
        screen = QApplication.primaryScreen().availableGeometry()  # type: ignore
        width = int(screen.width() * 0.4)
        height = int(screen.height() * 0.5)
        self.setMinimumSize(width, height)
        
        self.create_screens()
        self.create_navigation()
        self.create_main_layout()
        self.connect_signals()
        
    def create_screens(self):
        # create instances of the screens
        self.dashboard_screen = DashboardScreen()
        
    def create_navigation(self):
        self.navigation_panel , self.navigation_buttons = make_navigation_panel()
        
        self.navigation_panel.setObjectName("navigationPanel")
        self.navigation_panel.setFixedWidth(220)
        
        self.navigation_panel.setStyleSheet(f"""
            QWidget#navigationPanel {{
                background-color: {COLORS['sidebar']};
            }}
        """)
        
    def create_main_layout(self):
        # create stacked widget to hold the screens
        self.pages = QStackedWidget()
        
        self.pages.addWidget(self.dashboard_screen)
        
        # main application layout
        central_widget = QWidget()
        central_widget.setObjectName("centralWidget")
        
        central_widget.setStyleSheet(f"""
            QWidget#centralWidget {{
                background-color: {COLORS['background']};
            }}
        """)
        
        self.main_layout = QHBoxLayout(central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)  
        
        self.main_layout.addWidget(self.navigation_panel)
        self.main_layout.addWidget(self.pages)
        
        self.setCentralWidget(central_widget)
        
    def connect_signals(self):
        # navigation button signals
        self.navigation_buttons["Dashboard"].clicked.connect(
            lambda: self.change_page(self.dashboard_screen)
        )
        
    def change_page(self, page):
        self.pages.setCurrentWidget(page)    