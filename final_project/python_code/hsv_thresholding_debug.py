import mpeg_server
from queue import Queue
import threading
import numpy as np
import cv2

# Green
lower_green = np.array([35, 50, 40])
upper_green = np.array([85, 255, 255])

lower_red1 = np.array([0, 80, 40])
upper_red1 = np.array([10, 255, 255])

lower_red2 = np.array([170, 80, 40])
upper_red2 = np.array([179, 255, 255])

if __name__ == "__main__":
    cap = cv2.VideoCapture(0)
    frame_queue = Queue()
    web_server_thread = threading.Thread(target=mpeg_server.web_server,
                                        args=(frame_queue, 8080))
    web_server_thread.start()

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        green_mask = cv2.inRange(
            hsv, lower_green, upper_green
        )

        red_mask = (
            cv2.inRange(hsv, lower_red1, upper_red1)
            | cv2.inRange(hsv, lower_red2, upper_red2)
        )

        if frame_queue.qsize() == 0:
            frame_queue.put(red_mask)
