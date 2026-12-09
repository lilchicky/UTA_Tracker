import sys
from PyQt6.QtWidgets import QApplication

from uta_logger import UTALogger
from ui import UTAUI
from controller import Controller

LOGGER = UTALogger("main", "main").logger

def main():
    app = QApplication(sys.argv)
    
    controller = Controller()
    
    window = UTAUI(controller)
    window.show()
    
    sys.exit(app.exec())
    
if __name__ == "__main__":
    main()