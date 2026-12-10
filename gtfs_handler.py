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
from datetime import timezone, datetime, timedelta
from transit import Route, Trip, Stop
from config import LOGGER_NAME

class GTFSLoadError(Exception):
    '''Exception to be thrown if GTFSData fails to be created for whatever reason.'''

@dataclass
class GTFSDataHandler:
    '''Dataclass handling retrieval and usage of externally retrieved GTFS data.'''
    _LOGGER = logging.getLogger(LOGGER_NAME)
    
    agency: pd.DataFrame
    stops: pd.DataFrame
    routes: pd.DataFrame
    trips: pd.DataFrame
    stop_times: pd.DataFrame
    calendar: pd.DataFrame
    calendar_dates: pd.DataFrame
    agency_tzinfo: datetime.tzinfo
    
    REQUIRED_FILES: ClassVar[tuple[str]] = (
        "agency.txt",
        "stops.txt",
        "routes.txt",
        "trips.txt",
        "stop_times.txt",
        "calendar.txt",
        "calendar_dates.txt"
    )
            
    @classmethod
    def from_url(cls, url: str) -> GTFSDataHandler:
        '''Builder to initialize a GTFSData object from a static GTFS data URL.'''
        try:
            _gtfs_static = requests.get(url = url)
            _gtfs_static.raise_for_status()
            GTFSDataHandler._LOGGER.info(f"Successfully connected to {url}: Response {_gtfs_static.status_code}")
                    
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
                calendar = pd.read_csv(zip.open("calendar.txt"))
                calendar_dates = pd.read_csv(zip.open("calendar_dates.txt"))
                
                agency_tzinfo = ZoneInfo(agency["agency_timezone"].item())
            
        except zipfile.BadZipFile:
            raise(GTFSLoadError(f"Object [{cls.__name__}] failed to initialize: Data from [{url}] is not a zip file."))
        
        return cls(
            agency = agency,
            stops = stops,
            routes = routes,
            trips = trips,
            stop_times = stop_times,
            calendar = calendar,
            calendar_dates = calendar_dates,
            agency_tzinfo = agency_tzinfo,
        )
        
    @classmethod
    def _do_files_exist(cls, zip: zipfile.ZipFile) -> None:
        '''Check if downloaded zip file contains all necessary files for the program to run.'''
        missing_files = set(cls.REQUIRED_FILES) - set(zip.namelist())
        
        if missing_files:
            missing = ", ".join(sorted(missing_files))
            raise(GTFSLoadError(f"GTFS feed zip file from is missing required {"file" if len(missing_files) == 1 else "files"}: {missing}"))
    
    def _get_all_stops(self, trips: iter[Trip]) -> pd.DataFrame:
        '''
        Retrieve a dataframe of info for all existing stops.
        Merges stops with duplicate stop names, and adds their unique stop_ids to a list connected to that stop name.
        '''
        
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
    
    def _get_active_service_ids(self, date: datetime) -> set[str]:
        '''Get a set of the active service IDs for `date`.'''
        date_int = int(date.strftime("%Y%m%d"))
        weekday = date.strftime("%A").lower()
        
        active = set(
            self.calendar.loc[
                (self.calendar[weekday] == 1) &
                (self.calendar["start_date"] <= date_int) &
                (self.calendar["end_date"] >= date_int),
                "service_id"
            ]
        )
        
        exceptions = self.calendar_dates.loc[self.calendar_dates["date"] == date_int]
        
        for row in exceptions.itertuples(index = False):
            if row.exception_type == 1:
                active.add(row.service_id)
            
            elif row.exception_type == 2:
                active.discard(row.service_id)
                
        return active
        
    def get_routes(self) -> list[Route]:
        '''Return a list of Route objects for all routes found in the static GTFS data.'''
        routes = [Route(int(route.route_id), route.route_long_name) for route in self.routes.itertuples(index = False)]
        
        for route in routes:
            route.route_name = route.route_name
        
        return routes
    
    def populate_route_trips(self, routes: list[Route]):
        '''
        Adds all listed trips in the static GTFS data to the route with a matching route ID, for all routes in `routes`.
        Retrieves only trips with a service ID matching the current date.
        '''
        
        active_services = self._get_active_service_ids(datetime.now(self.agency_tzinfo))
        route_by_id = {route.route_id: route for route in routes}
        
        active_trips = self.trips.loc[self.trips["service_id"].isin(active_services)]
        
        for trip in active_trips.itertuples(index = False):
            route = route_by_id.get(trip.route_id)
            
            if route is not None:
                route.trips.append(
                    Trip(
                        trip.trip_id,
                        route.route_id,
                        trip.direction_id,
                        trip.trip_headsign
                    )
                )
                
    def populate_route_default_stops(self, routes: list[Route]):
        '''Populate all unique stops ("default" stops) for each route in `routes`.'''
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
        '''
        For every trip in `route`, add a new `Stop` object for all stops listed under that trip's trip ID.
        Pulls stops attached to a trip ID from the static GTFS data, not live data.
        '''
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
            
            arrival = self.parse_service_time(row.arrival_time, today)
            departure = self.parse_service_time(row.departure_time, today)
            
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
    
    def active_trips(self, route: Route, live_updates: dict):
        '''
        For every trip in `route`, add a new `Stop` object for all stops listed under that trip's trip ID.
        Attempts to pull data from the live protobuf feed, throws `GTFSLoadError` if unsuccessful.
        '''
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
        all_stops = all_stops.sort_values(["trip_id", "departure_time", "stop_sequence"])
        
        for row in all_stops.itertuples(index = False):
            trip = trips[row.trip_id]
            
            live = live_updates.get((row.trip_id, row.stop_sequence))
            
            arrival = self.parse_service_time(row.arrival_time, today)
            departure = self.parse_service_time(row.departure_time, today)
            
            if live is not None:
                live_arrival, live_departure = live
                
                if live_arrival is not None:
                    arrival = live_arrival
                    
                if live_departure is not None:
                    departure = live_departure
                    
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
            
    def get_live_updates(self, trip_update_url: str) -> dict:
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
        # vehicle_feed = get_protobuf_data(trip_vehicle_url)

        live_updates = {}
        
        for entity in update_feed.entity:
            if not entity.HasField("trip_update"):
                continue
            
            trip_id = int(entity.trip_update.trip.trip_id)
            
            for update in entity.trip_update.stop_time_update:
                arrival = (
                    datetime.fromtimestamp(update.arrival.time, self.agency_tzinfo) 
                    if update.HasField("arrival") and update.arrival.HasField("time") else None
                )
                
                departure = (
                    datetime.fromtimestamp(update.departure.time, self.agency_tzinfo) 
                    if update.HasField("departure") and update.departure.HasField("time") else None
                )
                
                live_updates[(trip_id, update.stop_sequence)] = (arrival, departure)
        
        return live_updates
    
    @staticmethod
    def parse_service_time(stop_time: str, today: datetime) -> datetime:
        '''
        Normalize a service time (which can be hours over 24 for times after midnight on each "service day") to be
        a datetime formatted in the UTC format.

        :param str stop_time: The time, as a string, to be translated (i.e. 25:01:36 becomes 1:01:36AM the next day)
        :param datetime today: Todays date

        :returns datetime: The adjusted time in the datetime UTC format
        '''
        if pd.isna(stop_time):
            return pd.NaT

        h, m, s = map(int, stop_time.split(":"))

        adjusted_date = datetime(
            today.year,
            today.month,
            today.day,
            h % 24,
            m,
            s,
            tzinfo = today.tzinfo
        )

        return adjusted_date + timedelta(days = h // 24)