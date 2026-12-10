from dataclasses import dataclass, field
from datetime import datetime

from util import format_name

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
    