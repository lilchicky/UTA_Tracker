from datetime import datetime, timezone
from gtfs_data import GtfsLoadError, GTFSData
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
    
    today = datetime.now(timezone.utc).astimezone(gd.agency_tzinfo)
    
    # Gather all routes
    routes = gd.all_routes()
    routes.sort()
    
    # Gather all static trips for all known routes
    trips = gd.all_trips(routes)
    
    # Fill in unique stops for all known routes based on known trips
    for route in routes:
        route.stops = gd.stops_for_route(route.route_id, trips)
        
    LOGGER.info(f"Attempting to gather live data from [{UTA_TRIP_UPDATE_URL}] and [{UTA_VEHICLES_URL}]")
    try:
        active = gd.active_trips(trips, UTA_TRIP_UPDATE_URL, UTA_VEHICLES_URL)
    
    except GtfsLoadError as e:
        LOGGER.exception(e)
        return
    
    print(active)
    
if __name__ == "__main__":
    main()