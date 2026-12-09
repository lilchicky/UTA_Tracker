from dataclasses import dataclass, field
from stops import Stop
from datetime import datetime, timezone
    
@dataclass(order = True)
class Trip():
    trip_id: int
    route_id: int
    direction: int
    headsign: str
    stops: list[Stop] = field(default_factory = list[Stop])
    
    def find_stop(self, stop_id: int) -> Stop:
        return next((stop for stop in self.stops if stop.stop_id == stop_id), False)
    
    def __str__(self):
        return f"Trip ID: {self.trip_id} | Route ID: {str(self.route_id)} | Headsign/Direction: {self.headsign} / {self.direction} | {len(self.stops)} Stops"
    
@dataclass(order = True)
class Route():
    route_id: int
    route_name: str
    default_stops: list[Stop] = field(default_factory = list[Stop])
    trips: list[Trip] = field(default_factory = list[Trip])
    
    def find_stops(self, stop_id: int) -> list[Stop]:
        all_stops = []
        for trip in self.trips:
            stops = trip.find_stop(stop_id)
            if stops:
                all_stops.append(stops)
                
        return all_stops
    
    def find_next_departure(self, stop_id: int, today: datetime):
        stops = self.find_stops(stop_id)
        stops.sort(key = lambda date: date.departure_time, reverse = True)
        
        return next((stop for stop in stops if stop.departure_time > today), None)
    
    def __str__(self):
        stops_string = [str(stop) for stop in self.default_stops]
        return f"Route ID: {self.route_id} | Route Name: {self.route_name} | Stops: [{", ".join(stops_string)}] | {len(self.trips)} Trips"