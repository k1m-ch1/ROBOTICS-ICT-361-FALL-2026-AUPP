The main issue is that our model can't run fast enough (in the time frame it takes to get a new frame), as such, this is the behavior that we want:

- we want the line following loop to get the latest frame, without any delay
- we also have the object detection thread (which uses a YOLO model), which takes in occasional frames (latest frame), processes it, and then sends that data back to the main thread, and then the main thread (line following thread) will take action accordingly
- in order to do this, we'll need some synchronization code. It would be preferable to only use queue. Perhaps it could work this way:

  - we maintain a variable called `latest_frame` which is locked behind a mutex using `latest_frame_lock = threading.Lock()`
  - we also have a queue from the object detector to back to the main thread called `object_detector_to_main` (will store like a dictionary or something like that)
  - the main thread is responsible for looping every time we get a new frame, and updating the `latest_frame`
  - the main thread also peeks at `object_detector_to_main` occasionally, and then uses that data to do stuff
  - the object detector just processes, and then look at the `latest_frame` and then processes again, etc...

Now for the object avoidance itself, we have 2 types of pillars:

- red pillars: signal that you avoid to the right
- green pillars: signal that you avoid to the left

To keep this simple, we will simply use a feed forward routine for avoidance, such that it avoids the obstacle.

Essentially, in order to keep the latest frame, our main loop will need to run at the frame speed.

The idea for the feedforward stuff is as such:

We'll have an instruction list:

```
instruction = [
  (<linear_v>, <angular_v>, <time_period>),
  ...
]
```

We keep track of the `instruction_pointer` which will point to the index of the current instruction, and the `start_time`. Our main loop now will be broken into 2 parts:

```
while True:
  # do capture frame and a bunch of stuff up here
  if instruction_pointer == -1:
    # run the feedback line following stuff
    # this is also responsible of setting the `start_time` and moving the `instruction_pointer` to 0 if necessary
  else:
    # run the feedforward stuff
    if time.time() - start_time > instruction[instruction_pointer]["time_period"]:
      # if we ran out of time, we increment the instruction pointer
      start_time = time.time()
      # we want the instruction_pointer to do -1, 0, 1, 2, 3, ..., len(instruction) - 1
      instruction_pointer = (instruction_pointer + 1) % (len(instruction) + 1) - 1
    if instruction_pointer == -1:
      break
    send_command(instruction[instruction_pointer][0], instruction[instruction_pointer][1])
```

