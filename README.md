# The Amazing Race

Our goal is to make an RC car drive around a track using its front camera. The car should finish as many laps as possible in one minute while staying inside the lane.

## What we plan to build

- A lane detector that draws the middle of the lane on the camera feed.
- A controller that chooses steering and throttle.
- A simulator connection and, later, a connection to the course car.
- A simple web page for starting and stopping a run from a phone.
- Video and CSV recording so we can review each run.

The course minimum is one full lap in under a minute without leaving the lane. Before we get the car, we need to show the lane overlay on video and demonstrate autonomous driving in a simulator.

## Current status

The design is a first draft. We still need to set up the simulator, inspect the course videos and test the physical car when we get access to it.

We plan to start with Python, OpenCV and the Donkey Car simulator. We will check the course car's camera and control protocol before implementing its adapter.

## Documents

| Document | What it covers |
| --- | --- |
| [SRS](docs/SRS.md) | Requirements from the assignment and how to check them |
| [Architecture](docs/ARCHITECTURE.md) | How the main parts fit together |
| [Simulation review](docs/SIMULATION_REVIEW.md) | Simulator options and our initial choice |
| [Training and benchmarks](docs/TRAINING_BENCHMARK.md) | How we plan to tune and evaluate the system |
| [Test plan](docs/TEST_PLAN.md) | Checks for video, simulation and the car |

## Planned folders

~~~text
src/racer/
  core/          Shared types, interfaces and processing loop
  vision/        Lane detection and drawing the overlay
  control/       Steering and throttle
  adapters/      Video file, simulator and car connections
  recording/     Video and CSV output
  web/           Phone-friendly controls and preview
tests/           Automated tests
docs/            Documentation
~~~

The code folders and run commands will be added as we implement them.

## Links

- [Assignment 4](https://docs.google.com/document/d/14_jicoe6Cy0URttLHZS8wWPrPN0YX39p/edit)
- [Course FPV videos](https://drive.google.com/drive/folders/1zMIV-rVv_wuREcIlwvaJFOS4YzLVBvpX)
- [Course RC control example](https://github.com/naomital/my-car-control/tree/master)
- [Donkey simulator guide](https://docs.donkeycar.com/guide/deep_learning/simulator/)
