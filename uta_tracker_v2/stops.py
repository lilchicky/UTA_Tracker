from dataclasses import dataclass
from datetime import datetime

@dataclass(order = True)
class Stop():
    stop_sequence: int
    stop_id: int
    stop_name: str
    route_id: int
    
    def __str__(self):
        return f"Route ID: {self.route_id} | Stop ID: {self.stop_id} | Stop Name: {self.stop_name}"
    
class LiveStop(Stop):
    arrival_time: datetime
    departure_time: datetime
    trip_id: int
    
    def __str__(self):
        return f"{super().__str__()} | Arriving: {self.arrival_time} | Departing: {self.departure_time} | Associated Trip: {self.trip_id}"
    