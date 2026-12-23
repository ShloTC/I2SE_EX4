# Architecture

## Overview

Each frame goes through lane detection and then the controller. In simulation or on the car, the vehicle adapter sends the resulting command. The next camera frame tells us how the car moved.

~~~mermaid
flowchart TD
    A[Frame source] --> B[Lane detector]
    B --> C[Controller]
    C --> D[Vehicle adapter]
    D --> A
    A --> E[Overlay and recorder]
    B --> E
    C --> E
    F[Web page] --> G[Run manager]
    G --> D
    G --> C
~~~

A video file has no feedback loop. We can still calculate commands and draw them on the clip, but we cannot tell from that clip how the car would have moved.

## Main parts

| Part | Job |
| --- | --- |
| `FrameSource` | Reads frames and reports end of file or a connection problem. |
| `LaneDetector` | Finds centerline points and reports when the estimate is unreliable. |
| `Controller` | Uses the lane estimate to choose steering and throttle within set limits. |
| `VehicleAdapter` | Converts the command to the simulator's or car's format and can request a stop. |
| `Pipeline` | Runs the steps for each frame. |
| `Recorder` | Saves original video, overlay video and command rows. |
| `RunManager` | Tracks whether a run is stopped, active or in a fault state. |
| `WebApp` | Shows status and a preview and accepts start/stop requests. |

## Data we pass between parts

These are the initial conventions we plan to use.

- `Frame` has an image, frame index and source timestamp in seconds. For live input we also track the monotonic receipt time to detect stale frames.
- `LaneEstimate` has ordered centerline points in image coordinates, a confidence value and a validity flag.
- `ControlCommand` has steering from -1 to 1 and throttle from 0 to 1. Zero steering means straight, positive means right and zero throttle means stop.
- The CSV uses `time`, `frame`, `wheel` and `speed`. We propose mapping wheel to 0–100 with 50 as straight, and speed to commanded throttle on a 0–100 scale.

The adapter will map these values to the actual device. We need to check steering direction, neutral and stop values on the car.

## Frame processing

1. Read a frame and check that it is usable and recent.
2. Estimate the lane center and confidence.
3. Compute steering and throttle. Reduce throttle for turns.
4. Send the command if the run is active.
5. Draw the overlay and record the frame and command.
6. On a stop request or invalid input, request a stop and show the reason.

For file playback, preserve frame order and source timing. For live input, measure delay and avoid letting old frames build up. If recording drops frames, report it so we can fix the recording path.

## Connections and safety

The Donkey adapter will read simulator images and send controls through its API. The car adapter depends on the protocol of the supplied car. The course example is a starting point for checking it.

The system starts stopped and needs an explicit start. On a fault, it requests a stop and stays stopped until the operator starts again. We need to test connection loss and check whether the car has a watchdog or a physical cutoff.

Keep simulator position data out of the driving controller. We can use it when scoring test runs.
