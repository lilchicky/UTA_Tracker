import logging

from dataclasses import dataclass
from datetime import datetime, timezone
from PyQt6.QtCore import QObject, pyqtSignal, QThread, pyqtSlot
from data_handler import GTFSData
from enum import Enum, auto

from config import UTA_GTFS_STATIC_URL, LOGGER_NAME
from routes import Route

class DataSource(Enum):
    STATIC = auto()
    LIVE = auto()
    
@dataclass(frozen = True)
class RefreshResponse():
    gd: GTFSData
    routes: list[Route]
    source: DataSource
    
class RefreshWorker(QObject):
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)
    
    LOGGER = logging.getLogger(LOGGER_NAME)
    
    @pyqtSlot()
    def run(self):
        try:
            gd = GTFSData.from_url(UTA_GTFS_STATIC_URL)
            
            routes = gd.get_routes()
            routes.sort(key = lambda x: x.route_name)
            
            gd.populate_route_trips(routes)
            gd.populate_route_default_stops(routes)
            
            self.succeeded.emit(RefreshResponse(gd, routes, self._get_live_trips(gd, routes)))
            
        except Exception as e:
            self.LOGGER.exception("Failed to refresh/build GTFS data.")
            self.failed.emit(str(e))
            
    def _get_live_trips(self, gd: GTFSData, routes: list[Route]) -> DataSource:
        for route in routes:
            gd.static_trips(route)
        return DataSource.STATIC

class Controller(QObject):

    LOGGER = logging.getLogger(LOGGER_NAME)

    data_source = pyqtSignal(DataSource)

    refresh_started = pyqtSignal()
    refresh_failed = pyqtSignal(str)
    refresh_succeeded = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.gd: GTFSData | None = None
        self.routes: list[Route] = []

        self.thread: QThread | None = None
        self.worker: RefreshWorker | None = None

        self._pending_result: RefreshResponse | None = None
        self._pending_error: str | None = None

    def refresh(self):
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

        self.thread.start()

    def _store_refresh_result(self, response: RefreshResponse):
        self._pending_result = response

    def _store_refresh_error(self, error):
        self._pending_error = error

    def _on_thread_finished(self):
        thread = self.thread

        if self._pending_result is not None:
            self.gd = self._pending_result.gd
            self.routes = self._pending_result.routes
            self.data_source.emit(self._pending_result.source)
            self.refresh_succeeded.emit()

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
        if self.gd is None:
            return None
        return self.gd.agency_tzinfo

    @property
    def today(self) -> datetime | None:
        if self.tz is None:
            return None
        return datetime.now(timezone.utc).astimezone(self.tz)
        
        