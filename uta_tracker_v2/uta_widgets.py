import pandas as pd

from datetime import datetime, timezone
from gtfs_data import GTFSData, GtfsLoadError
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget
)
from PyQt6.QtGui import QFont
from config import UTA_TRIP_UPDATE_URL, UTA_VEHICLES_URL, LOGGER
from util import format_name, WorkerThread, get_next_departures

class StationInfoWidget(QWidget):
    def __init__(self):
        super().__init__()
        
        self.setMaximumHeight(200)
        self.setMinimumHeight(200)

        self.route_name = QLabel()
        self.stop_name = QLabel()
        self.headsign_north = QLabel()
        self.headsign_south = QLabel()
        
        self.update_label({})

        main_layout = QVBoxLayout()
        main_layout.addWidget(self.route_name)
        main_layout.addWidget(self.stop_name)
        main_layout.addWidget(self.headsign_north)
        main_layout.addWidget(self.headsign_south)

        self.setLayout(main_layout)

    def update_label(self, new_data: dict):
        for _, route in new_data.items():
            LOGGER.info(f"Generating departure info label for route {route.get("route_name")}...")

            self.route_name.setText(f"Route: {route.get("route_name")}")
            self.stop_name.setText(f"Stop: {route.get("stop_name")}")
            self.headsign_north.setText(f"North Final Stop: {route.get("trip_headsign_north")}")
            self.headsign_south.setText(f"South Final Stop: {route.get("trip_headsign_south")}")
            
            break
        
class SearchTripsWidget(QWidget):
    station_selected = pyqtSignal(dict)
    
    def __init__(self, gd: GTFSData):
        super().__init__()
        self.gd = gd
        
        self.last_route_search = ""
        self.last_station_search = ""
        
        self.init_ui()
        self.refresh()
        
    def init_ui(self):
        self.setMaximumWidth(350)
        self.setMinimumWidth(250)
        
        self.station_search = QLineEdit()
        self.route_search = QLineEdit()
        
        self.route_search.setPlaceholderText("Search a route...")
        
        self.station_view = QListWidget()
        self.route_view = QListWidget()
        
        self.route_view.setFont(QFont("Inter", 14))
        
        self.route_view.itemClicked.connect(lambda x: self.pause_widget(self.populate_stations, x.text()))
        self.station_view.itemClicked.connect(lambda x: self._emit_station_data(x.text()))
        
        self.route_search.textChanged.connect(lambda x: self.update_routes(x))
        self.station_search.textChanged.connect(lambda x: self.update_stops(x))
        
        self.station_view.addItem("Select a route!")
        self.station_view.setEnabled(False)
        self.station_search.setEnabled(False)
        
        main_layout = QVBoxLayout()
        main_layout.addWidget(self.route_search)
        main_layout.addWidget(self.route_view)
        main_layout.addWidget(self.station_search)
        main_layout.addWidget(self.station_view)
        
        self.setLayout(main_layout)
        
    def refresh(self):
        self.gd.refresh_static_data()
        
        self.static = self.gd.get_trips_from_name("")
        self.all_routes = [format_name(route) for route in self.static["route_long_name"].unique()]
        self.current_stops = []
        
        self.route_view.clear()
        self.update_list(self.route_view, self.all_routes, self.route_search.text(), self.last_route_search)
        
        self.station_view.clear()
        
    def get_current_data(self) -> pd.DataFrame:
        try:
            return self.gd.get_current(self.static, UTA_TRIP_UPDATE_URL, UTA_VEHICLES_URL)
            
        except GtfsLoadError as e:
            LOGGER.critical("Failed to retrieve current protobuf data.")
            LOGGER.exception(e)
            
    def _emit_station_data(self, station):
        departures = get_next_departures(
            self.get_current_data(), 
            datetime.now(timezone.utc).astimezone(self.gd.agency_tzinfo), 
            station = station
        )
        
        self.station_selected.emit(departures)
        
    def populate_stations(self, route: str):
        self.station_search.setEnabled(True)
        self.station_view.setEnabled(True)
        
        self.static = self.gd.get_trips_from_name(route)
        
        self.station_view.clear()
        self.station_view.addItem("Finding stops...")
        self.station_search.setPlaceholderText(f"Search for a stop along {route}...")
            
        self.current_stops = self.get_current_data()["stop_name"].unique()
        self.current_stops = [format_name(entry) for entry in self.current_stops]
        
        self.station_view.clear()
        self.station_view.addItems(self.current_stops)
        self.station_view.sortItems(Qt.SortOrder.AscendingOrder)
        
    def pause_widget(self, func: function, *args: any) -> None:
        thread = WorkerThread(func, *args, parent = self)
        thread.result_ready.connect(lambda: self.setEnabled(True))
        thread.finished.connect(thread.deleteLater)
        thread.start()
        self.setEnabled(False)
        
    def update_stops(self, search: str):
        self.update_list(self.station_view, self.current_stops, search, self.last_station_search)
        self.last_station_search = search
        
    def update_routes(self, search: str):
        self.update_list(self.route_view, self.all_routes, search, self.last_route_search)
        self.last_route_search = search
        
    def update_list(self, current_widget: QListWidget, source_list: list, current_search: str, last_search: str):
        if not current_search:
            current_widget.clear()
            current_widget.addItems(source_list)
        
        else:        
            current_results = [current_widget.item(x).text() for x in range(current_widget.count())] if current_search.startswith(last_search) else source_list
            current_widget.clear()

            new_results = []
            check_search = current_search.lower()
            search_chars = set(check_search)

            for result in current_results:
                check_result = result.lower()
                if not all(char in check_result for char in search_chars):
                    continue

                score = self.search(check_search, check_result)

                if score > 0:
                    new_results.append({
                        "val": result,
                        "score": score
                    })

            new_results.sort(key = lambda x: x["score"], reverse = True)
            new_results = [entry["val"] for entry in new_results]

            current_widget.addItems(new_results)

    def search(self, needle: str, haystack: str):
        score = 0
        search_pos = 0
        last_match = 0

        needle_len = len(needle)
        haystack_len = len(haystack)

        if needle == haystack:
            return 1000
        
        if needle_len > haystack_len:
            return 0

        for i in range(haystack_len):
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


        