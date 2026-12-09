from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem
)
from PyQt6.QtGui import QFont
from routes import Route
from stops import Stop
from typing import Callable, TypeVar
from controller import Controller

T = TypeVar("T")

class StopInfoWidget(QWidget):
    def __init__(self, controller: Controller, parent = None):
        super().__init__(parent)
        
        self.controller: Controller = controller
        
        self.setMaximumHeight(200)
        self.setMinimumHeight(200)
        
        self.current_stop: Stop | None = None
        self.current_route: Route | None = None
        
        self.route_name = QLabel()
        self.stop_name = QLabel()
        self.headsign_0 = QLabel()
        self.headsign_1 = QLabel()
        
        _layout = QVBoxLayout()
        
        _layout.addWidget(self.route_name)
        _layout.addWidget(self.stop_name)
        _layout.addWidget(self.headsign_0)
        _layout.addWidget(self.headsign_1)
        
        self.setLayout(_layout)
        
        self.clear()
        
    def clear(self):
        self.current_stop = None
        self.current_route = None
        
        self.route_name.setText("Route: N/A")
        self.stop_name.setText("Stop: N/A")
        self.headsign_0.setText("")
        self.headsign_1.setText("")
        
    def refresh(self, route: Route | None, stop: Stop | None):
        self.current_route = route
        self.current_stop = stop
        
        self.get_content()
        
    def get_content(self):
        if self.current_route is None:
            self.clear()
            return
        
        self.route_name.setText(f"Route Name: {self.current_route.route_name}")
        if self.current_stop is not None:
            departures = self.current_route.find_next_departure(self.current_stop, self.controller.today)
            self.stop_name.setText(departures)
            
        else:
            self.stop_name.setText(f"Stop: N/A")
        
class SearchWidget(QWidget):
    selected_stop = pyqtSignal(object, object)
    
    def __init__(self, controller: Controller, parent = None):
        super().__init__(parent)
        
        self.controller = controller
        self.current_route: Route | None = None
        self.current_stops: list[Stop] = []
        
        self.last_route_search = ""
        self.last_stop_search = ""
        
        self.init_ui()
        self.refresh()
        
    def init_ui(self):
        self.setMinimumWidth(300)
        self.setMaximumWidth(550)
        
        self.route_search = QLineEdit()
        self.stop_search = QLineEdit()
        
        self.route_search.setPlaceholderText("Search for a route...")
        self.stop_search.setPlaceholderText("Select a route to search stops...")
        
        self.route_view = QListWidget()
        self.stop_view = QListWidget()
        
        self.route_view.setFont(QFont("Inter", 14))
        
        self.route_view.itemClicked.connect(self._route_selected)
        self.route_search.textChanged.connect(self.update_routes)
        
        self.stop_view.itemClicked.connect(self._stop_selected)
        self.stop_search.textChanged.connect(self.update_stops)
        
        self.stop_view.setEnabled(False)
        self.stop_search.setEnabled(False)
        
        _layout = QVBoxLayout()
        
        _layout.addWidget(self.route_search)
        _layout.addWidget(self.route_view)
        _layout.addWidget(self.stop_search)
        _layout.addWidget(self.stop_view)
        
        self.setLayout(_layout)
        
    def refresh(self):
        self.current_route = None
        self.current_stops.clear()
        
        self.last_route_search = ""
        self.last_stop_search = ""
        
        self.route_search.clear()
        self.stop_search.clear()
        
        self.route_search.setPlaceholderText("Search for a route...")
        self.stop_search.setPlaceholderText("Select a route to search stops...")
        
        self.stop_view.clear()
        
        self.stop_view.setEnabled(False)
        self.stop_search.setEnabled(False)
        
        self.update_view(self.route_view, self.controller.routes, lambda route: route.route_name, "")
        
    def add_item(self, view: QListWidget, obj: T, display: str):
        item = QListWidgetItem(display)
        item.setData(Qt.ItemDataRole.UserRole, obj)
        view.addItem(item)
        
    def get_item(self, item: QListWidgetItem, expected_type: type[T]) -> T:
        obj = item.data(Qt.ItemDataRole.UserRole)
        
        if not isinstance(obj, expected_type):
            raise TypeError(f"Expected object of type {expected_type.__name__}, but recieved {type(obj).__name__} instead")
        
        return obj
    
    def _route_selected(self, item: QListWidgetItem):
        route = self.get_item(item, Route)
        
        self.current_route = route
        
        self.stop_view.setEnabled(False)
        self.stop_search.setEnabled(False)
        
        self.stop_search.clear()
        self.stop_search.setPlaceholderText(f"Search for a stop along {route.route_name}...")
        
        self.last_stop_search = ""
        
        self.selected_stop.emit(self.current_route, None)
        QTimer.singleShot(0, lambda: self.populate_stops(route))
        
    def populate_stops(self, route: Route):
        if route is not self.current_route:
            return
        
        self.current_stops = route.default_stops.copy()
        
        self.update_view(self.stop_view, self.current_stops, lambda stop: stop.stop_name, "")
        
        self.stop_view.setEnabled(True)
        self.stop_search.setEnabled(True)
        
    def _stop_selected(self, item: QListWidgetItem):
        stop = self.get_item(item, Stop)
        self.selected_stop.emit(self.current_route, stop)
        
    def update_routes(self, search: str):
        self.update_view(self.route_view, self.controller.routes, lambda route: route.route_name, search)
        
        self.last_route_search = search
        
    def update_stops(self, search: str):
        if self.current_route is None:
            return
        
        self.update_view(self.stop_view, self.current_stops, lambda stop: stop.stop_name, search)
        self.last_stop_search = search
        
    def update_view(self, view: QListWidget, data: list[T], displayer: Callable[[T], str], search: str):
        last_search = self.last_route_search if view is self.route_view else self.last_stop_search
            
        if search and search.startswith(last_search):
            opts = [view.item(i).data(Qt.ItemDataRole.UserRole) for i in range(view.count())]
            
        else:
            opts = data
            
        results = []
        
        for obj in opts:
            display = displayer(obj)
            
            score = self.fuzzy(search.lower(), display.lower())
            
            if score > 0 or not search: 
                results.append((obj, score))
                
        results.sort(key = lambda result: result[1], reverse = True)
        
        view.clear()
        
        for obj, _ in results:
            self.add_item(view, obj, displayer(obj))
          
    @staticmethod  
    def fuzzy(needle: str, haystack: str) -> int:
        score = 0
        search_pos = 0
        last_match = 0

        needle_len = len(needle)
        haystack_len = len(haystack)

        if needle == haystack:
            return 1000

        if needle_len > haystack_len:
            return 0

        for i in range (haystack_len):
            if search_pos >= needle_len:
                break
            
            if needle[search_pos] == haystack[i]:
                if last_match:
                    score -= (i - last_match - 1) * 2
                    score = max(score, 1)

                if last_match and i == last_match + 1:
                    score += 10
                else:
                    score += 1

                if i == 0:
                    score += 20
                elif i <= 3:
                    score += 5

                last_match = i
                search_pos += 1

        if haystack[:search_pos] == needle:
            score += 100

        if search_pos < needle_len:
            return 0

        return score
        
        