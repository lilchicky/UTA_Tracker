import sys

from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QMainWindow,
    QPushButton,
    QGridLayout,
    QVBoxLayout,
    QHBoxLayout
)

from widgets import StopInfoWidget, SearchWidget
from routes import *
from data_handler import GTFSData

'''
OSMnx paper citation:
Boeing, G. (2025). Modeling and Analyzing Urban Networks and Amenities with OSMnx. Geographical Analysis 57 (4), 567-577. doi:10.1111/gean.70009
'''

class UTAUI(QMainWindow):
    def __init__(self, routes: list[Route], parent = None):
        super().__init__(parent)
        
        self.routes = routes
        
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
        #self.refresh_button.clicked.connect(self.refresh_static_data)
        
        _layout.addWidget(self.refresh_button)
        
        return search
    
    def build_info_pane(self):
        info = QWidget()
        
        self.route_data = StopInfoWidget()
        self.search = SearchWidget(self.routes)
        
        self.search.selected_stop.connect(self.route_data.refresh)
        
        _layout = QGridLayout(info)
        _layout.addWidget(self.search, 1, 0)
        _layout.addWidget(self.route_data, 1, 1)
        
        return info

def ui(routes: list[Route]):
    app = QApplication(sys.argv)
    window = UTAUI(routes)
    window.show()
    sys.exit(app.exec())