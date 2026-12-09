from dataclasses import dataclass, field
from stops import Stop
from datetime import datetime, timezone
    
@dataclass(order = True)
class Trip():
    trip_id: int
    route_id: int
    direction: int
    headsign: str
    stops: list[Stop] = field(default_factory = list)
    
    def find_stop(self, stop_ids: list[int]) -> Stop | None:
        stop_ids = set(stop_ids)
        return next((stop for stop in self.stops if stop_ids.intersection(stop.stop_ids)), None)
    
    def __str__(self):
        return f"Trip ID: {self.trip_id} | Route ID: {str(self.route_id)} | Headsign/Direction: {self.headsign} / {self.direction} | {len(self.stops)} Stops"
    
@dataclass(order = True)
class Route():
    route_id: int
    route_name: str
    default_stops: list[Stop] = field(default_factory = list)
    trips: list[Trip] = field(default_factory = list)
    
    def find_stops(self, stop_ids: list[int]) -> list[tuple[Trip, Stop]]:
        all_stops = []
        
        for trip in self.trips:
            stop = trip.find_stop(stop_ids)
            if stop is not None:
                all_stops.append((trip, stop))
                
        return all_stops
    
    def find_next_departure(self, needle_stop: Stop, today: datetime) -> str:
        stops = [(trip, stop) for trip, stop in self.find_stops(needle_stop.stop_ids) if stop.departure_time is not None and stop.departure_time > today]
        
        next_departures = {}
        for trip, stop in stops:
            current = next_departures.get(trip.direction)
            if current is None or stop.departure_time < current[1].departure_time:
                next_departures[trip.direction] = (trip, stop)
                
        return "\n".join(f"Departing towards {trip.headsign} from {needle_stop.stop_name} at {stop.departure_time:%H:%M}" for trip, stop in next_departures.values())
    
    def __str__(self):
        stops_string = [str(stop) for stop in self.default_stops]
        return f"Route ID: {self.route_id} | Route Name: {self.route_name} | Stops: [{", ".join(stops_string)}] | {len(self.trips)} Trips"