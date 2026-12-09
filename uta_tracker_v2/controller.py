from datetime import datetime, timezone
from PyQt6.QtCore import QObject, pyqtSignal
from data_handler import GTFSData, GTFSLoadError
from routes import Route
from enum import Enum, auto

from config import UTA_GTFS_STATIC_URL
from uta_logger import UTALogger

class DataSource(Enum):
    STATIC = auto()
    LIVE = auto()

class Controller(QObject):
    
    LOGGER = UTALogger("controller", "controller").logger
    
    data_source = pyqtSignal(DataSource)
    
    refresh_started = pyqtSignal()
    refresh_failed = pyqtSignal(str)
    refresh_finished = pyqtSignal()
    
    def __init__(self, parent = None):
        super().__init__(parent)
        
        self.gd: GTFSData | None = None
        self.routes: list[Route] = []
        
        self.refresh()
        
    def refresh(self):
        self.refresh_started.emit()
        try:
            self._refresh_static_data()
            self._build_routes()
            self._get_live_trips()
                    
        except Exception as e:
            self.refresh_failed.emit(str(e))
            return
        
        self.refresh_finished.emit()
        
    def _refresh_static_data(self):
        try:
            new_static_data = GTFSData.from_url(UTA_GTFS_STATIC_URL)

        except GTFSLoadError as e:
            self.LOGGER.critical("GTFS Data object failed to load.")
            self.LOGGER.exception(e)
            raise

        except Exception as e:
            self.LOGGER.critical("An error has occurred during loading.")
            self.LOGGER.exception(e)
            raise
        
        self.gd = new_static_data
        
    def _get_live_trips(self):
        for route in self.routes:
            self.gd.static_trips(route)
        self.data_source.emit(DataSource.STATIC)
        
    def _build_routes(self):
        if self.gd is None:
            raise RuntimeError("GTFS object has not been initalized.")
        
        self.routes = self.gd.get_routes()
        self.routes.sort(key = lambda x: x.route_name)
    
        self.gd.populate_route_trips(self.routes)
        self.gd.populate_route_default_stops(self.routes)
        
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
        
        