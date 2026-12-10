# Video

[link to video](https://youtube.com/shorts/XKurmqcZHbA)

# Installation

Installing the CPU version:

```
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
```

Now we install the rest:

```
pip install opencv-python pyserial ultralytics
```

```
pip install "numpy==1.23.5" onnxruntime==1.16.3 flask==3.0.0 opencv-python-headless==4.9.0.80
```

# Usage

Make sure to flash `esp32_robot_through_serial/sketch/sketch.ino` to the esp32 using the `upload` sketch:

```
./upload ./sketch/ /dev/ttyUSB0
```

To run the program, run `main.py` in `final_project/python_code/`

```
python3 main.py
```

# Documentation

- [object detection details](../docs/object_detection.md)
- [line following details](../docs/line_recognition.md)
- [path planning details](../docs/path_planning.md)

# Hardware

- Custom ESP32 board with TB6612FNG motor driver
- 12V brushed DC motors
- Raspberry pi 5 8Gb model
- USB camera
