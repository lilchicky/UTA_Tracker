import sys
from PyQt6.QtWidgets import QApplication

from uta_logger import UTALogger
from ui import UTATrackerUI
from controller import Controller
from config import LOGGER_NAME, LOG_FILE_BASE

def main():
    LOGGER = UTALogger(LOGGER_NAME, LOG_FILE_BASE).logger
    LOGGER.info("Starting UTA Tracker")
    
    app = QApplication(sys.argv)
    
    controller = Controller()
    
    window = UTATrackerUI(controller)
    window.show()
    
    controller.refresh_succeeded.connect(lambda: LOGGER.info("Successfully loaded %d routes.", len(controller.routes)))
    controller.refresh_failed.connect(lambda err: LOGGER.error("Failed to load GTFS data: %s", err))
    
    LOGGER.info("Retrieving GTFS data...")
    controller.refresh()
    
    sys.exit(app.exec())
    
if __name__ == "__main__":
    main()