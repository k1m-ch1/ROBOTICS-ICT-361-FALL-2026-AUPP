import main
import time
import serial
import cobs

if __name__ == "__main__":
    instruction = [
        (main.RIGHT_COMMAND, 900),
        (main.FORWARD_COMMAND, 1500),
        (main.LEFT_COMMAND, 1000),
        (main.FORWARD_COMMAND, 1100)
    ]

    ser = serial.Serial(main.SERIAL_PORT, main.BAUD_RATE)
    packet = cobs.packet_constructor("SetServoAngle", (60,))
    ser.write(packet + bytes([0x00]))
    # NOTE: this is when the battery is 11.9V
    packet = cobs.packet_constructor("SetSpeedLimit", (1, 1))
    ser.write(packet + bytes([0x00]))
    packet = cobs.packet_constructor("SetSpeed", (0, 0))
    ser.write(packet + bytes([0x00]))
    for i in range(len(instruction)):
        packet = cobs.packet_constructor("SetSpeed", instruction[i][0])
        ser.write(packet + bytes([0x00]))
        delay_time = instruction[i][1]
        time.sleep(delay_time/1000)
    packet = cobs.packet_constructor("SetSpeed", (0, 0))
    ser.write(packet + bytes([0x00]))
