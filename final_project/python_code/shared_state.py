import threading
from enum import Enum

latest_frame = None
latest_frame_lock = threading.Lock()

class ObjectDetected(Enum):
    RED = 1
    GREEN = 2
