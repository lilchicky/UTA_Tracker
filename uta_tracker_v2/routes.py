from dataclasses import dataclass, field
from stops import Stop, LiveStop

@dataclass(order = True)
class Route():
    route_id: int
    route_name: str
    stops: list = field(default_factory = list[Stop])
    
    def __str__(self):
        stops_string = [str(stop) for stop in self.stops]
        return f"Route ID: {self.route_id} | Route Name: {self.route_name} | Stops: [{", ".join(stops_string)}]"
    
@dataclass(order = True)
class Trip():
    trip_id: int
    route: Route
    direction: int
    headsign: str
    
    live_stops: list = field(default_factory = list[LiveStop])
    
    def __str__(self):
        return f"Trip ID: {self.trip_id} | Route: {str(self.route)} | Headsign/Direction: {self.headsign} / {self.direction}"