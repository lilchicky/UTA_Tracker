from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QGridLayout,
    QHBoxLayout
)
from transit import Route, Stop
from controller import Controller

class StopInfoWidget(QWidget):
    def __init__(self, controller: Controller, parent = None):
        super().__init__(parent)
        
        self.controller: Controller = controller
        
        self.setMinimumHeight(200)
        
        self.current_stop: Stop | None = None
        self.current_route: Route | None = None
        
        self.route_name = QLabel()
        self.route_id = QLabel()
        self.stop_name = QLabel()
        
        self.route_name.setObjectName("infoCard")
        self.route_id.setObjectName("infoCard")
        self.stop_name.setObjectName("infoCard")
        
        self.route_id.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        
        info_layout = QGridLayout()
        info_layout.addWidget(self.route_name, 0, 0)
        info_layout.addWidget(self.route_id, 0, 1)
        info_layout.addWidget(self.stop_name, 1, 0, 1, 2)
        
        info_layout.setColumnStretch(0, 1)
        info_layout.setColumnStretch(1, 1)
        info_layout.setContentsMargins(0, 0, 0, 0)
        
        departure_layout = QVBoxLayout()
        departure_layout.setSpacing(8)
        
        self.departure_rows = {}
        
        for direction, arrow in [(0, "▶"), (1, "◀")]:
            departure_card = QWidget()
            departure_card.setObjectName("departureCard")
            
            box = QHBoxLayout(departure_card)
            box.setContentsMargins(12, 8, 12, 8)
            box.setSpacing(10)
            
            arrow_label = QLabel(arrow)
            destination_label = QLabel()
            time_label = QLabel()
            
            arrow_label.setObjectName("departureArrow")
            destination_label.setObjectName("departureDestination")
            time_label.setObjectName("departureTime")
            
            time_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            
            box.addWidget(arrow_label)
            box.addWidget(destination_label, 1)
            box.addWidget(time_label)
            
            departure_layout.addWidget(departure_card)
            
            self.departure_rows[direction] = (destination_label, time_label)
            
        main_layout = QVBoxLayout(self)
        main_layout.addLayout(info_layout)
        main_layout.addSpacing(8)
        main_layout.addLayout(departure_layout)
        main_layout.addStretch()
        
        self.clear()
        
    def clear(self):
        self.current_route = None
        self.current_stop = None
        
        self.route_name.setText("Route: --")
        self.route_id.setText("Route ID: --")
        self.stop_name.setText("Stop: --")
        
        for destination, time in self.departure_rows.values():
            destination.clear()
            time.clear()
            
    def refresh(self, route: Route | None, stop: Stop | None):
        self.current_route = route
        self.current_stop = stop
        
        self.get_content()
        
    def get_content(self):
        if self.current_route is None:
            self.clear()
            return
        
        self.route_name.setText(f"Route: {self.current_route.route_name}")
        self.route_id.setText(f"Route ID: {self.current_route.route_id}")
        
        if self.current_stop is None:
            self.stop_name.setText("Stop: --")
            return
        
        self.stop_name.setText(f"Stop: {self.current_stop.stop_name}")
        
        departures = self.current_route.find_next_departure(self.current_stop, self.controller.today)
        
        for direction, (dest, time) in self.departure_rows.items():
            result = departures.get(direction)
            
            if result is None:
                dest.setText("No upcoming departures in this direction")
                time.clear()
                continue
            
            trip, departure_stop = result
            
            dest.setText(f"Towards {trip.headsign}")
            
            formatted_time = departure_stop.departure_time.strftime("%I:%M %p").lstrip("0")
            
            time.setText(formatted_time)