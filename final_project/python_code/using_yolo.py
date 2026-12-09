import os, time, cv2
from threading import Thread, Lock
from ultralytics import YOLO
import mpeg_server
import threading
from queue import Queue
from serial import Serial
import cobs

MODEL_PATH = "../../yolo_model/weights/best.onnx"

CAM_INDEX  = 0
IMG_SIZE   = 320
CONF       = 0.3

IMAGE_WIDTH = 640
IMAGE_HEIGHT = 480

MAIN_MPEG_SERVER_PORT = 8080
RAW_MPEG_SERVER_PORT = 8000

model = YOLO(MODEL_PATH)

if __name__ == "__main__":
    ser = Serial(port="/dev/ttyUSB0", baudrate=115200)
    packet = cobs.packet_constructor("SetServoAngle", (60, ))
    ser.write(packet + bytes([0x00]))

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, IMAGE_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, IMAGE_HEIGHT)
    frame_queue = Queue()
    raw_frame_queue = Queue()

    web_server_thread = threading.Thread(target=mpeg_server.web_server,
                                        args=(frame_queue, MAIN_MPEG_SERVER_PORT))
    web_server_thread.start()

    raw_web_server_thread = threading.Thread(target=mpeg_server.web_server,
                                        args=(raw_frame_queue, RAW_MPEG_SERVER_PORT))
    raw_web_server_thread.start()

    while True:
        ret, frame = cap.read()

        if not ret:
            break

        if raw_frame_queue.qsize() == 0:
            raw_frame_queue.put(frame)
        
        results = model.predict(frame, imgsz=IMG_SIZE, conf=CONF, verbose=False)
        boxes = results[0].boxes
        frame = results[0].plot()
        if frame_queue.qsize() == 0:
            frame_queue.put(frame)

        # Convert tensors to numpy arrays for easy manipulation
        xyxy = boxes.xyxy.cpu().numpy()  # [x1, y1, x2, y2] format
        confidences = boxes.conf.cpu().numpy()  # Confidence scores
        class_ids = boxes.cls.cpu().numpy().astype(int)  # Class indices

        # Loop through each detected object
        for box, conf, cls_id in zip(xyxy, confidences, class_ids):
            # we only care about "greenbox", "redbox"
            class_name = results[0].names[cls_id]  # Map ID to human-readable name
            x1, y1, x2, y2 = box
            print(
                f"Detected {class_name} ({conf:.2f}) at [{x1:.1f}, {y1:.1f}, {x2:.1f},"
                f" {y2:.1f}]"
            )
