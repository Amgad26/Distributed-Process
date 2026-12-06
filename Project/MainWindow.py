from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from Engines.ExperimentRunner import experiment_start

# from Engines.OldResultsEngine import ResultsEngine
# from Engines.FakeEngine import DummyResultsEngine as ResultsEngine
from Engines.ResultsEngine import ResultsEngine

from GUIBuilder import COLORS, SIZES, make_label, make_navigation_panel
from Screens.AlgorithmsScreen import AlgorithmsScreen
from Screens.ConfigurationScreen import ConfigurationScreen
from Screens.DashboardScreen import DashboardScreen
from Screens.MonitoringScreen import MonitoringScreen
from Screens.ResultsScreen import ResultsScreen


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Distributed Algorithm")
        
        screen = QApplication.primaryScreen().availableGeometry()  # type: ignore
        width = int(screen.width() * 0.6)
        height = int(screen.height() * 0.65)
        self.setMinimumSize(width, height)
        
        self.setWindowIcon(QIcon("Project/Rescources/Icons/Logo 1.ico"))

        self.results_engine = ResultsEngine()  
        self.current_config = None  # will hold the config of the current experiment (for Results)
        self.dataset_path = None 
        
        self.create_screens()
        self.create_navigation()
        self.create_main_layout()
        self.connect_signals()
        
    def create_screens(self):
        # create instances of the screens
        # self.dashboard_screen = DashboardScreen()
        self.algorithms_screen = AlgorithmsScreen()
        self.configuration_screen = ConfigurationScreen()
        self.configuration_screen.dataset_changed.connect(self.on_dataset_changed)
        
        self.monitoring_screen = MonitoringScreen()
        self.results_screen = ResultsScreen(self.results_engine)
        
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
        
        # self.pages.addWidget(self.dashboard_screen)
        self.pages.addWidget(self.algorithms_screen)
        self.pages.addWidget(self.configuration_screen)
        self.pages.addWidget(self.monitoring_screen)
        self.pages.addWidget(self.results_screen)
        
        self.right_panel = QWidget()
        self.right_layout = QVBoxLayout(self.right_panel)
        
        self.right_layout.addWidget(self.pages)
        
        self.dataset_label = make_label(f"Dataset: {self.dataset_path}" , SIZES["subtitle_font_size"], COLORS["subtitle_text"], bold_type = "bold", alignment = Qt.AlignmentFlag.AlignRight)
        self.right_layout.addWidget(self.dataset_label)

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
        self.main_layout.addWidget(self.right_panel)
        
        self.setCentralWidget(central_widget)
        
    def connect_signals(self):
        # navigation button signals
        # self.navigation_buttons["Dashboard"].clicked.connect(
        #     lambda: self.change_page(self.dashboard_screen)
        # )
        
        self.navigation_buttons["Algorithms"].clicked.connect(
            lambda: self.change_page(self.algorithms_screen)
        )

        self.navigation_buttons["Results"].clicked.connect(self.show_results_page)
        
        self.algorithms_screen.algorithm_selected.connect(
            self.open_algorithm_configuration
        )

        # Start button (configuration screen) -> run the experiment and show the monitor
        self.configuration_screen.experiment_started.connect(self.start_experiment)
        
        # back button (configuration screen) -> return to the algorithms screen
        self.configuration_screen.back_button_clicked.connect(
            lambda: self.change_page(self.algorithms_screen, show_navigation=True)
        )

        # Back button (monitoring screen) -> return to the configuration screen
        self.monitoring_screen.back_clicked.connect(
            lambda: self.change_page(self.configuration_screen)
        )
        
        self.monitoring_screen.results_clicked.connect(self.open_results)

    def open_results(self, final_data):
        # save the run (config + measurements) and rebuild the chart files
        self.results_engine.save_experiment(self.current_config, final_data)
        self.show_results_page()

    def show_results_page(self):
        # reload from the saved files, then show the page with the navigation bar
        # (the Results screen has no Back button, so the navigation bar is the way out)
        self.results_screen.show_results()
        self.change_page(self.results_screen, show_navigation=True)

    def change_page(self, page, show_navigation=False):
        self.pages.setCurrentWidget(page)
        if show_navigation:
            self.navigation_panel.show()
        
    def open_algorithm_configuration(self, algorithm):
        self.configuration_screen.set_algorithm(algorithm)

        self.navigation_panel.hide()

        self.change_page(self.configuration_screen)

    def start_experiment(self, config):
        self.current_config = config
        monitor = experiment_start(config)
        self.monitoring_screen.start_updating(monitor)
        self.change_page(self.monitoring_screen)
        
    def on_dataset_changed(self, description):
        self.dataset_label.setText(f"Current data: {description}")
