import re

from dataclasses import dataclass, field
from datetime import datetime

from config import ACRONYMS, TRANSLATE, TRIM_START, TRIM_END
    
def format_name(name: str) -> str:
    '''
    Formats a string into a consistent capital/lowercase format, with config:
    
    Words in `ACRONYMS` will remain all caps
    Words in `TRANSLATE` (as the key) will be replaced with the value of that key
    Words in `TRIM_START` will be removed from the beginning of strings
    Words in `TRIM_END` will be removed from the end of strings
    '''
    
    name = name.lower()
    words = re.split(r'([\s//\(\)])', name)
    words = [word for word in words if word.strip()]
    
    if words and words[0] in TRIM_START:
        words = words[1:]
        
    if words and words[-1] in TRIM_END:
        words = words[:-1]
    
    for i, word in enumerate(words):
        if word in ACRONYMS:
            words[i] = word.upper()
            
        elif word in TRANSLATE:
            words[i] = TRANSLATE[word]
            
        else:
            if not word[:1].isdigit():
                words[i] = word.title()
    
    formatted = " ".join(words)
    formatted = re.sub(r"\(\s*(.*?)\s\)", r"(\1)", formatted)
    formatted = re.sub(r"\s*\(\s*(?=[^()]*$)", " ", formatted.strip())
    
    return formatted
    
@dataclass(order = True)
class Stop():
    '''Data describing an instance of a stop along a `Trip`.'''
    stop_sequence: int
    stop_name: str
    route_id: int
    stop_ids: list[int] = field(default_factory = list)
    
    arrival_time: datetime = None
    departure_time: datetime = None
    
    def __post_init__(self):
        self.stop_name = format_name(str(self.stop_name))
    
    def __str__(self):
        return f"Route ID: {self.route_id} | Stop ID: {self.stop_ids} | Stop Name: {self.stop_name} | Arriving: {str(self.arrival_time)} | Departing: {str(self.departure_time)}"
    
@dataclass(order = True)
class Trip():
    '''A unique trip, containing a list of stops along this trip.'''
    trip_id: int
    route_id: int
    direction: int
    headsign: str
    stops: list[Stop] = field(default_factory = list)
    
    def __post_init__(self):
        self.headsign = format_name(str(self.headsign))
    
    def find_stop(self, stop_ids: list[int]) -> Stop | None:
        '''Return the first instance of a stop stored in this trip with a stop ID contained in `stop_ids`'''
        stop_ids = set(stop_ids)
        return next((stop for stop in self.stops if stop_ids.intersection(stop.stop_ids)), None)
    
    def __str__(self):
        return f"Trip ID: {self.trip_id} | Route ID: {str(self.route_id)} | Headsign/Direction: {self.headsign} / {self.direction} | {len(self.stops)} Stops"
    
@dataclass(order = True)
class Route():
    '''A unique route, containing a list of trips planned (past or future) for this route ID.'''
    route_id: int
    route_name: str
    default_stops: list[Stop] = field(default_factory = list)
    trips: list[Trip] = field(default_factory = list)
    
    def __post_init__(self):
        self.route_name = format_name(str(self.route_name))
    
    def find_stops(self, stop_ids: list[int]) -> list[tuple[Trip, Stop]]:
        '''Find all stops from all trips with a stop ID that is contained in `stop_ids`.'''
        all_stops = []
        
        for trip in self.trips:
            stop = trip.find_stop(stop_ids)
            if stop is not None:
                all_stops.append((trip, stop))
                
        return all_stops
    
    def find_next_departure(self, needle_stop: Stop, today: datetime) -> dict:
        '''
        Find the next departure departing from `needle_stop` from all trips in `trips`.
        If available, gathers departure time for both direction `0` and direction `1`.
        
        :returns dict: Dict of 2 entries, `0` and `1`, for each possible direction. Either entry can be None, if the direction does not exist.
            If a departure for that direction exists, populates the dict with a tuple of the trip that contains the stop and the stop itself.
        '''
        
        stops = [(trip, stop) for trip, stop in self.find_stops(needle_stop.stop_ids) if stop.departure_time is not None and stop.departure_time > today]
        
        next_departures = {}
        for trip, stop in stops:
            current = next_departures.get(trip.direction)
            if current is None or stop.departure_time < current[1].departure_time:
                next_departures[trip.direction] = (trip, stop)
              
        return next_departures
    
    def __str__(self):
        stops_string = [str(stop) for stop in self.default_stops]
        return f"Route ID: {self.route_id} | Route Name: {self.route_name} | Stops: [{", ".join(stops_string)}] | {len(self.trips)} Trips"