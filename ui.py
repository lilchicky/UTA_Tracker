import logging

from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget,
    QMainWindow,
    QPushButton,
    QGridLayout,
    QVBoxLayout,
    QHBoxLayout,
    QLabel
)

from search_widget import SearchWidget
from stop_info_widget import StopInfoWidget
from controller import Controller, DataSource
from config import LOGGER_NAME

class UTATrackerUI(QMainWindow):
    LOGGER = logging.getLogger(LOGGER_NAME)
    
    def __init__(self, controller: Controller, parent = None):
        super().__init__(parent)
        
        self.controller = controller
        
        self.init_ui()
        
    def init_ui(self):
        self.setWindowTitle("UTA Transit Tracker")
        self.setGeometry(100, 100, 1200, 800)

        with open(Path(__file__).parent / "ui-style.qss") as f:
            self.setStyleSheet(f.read())
        
        self.main_pane = QWidget()
        self.setCentralWidget(self.main_pane)
        
        _layout = QVBoxLayout(self.main_pane)
        _layout.setContentsMargins(12, 12, 12, 12)
        _layout.setSpacing(12)
        
        self.search_pane = self.build_control_pane()
        self.info_pane = self.build_search_pane()
        
        _layout.addWidget(self.search_pane)
        _layout.addWidget(self.info_pane)
        
    def build_control_pane(self):
        _control = QWidget()
        _control.setObjectName("controlPane")
        _control.setMinimumHeight(64)
        
        _layout = QHBoxLayout(_control)
        _layout.setContentsMargins(16, 8, 16, 8)
        _layout.setSpacing(12)
        
        self.refresh_button = QPushButton("Refresh Data")
        self.refresh_button.setFixedSize(180, 40)
        self.refresh_button.clicked.connect(self.refresh_data)
        
        self.status = QLabel("Gathering GTFS data...")
        self.status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        
        _layout.addWidget(self.refresh_button)
        _layout.addStretch()
        _layout.addWidget(self.status)
        
        self.controller.refresh_started.connect(self.on_refresh_start)
        self.controller.refresh_succeeded.connect(self.on_successful_refresh)
        self.controller.refresh_failed.connect(self.on_failed_refresh)
        self.controller.refresh_status.connect(self.on_refresh_status)
        
        return _control
    
    def build_search_pane(self):
        info = QWidget()
        
        self.route_data = StopInfoWidget(self.controller)
        self.search = SearchWidget(self.controller)
        
        self.search.selected_stop.connect(self.route_data.refresh)
        
        _layout = QGridLayout(info)
        _layout.addWidget(self.search, 1, 0)
        _layout.addWidget(self.route_data, 1, 1)
        
        return info
    
    def refresh_data(self):
        self.LOGGER.info("Refreshing GTFS data...") 
        self.controller.refresh()
        
    def on_refresh_status(self, status: str):
        self.status.setText(status)
        
    def on_refresh_start(self):
        self.status.setText("Refreshing GTFS data...")
        self.route_data.clear()
        self.main_pane.setEnabled(False)
        
    def on_successful_refresh(self, source: DataSource):
        
        match source:
            case DataSource.STATIC:
                self.status.setText(f"Successfully loaded {len(self.controller.routes)} routes from STATIC data. Live data could not be retrieved.")
            case DataSource.LIVE:
                self.status.setText(f"Successfully loaded {len(self.controller.routes)} routes from LIVE data.")
            case _:
                self.status.setText(f"Successfully loaded {len(self.controller.routes)} routes.")
        
        self.main_pane.setEnabled(True)
        self.search.refresh()
        
    def on_failed_refresh(self, err: str):
        self.status.setText(f"GTFS data refresh failed: {err}. Check logs for more details.")
        self.main_pane.setEnabled(True)