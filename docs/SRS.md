# Software Requirements Specification

## Goal

The car should use its camera to stay in the lane and drive as many laps as possible in one minute. A passing run needs at least one complete lap in under 60 seconds without leaving the lane. The course track may change.

## How we plan to use it

We will run the same vision and control code in three modes.

- **Video file** — process a supplied clip and show the lane and proposed commands. No car is driven in this mode.
- **Simulation** — send commands to the simulator and use its next camera frame to decide what to do.
- **Physical car** — read the real camera feed and send commands using the car's control protocol.

An operator can start and stop a run from a phone. Once a run starts, the driving decisions are automatic.

## Requirements

| ID | Requirement | How we will check it |
| --- | --- | --- |
| FR-01 | Read frames from a video file, the simulator and the car. | Test each source and check its frame size and timing. |
| FR-02 | Estimate the lane center and draw it on the video. | Review the overlay on straights and turns. |
| FR-03 | Calculate steering and speed commands and show them on the overlay. | Compare the display with the logged commands. |
| FR-04 | Drive automatically in simulation and on the car. | Run each with the controller using the camera feed. |
| FR-05 | Complete one lap in under 60 seconds without leaving the lane. Aim for more laps in the one-minute race. | Time a physical run on the course track. |
| FR-06 | Provide a simple web page that works on a phone. | Check the preview and start/stop controls on a phone. |
| FR-07 | Save the original video, overlay video and a CSV with time, frame, wheel and speed at the original frame rate. | Check that the files and CSV rows line up. |
| FR-08 | Define how to tune and benchmark the system in simulation and on real videos. | Follow the [benchmark plan](TRAINING_BENCHMARK.md) and record the results. |
| FR-09 | Stop sending motion commands if the operator stops the run or the input becomes unusable. | Test stop and lost-frame cases, then check the car's actual response. |

FR-09 is our proposed safety behavior. We need to verify what the physical car does when the connection is lost.

## Other constraints

- Measure processing time and delay on the computer used for the demo.
- Keep camera settings, controller limits and output paths configurable.
- Use camera information for driving. Simulator position data can be used to score tests.
- Begin physical tests at low speed in a controlled area with someone ready to stop the car.

## Questions to resolve

- What stream and control protocol does the supplied car use?
- What are the camera angle, frame rate and resolution?
- What lane markings and turn radii will the course track have?
- Where can we test the car on a temporary track before the demo?
- How close can we get the simulator camera and steering response to the real car?

Source — [Assignment 4](https://docs.google.com/document/d/14_jicoe6Cy0URttLHZS8wWPrPN0YX39p/edit).
