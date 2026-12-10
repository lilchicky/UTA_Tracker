import logging

from dataclasses import dataclass
from datetime import datetime, timezone
from PyQt6.QtCore import QObject, pyqtSignal, QThread, pyqtSlot
from gtfs_handler import GTFSDataHandler, GTFSLoadError
from enum import Enum, auto

from config import (
    UTA_GTFS_STATIC_URL, 
    UTA_TRIP_UPDATE_URL,
    UTA_VEHICLES_URL,
    LOGGER_NAME
)
from transit import Route

class DataSource(Enum):
    '''Whether stop data was populated with live or static data, depending on if protobuf data could be read/recieved.'''
    STATIC = auto()
    LIVE = auto()
    
@dataclass(frozen = True)
class RefreshResponse():
    '''Holds data sent by a successful refresh.'''
    gd: GTFSDataHandler
    routes: list[Route]
    source: DataSource
    
class RefreshWorker(QObject):
    '''
    Asynchronously reload the GTFSData object and the existing routes.
    Emits a successful/failed response via PyQt. Successful execution sends a
    RefreshResponse payload with the new GTFSData object, new routes, and the source of stop data.
    '''
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)
    status = pyqtSignal(str)
    
    LOGGER = logging.getLogger(LOGGER_NAME)
    
    def _report_status(self, status: str):
        self.status.emit(status)
        self.LOGGER.info(status)
    
    @pyqtSlot()
    def run(self):
        try:
            self._report_status("Retrieving GTFS data...")
            gd = GTFSDataHandler.from_url(UTA_GTFS_STATIC_URL)
            
            self._report_status("Building routes...")
            routes = gd.get_routes()
            routes.sort(key = lambda x: x.route_name)
            
            self._report_status("Populating route data...")
            gd.populate_route_trips(routes)
            gd.populate_route_default_stops(routes)
            
            self.succeeded.emit(RefreshResponse(gd, routes, self._get_live_trips(gd, routes)))
            
        except Exception as e:
            self.LOGGER.exception("Failed to refresh/build GTFS data.")
            self.failed.emit(f"{e.__class__.__name__}: {str(e)}")
            
    def _get_live_trips(self, gd: GTFSDataHandler, routes: list[Route]) -> DataSource:
        '''
        Fill all trips with stops populated with arrival/departure times.
        Attempts to retrieve live protobuf data, but if that fails then static data
        is used instead.
        '''
        
        self._report_status("Populating stop arrival and departure times...")
        try:
            updates = gd.get_live_updates(UTA_TRIP_UPDATE_URL)
            for route in routes:
                gd.active_trips(route, updates)
            return DataSource.LIVE
                
        except GTFSLoadError as e:
            self._report_status(f"Failed retrieving live trip data, populating with static data: {str(e)}")
        
        for route in routes:
            gd.static_trips(route)
                
        return DataSource.STATIC

class Controller(QObject):
    '''
    Controller passed to the UI that handles logic that should not be held within the UI. 
    Handles refreshing data, and listens for a successful/failed response from RefreshWorker.
    '''
    
    LOGGER = logging.getLogger(LOGGER_NAME)

    refresh_started = pyqtSignal()
    refresh_failed = pyqtSignal(str)
    refresh_succeeded = pyqtSignal(DataSource)
    refresh_status = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.gd: GTFSDataHandler | None = None
        self.routes: list[Route] = []

        self.thread: QThread | None = None
        self.worker: RefreshWorker | None = None

        self._pending_result: RefreshResponse | None = None
        self._pending_error: str | None = None

    def refresh(self):
        '''
        Create a RefreshWorker to begin a threaded refresh of GTFS/route data, then populate relevant information based on
        the response recieved from the worker.
        '''
        if self.thread is not None:
            return

        self.refresh_started.emit()

        self._pending_result = None
        self._pending_error = None

        self.thread = QThread()
        self.worker = RefreshWorker()

        self.worker.moveToThread(self.thread)

        self.thread.started.connect(self.worker.run)

        self.worker.succeeded.connect(self._store_refresh_result)
        self.worker.failed.connect(self._store_refresh_error)

        self.worker.succeeded.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)

        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self._on_thread_finished)
        
        self.worker.status.connect(self._on_worker_status)

        self.thread.start()
        
    def _on_worker_status(self, status: str):
        '''Regularly emit status changes from the thread as they occur.'''
        self.refresh_status.emit(status)

    def _store_refresh_result(self, response: RefreshResponse):
        '''Store the response data recieved from RefreshWorker until the current thread is flagged as finished.'''
        self._pending_result = response

    def _store_refresh_error(self, error: str):
        '''Store the error response recieved from a failed RefreshWorker until the current thread is flagged as finished.'''
        self._pending_error = error

    def _on_thread_finished(self):
        '''Handle stored responses/results from the RefreshWorker once the current thread has finished running.'''
        thread = self.thread

        if self._pending_result is not None:
            self.gd = self._pending_result.gd
            self.routes = self._pending_result.routes
            self.refresh_succeeded.emit(self._pending_result.source)

        elif self._pending_error is not None:
            self.LOGGER.error("Refresh failed: %s", self._pending_error)
            self.refresh_failed.emit(self._pending_error)

        else:
            self.refresh_failed.emit("Refresh finished, but did not emit a response.")

        self._pending_result = None
        self._pending_error = None

        self.worker = None
        self.thread = None

        if thread is not None:
            thread.deleteLater()

    @property
    def tz(self) -> datetime.tzinfo | None:
        '''Retrieve timezone retrieved from GTFS data. If no GTFSData object exists, instead return None.'''
        if self.gd is None:
            return None
        return self.gd.agency_tzinfo

    @property
    def today(self) -> datetime | None:
        '''Get today's date, return None if no GTFSData object exists.'''
        if self.tz is None:
            return None
        return datetime.now(timezone.utc).astimezone(self.tz)
        
        