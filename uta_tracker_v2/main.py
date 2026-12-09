import sys
from PyQt6.QtWidgets import QApplication

from uta_logger import UTALogger
from ui import UTATrackerUI
from controller import Controller
from config import LOGGER_NAME, LOG_FILE_BASE

def main():
    logger = UTALogger(LOGGER_NAME, LOG_FILE_BASE).logger
    logger.info("Starting UTA Tracker")
    
    app = QApplication(sys.argv)
    
    controller = Controller()
    
    window = UTATrackerUI(controller)
    window.show()
    
    controller.refresh()
    
    sys.exit(app.exec())
    
if __name__ == "__main__":
    main()