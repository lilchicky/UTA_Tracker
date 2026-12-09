from PyQt6.QtWidgets import (
    QWidget,
    QMainWindow,
    QPushButton,
    QGridLayout,
    QVBoxLayout,
    QHBoxLayout
)

from widgets import StopInfoWidget, SearchWidget
from controller import Controller

'''
OSMnx paper citation:
Boeing, G. (2025). Modeling and Analyzing Urban Networks and Amenities with OSMnx. Geographical Analysis 57 (4), 567-577. doi:10.1111/gean.70009
'''

class UTAUI(QMainWindow):
    def __init__(self, controller: Controller, parent = None):
        super().__init__(parent)
        
        self.controller = controller
        
        self.init_ui()
        
    def init_ui(self):
        self.setWindowTitle("UTA Transit Tracker")
        self.setGeometry(100, 100, 1200, 800)
        
        self.main_pane = QWidget()
        self.setCentralWidget(self.main_pane)
        
        _layout = QVBoxLayout(self.main_pane)
        
        self.search_pane = self.build_search_pane()
        self.info_pane = self.build_info_pane()
        
        _layout.addWidget(self.search_pane)
        _layout.addWidget(self.info_pane)
        
    def build_search_pane(self):
        search = QWidget()
        search.setFixedHeight(40)
        
        _layout = QHBoxLayout(search)
        
        self.refresh_button = QPushButton("Refresh Static Data")
        self.refresh_button.clicked.connect(self.refresh_data)
        
        self.controller.refresh_started.connect(self.on_refresh_start)
        self.controller.refresh_finished.connect(self.on_successful_refresh)
        self.controller.refresh_failed.connect(self.on_failed_refresh)
        
        _layout.addWidget(self.refresh_button)
        
        return search
    
    def build_info_pane(self):
        info = QWidget()
        
        self.route_data = StopInfoWidget()
        self.search = SearchWidget(self.controller)
        
        self.search.selected_stop.connect(self.route_data.refresh)
        
        _layout = QGridLayout(info)
        _layout.addWidget(self.search, 1, 0)
        _layout.addWidget(self.route_data, 1, 1)
        
        return info
    
    def refresh_data(self):
        self.controller.refresh()
        
    def on_refresh_start(self):
        self.main_pane.setEnabled(False)
        
    def on_successful_refresh(self):
        self.main_pane.setEnabled(True)
        self.search.refresh()
        self.route_data.clear()
        
    def on_failed_refresh(self):
        self.main_pane.setEnabled(True)