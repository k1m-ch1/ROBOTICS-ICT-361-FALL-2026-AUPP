import mpeg_server
from queue import Queue
import threading
import numpy as np
import cv2
from ultralytics import YOLO

# we say that if for example, the box detected by YOLO get fed into an HSV thresholder, and 0.7 of it is masked, then we consider that to be a red box
HSV_MASKED_PROPORTION = 0.7

# Green
lower_green = np.array([35, 50, 40])
upper_green = np.array([85, 255, 255])

lower_red1 = np.array([0, 80, 40])
upper_red1 = np.array([10, 255, 255])

lower_red2 = np.array([170, 80, 40])
upper_red2 = np.array([179, 255, 255])

MODEL_PATH = "../../yolo_model/weights/best.onnx"
CAM_INDEX  = 0
IMG_SIZE   = 320
CONF       = 0.5

model = YOLO(MODEL_PATH)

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

        results = model.predict(frame, imgsz=IMG_SIZE, conf=CONF, verbose=False)

        boxes = results[0].boxes
        plotted_frame = frame

        xyxy = boxes.xyxy.cpu().numpy()  # [x1, y1, x2, y2] format
        confidences = boxes.conf.cpu().numpy()  # Confidence scores
        class_ids = boxes.cls.cpu().numpy().astype(int)  # Class indices

        # Loop through each detected object
        for box, conf, cls_id in zip(xyxy, confidences, class_ids):
            # we only care about "greenbox", "redbox"
            class_name = results[0].names[cls_id]  # Map ID to human-readable name
            x1, y1, x2, y2 = box.astype(int)
            if class_name == "greenbox" and (green_mask[y1:y2, x1:x2].mean()/255 > HSV_MASKED_PROPORTION):
                plotted_frame = results[0].plot()
                print(
                    f"Detected {class_name} ({conf:.2f}) at [{x1:.1f}, {y1:.1f}, {x2:.1f},"
                    f" {y2:.1f}]"
                )
            elif class_name == "redbox" and (red_mask[y1:y2, x1:x2].mean()/255 > HSV_MASKED_PROPORTION):
                plotted_frame = results[0].plot()
                print(
                    f"Detected {class_name} ({conf:.2f}) at [{x1:.1f}, {y1:.1f}, {x2:.1f},"
                    f" {y2:.1f}]"
                )

        if frame_queue.qsize() == 0:
            frame_queue.put(plotted_frame)
