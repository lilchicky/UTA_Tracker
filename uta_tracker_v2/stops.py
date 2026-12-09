from dataclasses import dataclass, field
from datetime import datetime

@dataclass(order = True)
class Stop():
    stop_sequence: int
    stop_id: int
    stop_name: str
    route_id: int
    
    arrival_time: datetime = None
    departure_time: datetime = None
    
    def __str__(self):
        return f"Route ID: {self.route_id} | Stop ID: {self.stop_id} | Stop Name: {self.stop_name} | Arriving: {str(self.arrival_time)} | Departing: {str(self.departure_time)}"
    