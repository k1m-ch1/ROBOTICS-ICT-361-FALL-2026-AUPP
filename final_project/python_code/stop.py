import main
import time
import serial
import cobs

if __name__ == "__main__":
    ser = serial.Serial(main.SERIAL_PORT, main.BAUD_RATE)
    packet = cobs.packet_constructor("SetSpeed", (0, 0))
    ser.write(packet + bytes([0x00]))

