import requests
import zipfile
import io
import pandas as pd
import datetime
import logging

from google.transit import gtfs_realtime_pb2
from typing import ClassVar
from dataclasses import dataclass
from zoneinfo import ZoneInfo
from datetime import timezone, datetime
from util import parse_service_time
from routes import Route, Trip
from stops import Stop
from config import LOGGER_NAME

class GTFSLoadError(Exception):
    '''Exception to be thrown if GTFSData fails to be created for whatever reason.'''

@dataclass
class GTFSData:
    _LOGGER = LOGGER = logging.getLogger(LOGGER_NAME)
    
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
            raise(GTFSLoadError(f"Failed to connect to {url}: Response {_gtfs_static.status_code}"))
        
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
            raise(GTFSLoadError(f"Object [{cls.__name__}] failed to initialize: Data from [{url}] is not a zip file."))
        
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
            raise(GTFSLoadError(f"GTFS feed zip file from is missing required {"file" if len(missing_files) == 1 else "files"}: {missing}"))
    
    def _get_all_stops(self, trips: iter[Trip]) -> pd.DataFrame:
        '''Retrieve a dataframe of info for all existing stops.'''
        stops_by_trip = self.stop_times.loc[
            self.stop_times.trip_id.isin(trips),
            ["trip_id", "stop_id", "stop_sequence", "arrival_time", "departure_time"]
        ]
        
        all_stops = self.stops.loc[
            self.stops.stop_id.isin(stops_by_trip.stop_id),
            ["stop_id", "stop_name"]
        ]
        
        unique_stops = stops_by_trip.merge(all_stops, on = "stop_id", how = "left")
        
        unique_stops = (
            unique_stops.groupby("stop_name", as_index = False)
            .agg(
                stop_ids = ("stop_id", lambda id: list(dict.fromkeys(id))),
                entries = (
                    "stop_id",
                    lambda _: [
                        {
                            "trip_id": row.trip_id,
                            "stop_id": row.stop_id,
                            "stop_sequence": row.stop_sequence,
                            "arrival_time": row.arrival_time,
                            "departure_time": row.departure_time
                        }
                        for row in unique_stops.loc[_.index].itertuples(index = False)
                    ]
                )
            )
        )
        
        return unique_stops
        
    def get_routes(self) -> list[Route]:
        '''Return a list of Route objects for all routes found in the static GTFS data.'''
        return [Route(int(route.route_id), route.route_long_name) for route in self.routes.itertuples(index = False)]
    
    def populate_route_trips(self, routes: list[Route]):
        '''Returns a list of all listed trips in the static GTFS data.'''
        route_by_id = {route.route_id: route for route in routes}
        
        for trip in self.trips.itertuples(index = False):
            route = route_by_id.get(trip.route_id)
            
            if route is not None:
                route.trips.append(Trip(trip.trip_id, route.route_id, trip.direction_id, trip.trip_headsign))
                
    def populate_route_default_stops(self, routes: list[Route]):
        for route in routes:
            trips = set([trip.trip_id for trip in route.trips if trip.route_id == route.route_id])
            if not trips:
                continue
            
            unique_stops = self._get_all_stops(trips)
            
            for stop in unique_stops.itertuples(index = False):
                route.default_stops.append(
                    Stop(
                        stop.entries[0]["stop_sequence"],
                        stop.stop_name,
                        route.route_id,
                        stop.stop_ids
                    )
                )
                
            route.default_stops.sort(key = lambda x: x.stop_name)
                
    def static_trips(self, route: Route):
        today = datetime.now(timezone.utc).astimezone(self.agency_tzinfo)
        
        trips = {trip.trip_id: trip for trip in route.trips}
        trip_ids = set(trips)
        
        all_stops = self.stop_times.loc[
            self.stop_times["trip_id"].isin(trip_ids),
            ["trip_id", "stop_id", "stop_sequence", "arrival_time", "departure_time"]
        ].merge(
            self.stops[["stop_id", "stop_name"]],
            on = "stop_id",
            how = "left"
        )
        all_stops = all_stops.sort_values(["trip_id", "stop_sequence"])
        
        for row in all_stops.itertuples(index = False):
            trip = trips[row.trip_id]
            
            arrival = parse_service_time(row.arrival_time, today)
            departure = parse_service_time(row.departure_time, today)
            
            trip.stops.append(
                Stop(
                    row.stop_sequence,
                    row.stop_name,
                    route.route_id,
                    [row.stop_id],
                    arrival,
                    departure
                )
            )
    
    def active_trips(self, trips: list[Trip], trip_update_url: str, vehicles_url: str) -> list:
        '''Retrieve data about all currently active trips, such as stop arrival/end time.'''
        if not trips:
            return []
        
        def get_protobuf_data(url: str) -> gtfs_realtime_pb2.FeedEntity:
            try:
                pb = requests.get(url = url, timeout = 80)
                pb.raise_for_status()
                
            except requests.HTTPError as e:
                raise(GTFSLoadError(f"Failed to retrieve protobuf data from [{url}]: Response {pb.status_code}"))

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
            
        # updated_vehicles = pd.DataFrame(vehicle_data, columns = ["trip_id"])
        # updated_trips = updated_trips[updated_trips.trip_id.isin(updated_vehicles.trip_id.unique())]
        # return updated_vehicles
        return trips
    
    def get_current(self, static_gtfs: pd.DataFrame, trip_update_url: str, vehicles_url: str) -> pd.DataFrame:
        
        if static_gtfs.empty:
            return static_gtfs
    
        def get_protobuf_data(url: str) -> gtfs_realtime_pb2.FeedEntity:
            try:
                pb = requests.get(url = url)
                pb.raise_for_status()
                
            except requests.HTTPError as e:
                raise(GTFSLoadError(f"Failed to retrieve protobuf data from [{url}]: Response {pb.status_code}"))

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