import logging
import datetime

# ---------- URLs for GTFS static data and protobuf feed ----------
UTA_GTFS_STATIC_URL = "https://gtfsfeed.rideuta.com/GTFS_RT.zip"
UTA_TRIP_UPDATE_URL = "https://apps.rideuta.com/tms/gtfs/TripUpdate"
UTA_VEHICLES_URL = "https://apps.rideuta.com/tms/gtfs/Vehicle"

# ---------- Route/Stop name formatting config ----------

# Strings in ACRONYMS, when found in a route/stop string, will be formatted to all lowercase.
# Comparison is done in lowercase, so elements in this list should be lowercase.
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

# A list of "translations" for some words into other words. 
# - The key describes the word in the original string to be replaced. Comparisons are done in lowercase, 
#   so each key should be in lowercase.
# - The value associated with each key is what that key will be translated into. Case is preserved in this
#   translation. For example, given the below config: 
#       TRANSLATE = {
#           "stn": "Station"
#       }
#   all instances of "stn" in the formatted string will be replaced with "Station".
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

# Words in these lists will be removed from the beginning/ending (respectively) of the formatted string.
# A single word can be removed from the start and end, words will not chain off each other.
TRIM_START = [
    "to"
]
TRIM_END = []

# ---------- Logger config ----------
LOGGER_NAME = "uta_tracker"
LOGGING_LEVEL = logging.DEBUG
WRITE_LOGS_TO_FILE = True
LOG_FOLDER = "logs"
LOG_FILE_PREFIX = f"{datetime.datetime.now():%Y-%m-%d_%H%M%S}"
LOG_FILE_BASE = "uta-tracker"
LOG_FILE_SUFFIX = ""
MAX_SAVED_LOGS = 5