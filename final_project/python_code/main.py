import cv2
import time
from enum import Enum
import math
from dataclasses import dataclass
from queue import Queue

import serial
import serial_reader
import threading
import cobs
import mpeg_server
import object_detector
import shared_state

from line_follow_utils import *
from pure_pursuit import get_normalized_angular_effort

SERIAL_PORT = "/dev/ttyUSB0"
BAUD_RATE = 115200

FRAME_RATE = 30
MAIN_MPEG_SERVER_PORT = 8080
MASKED_MPEG_SERVER_PORT = 8888

HSV_LOWER_BOUND = (0, 0, 0)
HSV_UPPER_BOUND = (255, 255, 120)

IMAGE_WIDTH = 640
IMAGE_HEIGHT = 480

#MAX_LINEAR_SPEED = 0.04
MAX_LINE_FOLLOW_LINEAR_SPEED = 0.035
MAX_LINE_FOLLOW_ANGULAR_SPEED = 0.045
SEARCHING_ANGULAR_SPEED = 0.125

MAX_FEEDFORWARD_LINEAR_SPEED = 0.08
MAX_FEEDFORWARD_ANGULAR_SPEED = 0.125
FEEDFORWARD_REVERSE_SPEED = 0.5

PIXELS_PER_CM = IMAGE_WIDTH/5

# this is approximately the distance between the center of mass of the car to the start of the image seen in the camera
CAMERA_VERTICAL_OFFSET_FROM_CM = 3
MOTOR_TO_CM = 8

TOP_IMAGE_TEXT_COORD = (20, 20)

# this value proportion over the mask at which we say that anything
# below this proportion will be considered to have no line in the image
NO_LINE_PROPORTION = 0.05

def draw_text(frame, text, coordinates):
    cv2.putText(
        frame,
        text,
        coordinates,
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (0, 255, 0),
        2
    )

LEFT_COMMAND = (0, MAX_FEEDFORWARD_ANGULAR_SPEED)
RIGHT_COMMAND = (0, -MAX_FEEDFORWARD_ANGULAR_SPEED)
FORWARD_COMMAND = (MAX_FEEDFORWARD_LINEAR_SPEED, 0)
BACKWARD_COMMAND = (-MAX_FEEDFORWARD_ANGULAR_SPEED, 0)
REVERSE_COMMAND = (-FEEDFORWARD_REVERSE_SPEED, 0)
STOP_COMMAND = (0, 0)

# a negative angular velocity means we are turning right, and vice versa
SEARCH_DIRECTION = -1

# NOTE: this is when the battery is 11.9V
AVOID_RIGHT_INSTRUCTIONS = [
    (RIGHT_COMMAND, 900),
    (FORWARD_COMMAND, 1500),
    (LEFT_COMMAND, 1400),
    (FORWARD_COMMAND, 1500)
]

AVOID_LEFT_INSTRUCTIONS= [
    (LEFT_COMMAND, 900),
    (FORWARD_COMMAND, 1500),
    (RIGHT_COMMAND, 1400),
    (FORWARD_COMMAND, 1500)
]

def main():
    global SEARCH_DIRECTION
    avoidance_instruction_pointer = -1
    avoidance_instructions = AVOID_LEFT_INSTRUCTIONS

    frame_queue = Queue()
    masked_frame_queue = Queue()

    # the object detector talks back to the main thread using this queue
    object_detected_queue = Queue()

    web_server_thread = threading.Thread(target=mpeg_server.web_server,
                                         args=(frame_queue, MAIN_MPEG_SERVER_PORT))
    web_server_thread.start()

    masked_web_server_thread = threading.Thread(target=mpeg_server.web_server,
                                                args=(masked_frame_queue, MASKED_MPEG_SERVER_PORT))
    masked_web_server_thread.start()

    ser = serial.Serial(SERIAL_PORT, BAUD_RATE)
    #serial_reader_thread = threading.Thread(target=serial_reader.serial_reader,
    #                                        args=(ser,))
    #serial_reader_thread.start()

    object_detector_thread = threading.Thread(target=object_detector.object_detector,
                                              args=(object_detected_queue, ))
    object_detector_thread.start()

    # set the speed limit initially
    packet = cobs.packet_constructor("SetSpeedLimit", (1, 1))
    ser.write(packet + bytes([0x00]))

    packet = cobs.packet_constructor("SetSpeed", (0, 0))
    ser.write(packet + bytes([0x00]))

    packet = cobs.packet_constructor("SetServoAngle", (80,))
    ser.write(packet + bytes([0x00]))

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, IMAGE_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, IMAGE_HEIGHT)

    try:
        last_instruction_timestamp = time.time()
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            with shared_state.latest_frame_lock:
                shared_state.latest_frame = frame

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

            #cv2.imshow("determining action", frame)
            masked_frame = cv2.inRange(hsv, HSV_LOWER_BOUND, HSV_UPPER_BOUND)
            if avoidance_instruction_pointer < 0:
                moments = cv2.moments(masked_frame)
                if moments['m00'] / (255*frame.shape[0]*frame.shape[1]) > NO_LINE_PROPORTION:
                    x_cm = int(moments['m10']/moments['m00'])
                    y_cm = int(moments['m01']/moments['m00'])

                    cv2.circle(
                        frame,
                        (x_cm, y_cm),
                        8,
                        (0, 0, 255),
                        -1
                    )

                    actual_coordinates = image_pixel_to_coordinates_cm(
                                                            x_pixel = x_cm,
                                                            y_pixel = y_cm,
                                                            image_width = IMAGE_WIDTH,
                                                            image_height = IMAGE_HEIGHT,
                                                            pixel_per_cm = PIXELS_PER_CM
                                                        )

                    actual_coordinates = (actual_coordinates[0], actual_coordinates[1] + CAMERA_VERTICAL_OFFSET_FROM_CM)

                    draw_text(
                        frame=frame,
                        text=f"{actual_coordinates}",
                        coordinates=(x_cm, y_cm),
                    )

                    angular_speed = get_normalized_angular_effort(
                        actual_coordinates[0],
                        actual_coordinates[1],
                        MOTOR_TO_CM
                    ) * MAX_LINE_FOLLOW_ANGULAR_SPEED

                    linear_speed = MAX_LINE_FOLLOW_LINEAR_SPEED

                    draw_text(
                        frame=frame,
                        text=f"Line Following Mode. l: {linear_speed}, a: {angular_speed}",
                        coordinates=TOP_IMAGE_TEXT_COORD,
                    )

                    packet = cobs.packet_constructor("SetSpeed", (linear_speed, angular_speed))
                    ser.write(packet + bytes([0x00]))

                else:
                    packet = cobs.packet_constructor("SetSpeed", (0, SEARCH_DIRECTION*SEARCHING_ANGULAR_SPEED))
                    ser.write(packet + bytes([0x00]))
                    draw_text(
                        frame=frame,
                        text=f"Line Following Mode. No line detected, searching for line.",
                        coordinates=TOP_IMAGE_TEXT_COORD,
                    )
                if object_detected_queue.qsize() > 0:
                    # so if there's an object, we run move the avoidance instruction pointer and set the instruction accordingly
                    avoidance_instruction_pointer = 0
                    object_detected = object_detected_queue.get()
                    print(f"object detected is red: {object_detected == shared_state.ObjectDetected.RED}")
                    print(f"object detected is green: {object_detected == shared_state.ObjectDetected.GREEN}")
                    if object_detected == shared_state.ObjectDetected.RED:
                        avoidance_instructions = AVOID_RIGHT_INSTRUCTIONS
                        # after avoiding to the right, assume that we will overshoot, and will need to search to the right
                        SEARCH_DIRECTION = -1
                    elif object_detected == shared_state.ObjectDetected.GREEN:
                        avoidance_instructions = AVOID_LEFT_INSTRUCTIONS
                        # vice versa, but assume that we must search to the left
                        SEARCH_DIRECTION = 1
                    last_instruction_timestamp = time.time()
                    print(f"from object detected queue: {object_detected}")
                    packet = cobs.packet_constructor("SetSpeed", (-FEEDFORWARD_REVERSE_SPEED, 0))
                    ser.write(packet + bytes([0x00]))

            else:
                # if instruction pointer > 0, then we run through the obstacle avoidance instruction
                current_instruction = avoidance_instructions[avoidance_instruction_pointer]

                if time.time() - last_instruction_timestamp > current_instruction[1]/1000:
                    last_instruction_timestamp = time.time()
                    avoidance_instruction_pointer += 1
                    print(f"set instruction pointer to {avoidance_instruction_pointer}")

                if avoidance_instruction_pointer >= len(avoidance_instructions):
                    # if we have reached the end, then we go back to line following mode
                    avoidance_instruction_pointer = -1
                    # we empty the object detected queue before moving to the line following mode
                    while object_detected_queue.qsize() > 0:
                        object_detected_queue.get()
                else:
                    # if we haven't reached the end yet, send the command
                    packet = cobs.packet_constructor("SetSpeed", current_instruction[0])
                    ser.write(packet + bytes([0x00]))

                draw_text(
                        frame=frame,
                        text=f"Obstacle Avoidance Mode. ptr: {avoidance_instruction_pointer}",
                        coordinates=TOP_IMAGE_TEXT_COORD,
                )


            # put new frames into the queue only if it has already been consumed
            if frame_queue.qsize() == 0:
                frame_queue.put(frame)

            if masked_frame_queue.qsize() == 0:
                masked_frame_queue.put(masked_frame)

            #if cv2.waitKey(1) & 0xFF == ord('q'):
            #    break
    except:
        packet = cobs.packet_constructor("SetSpeed", (0, 0))
        ser.write(packet + bytes([0x00]))
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

