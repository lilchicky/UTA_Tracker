import logging
import datetime

# URLs for GTFS static data and protobuf feed
UTA_GTFS_STATIC_URL = "https://gtfsfeed.rideuta.com/GTFS_RT.zip"
UTA_TRIP_UPDATE_URL = "https://apps.rideuta.com/tms/gtfs/TripUpdate"
UTA_VEHICLES_URL = "https://apps.rideuta.com/tms/gtfs/Vehicle"

# Route/Stop name formatting config. Acronyms will remain all caps, Translate (dict) will replace
# an instance of key (lowercased) with value, and trim will remove the listed values from the
# beginning/end of a string.
ACRONYMS = [
    "uvx",
    "mvx",
    "uvu",
    "byu",
    "wsu",
    "atc",
    "brt",
    "bdo",
    "ogx",
    "slc"
]
TRANSLATE = {
    "stn": "Station",
    "mtn": "Mountain",
    "spr": "Springs",
    "sf": "Spanish Fork",
    "spvl": "Springville",
    "spfk": "Spanish Fork",
    "snwbrd": "Snowbird",
    "pnr": "P+R",
    "clfd": "Clearfield",
    "ft": "Fort",
    "sol": "Solitude",
    "hwy": "Highway",
    "pkwy": "Parkway",
    "jct": "Junction",
    "nb": "Northbound",
    "eb": "Eastbound",
    "sb": "Southbound",
    "wb": "Westbound"
}
TRIM_START = [
    "to"
]
TRIM_END = []

# Logger config
LOGGER_NAME = "uta_tracker"
LOGGING_LEVEL = logging.DEBUG
WRITE_LOGS_TO_FILE = True
LOG_FOLDER = "logs"
LOG_FILE_PREFIX = f"{datetime.datetime.now():%Y-%m-%d_%H%M%S}"
LOG_FILE_BASE = "uta-tracker"
LOG_FILE_SUFFIX = ""
MAX_SAVED_LOGS = 5