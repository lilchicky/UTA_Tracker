from datetime import datetime, timezone
from data_handler import GtfsLoadError, GTFSData
from uta_logger import UTALogger
from config import (
    UTA_GTFS_STATIC_URL,
    UTA_TRIP_UPDATE_URL,
    UTA_VEHICLES_URL
)
from util import (
    get_next_departures,
    build_departure_string
)

from stops import Stop
from ui import ui

LOGGER = UTALogger("main", "main").logger

def main():
    try:
        gd = GTFSData.from_url(UTA_GTFS_STATIC_URL)
        
    except GtfsLoadError as e:
        LOGGER.critical("GTFS Data object failed to load.")
        LOGGER.exception(e)
        return
    
    except Exception as e:
        LOGGER.critical("An error has occurred during loading.")
        LOGGER.exception(e)
        return
    
    # Gather all routes
    routes = gd.get_routes()
    routes.sort()
    
    # Gather all static trips for all known routes
    gd.populate_route_trips(routes)
    gd.populate_route_default_stops(routes)
        
    LOGGER.info(f"Attempting to gather live data from [{UTA_TRIP_UPDATE_URL}] and [{UTA_VEHICLES_URL}]")
    for route in routes:
        gd.static_trips(route)
        
    today = datetime.now(timezone.utc).astimezone(gd.agency_tzinfo)
    for route in routes:
        if not "UVX" in route.route_name:
            continue
        for stop in route.default_stops:
            print(stop)
        print(route.find_next_departure(next(stop for stop in route.default_stops if "Orem" in stop.stop_name), today))
        break
    
    LOGGER.info(f"Displaying trips...")
    
    ui(routes)
    
    #print(active)
    
if __name__ == "__main__":
    main()