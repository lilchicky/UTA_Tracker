from dataclasses import dataclass

@dataclass(order = True)
class Stop():
    stop_sequence: int
    stop_id: int
    stop_name: str
    route_id: int
    
    def __str__(self):
        return f"Route ID: {self.route_id} | Stop ID: {self.stop_id} | Stop Name: {self.stop_name}"
    