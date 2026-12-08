import requests
import zipfile
import io
import pandas as pd
import datetime

from google.transit import gtfs_realtime_pb2
from typing import ClassVar
from dataclasses import dataclass
from uta_logger import UTALogger
from zoneinfo import ZoneInfo
from datetime import timezone, datetime
from util import parse_service_time
from MMM_uvx_schedule.uta_tracker_v2.routes import Route, Trip
from MMM_uvx_schedule.uta_tracker_v2.stops import Stop

class GtfsLoadError(Exception):
    '''Exception to be thrown if GTFSData fails to be created for whatever reason.'''

@dataclass
class GTFSData:
    _LOGGER = UTALogger("gtfs_data", "gtfs_data_handler").logger
    
    agency: pd.DataFrame
    stops: pd.DataFrame
    routes: pd.DataFrame
    trips: pd.DataFrame
    stop_times: pd.DataFrame
    agency_tzinfo: datetime.tzinfo
    
    REQUIRED_FILES: ClassVar[tuple[str]] = (
        "agency.txt",
        "stops.txt",
        "routes.txt",
        "trips.txt",
        "stop_times.txt"
    )
            
    @classmethod
    def from_url(cls, url: str) -> GTFSData:
        '''Builder to initialize a GTFSData object from a static GTFS data URL.'''
        try:
            _gtfs_static = requests.get(url = url)
            _gtfs_static.raise_for_status()
            GTFSData._LOGGER.info(f"Successfully connected to {url}: Response {_gtfs_static.status_code}")
                    
        except requests.exceptions.HTTPError as e:
            raise(GtfsLoadError(f"Failed to connect to {url}: Response {_gtfs_static.status_code}"))
        
        try:
            with zipfile.ZipFile(io.BytesIO(_gtfs_static.content)) as zip:
                cls._do_files_exist(zip)
                
                agency = pd.read_csv(zip.open("agency.txt"))
                stops = pd.read_csv(zip.open("stops.txt"))
                routes = pd.read_csv(zip.open("routes.txt"))
                trips = pd.read_csv(zip.open("trips.txt"))
                stop_times = pd.read_csv(zip.open("stop_times.txt"))
                
                agency_tzinfo = ZoneInfo(agency["agency_timezone"].item())
            
        except zipfile.BadZipFile:
            raise(GtfsLoadError(f"Object [{cls.__name__}] failed to initialize: Data from [{url}] is not a zip file."))
        
        return cls(
            agency = agency,
            stops = stops,
            routes = routes,
            trips = trips,
            stop_times = stop_times,
            agency_tzinfo = agency_tzinfo
        )
        
    @classmethod
    def _do_files_exist(cls, zip: zipfile.ZipFile) -> None:
        '''Check if downloaded zip file contains all necessary files for the program to run.'''
        missing_files = set(cls.REQUIRED_FILES) - set(zip.namelist())
        
        if missing_files:
            missing = ", ".join(sorted(missing_files))
            raise(GtfsLoadError(f"GTFS feed zip file from is missing required {"file" if len(missing_files) == 1 else "files"}: {missing}"))
        
    def stops_for_route(self, route_id: int, trips: list[Trip]) -> list[Stop]:
        '''Retrieve all unique stops for a given route ID, pulled from a list of the current trips.'''
        trips = set([trip.trip_id for trip in trips if trip.route.route_id == route_id])
        if not trips:
            return []
        
        stops = []
        
        stops_by_trip = self.stop_times.loc[
            self.stop_times.trip_id.isin(trips),
            ["trip_id", "stop_id", "stop_sequence"]
        ]
        
        all_stops = self.stops.loc[
            self.stops.stop_id.isin(stops_by_trip.stop_id),
            ["stop_id", "stop_name"]
        ]
        
        unique_stops = stops_by_trip.merge(all_stops, on = "stop_id", how = "left")
        unique_stops = unique_stops.drop_duplicates(subset = ["stop_id"])
        
        for stop in unique_stops.itertuples(index = False):
            stops.append(Stop(stop.stop_sequence, stop.stop_id, stop.stop_name, route_id))
        
        stops.sort()
        return stops
        
    def all_routes(self) -> list[Route]:
        '''Return a list of Route objects for all routes found in the static GTFS data.'''
        return [Route(int(route.route_id), route.route_long_name) for route in self.routes.itertuples(index = False)]
    
    def all_trips(self, routes: list[Route]) -> list[Trip]:
        '''Returns a list of all listed trips in the static GTFS data.'''
        at = []
        route_by_id = {route.route_id: route for route in routes}
        
        for trip in self.trips.itertuples(index = False):
            route = route_by_id.get(trip.route_id)
            
            if route is not None:
                at.append(Trip(trip.trip_id, route, trip.direction_id, trip.trip_headsign))
                
        return at
    
    def active_trips(self, trips: list, trip_update_url: str, vehicles_url: str) -> list:
        '''Retrieve data about all currently active trips, such as stop arrival/end time.'''
        if not trips:
            return []
        
        def get_protobuf_data(url: str) -> gtfs_realtime_pb2.FeedEntity:
            try:
                pb = requests.get(url = url, timeout = 40)
                pb.raise_for_status()
                
            except requests.HTTPError as e:
                raise(GtfsLoadError(f"Failed to retrieve protobuf data from [{url}]: Response {pb.status_code}"))

            feed = gtfs_realtime_pb2.FeedMessage()
            feed.ParseFromString(pb.content)

            return feed

        update_feed = get_protobuf_data(trip_update_url)
        vehicle_feed = get_protobuf_data(vehicles_url)

        update_data = []
        vehicle_data = []
        
        for entity in update_feed.entity:
            if not entity.HasField("trip_update"):
                continue
            
            for update in entity.trip_update.stop_time_update:
                update_data.append({
                    "trip_id": int(entity.trip_update.trip.trip_id), 
                    "stop_sequence": int(update.stop_sequence), 
                    "new_arrival_time": datetime.fromtimestamp(update.arrival.time, self.agency_tzinfo), 
                    "new_departure_time": datetime.fromtimestamp(update.departure.time, self.agency_tzinfo)
                })

        for entity in vehicle_feed.entity:
            if not entity.HasField("vehicle"):
                continue

            vehicle_data.append({"trip_id": entity.vehicle.trip.trip_id})
            
        updated_trips = pd.DataFrame(update_data, columns = ["trip_id", "stop_sequence", "new_arrival_time", "new_departure_time"])
        updated_vehicles = pd.DataFrame(vehicle_data, columns = ["trip_id"])
        return updated_trips
        updated_trips = updated_trips[updated_trips.trip_id.isin(updated_vehicles.trip_id.unique())]
        
        return updated_vehicles
    
    def get_current(self, static_gtfs: pd.DataFrame, trip_update_url: str, vehicles_url: str) -> pd.DataFrame:
        
        if static_gtfs.empty:
            return static_gtfs
    
        def get_protobuf_data(url: str) -> gtfs_realtime_pb2.FeedEntity:
            try:
                pb = requests.get(url = url)
                pb.raise_for_status()
                
            except requests.HTTPError as e:
                raise(GtfsLoadError(f"Failed to retrieve protobuf data from [{url}]: Response {pb.status_code}"))

            feed = gtfs_realtime_pb2.FeedMessage()
            feed.ParseFromString(pb.content)

            return feed

        update_feed = get_protobuf_data(trip_update_url)
        vehicle_feed = get_protobuf_data(vehicles_url)

        update_data = []
        vehicle_data = []

        for entity in update_feed.entity:
            if not entity.HasField("trip_update"):
                continue
            
            for update in entity.trip_update.stop_time_update:
                update_data.append({
                    "trip_id": int(entity.trip_update.trip.trip_id), 
                    "stop_sequence": int(update.stop_sequence), 
                    "new_arrival_time": datetime.fromtimestamp(update.arrival.time, self.agency_tzinfo), 
                    "new_departure_time": datetime.fromtimestamp(update.departure.time, self.agency_tzinfo)
                })

        for entity in vehicle_feed.entity:
            if not entity.HasField("vehicle"):
                continue

            vehicle_data.append({"trip_id": entity.vehicle.trip.trip_id})

        updated_trips = pd.DataFrame(update_data, columns = ["trip_id", "stop_sequence", "new_arrival_time", "new_departure_time"])
        updated_vehicles = pd.DataFrame(vehicle_data, columns = ["trip_id"])

        updated_trips = updated_trips[updated_trips.trip_id.isin(updated_vehicles.trip_id.unique())]

        all_trips = pd.merge(
            static_gtfs,
            updated_trips,
            on = ["trip_id", "stop_sequence"],
            how = "left"
        )

        return all_trips