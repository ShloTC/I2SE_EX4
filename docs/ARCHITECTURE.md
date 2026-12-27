# Architecture

## Overview

The same vision and control components run on video, in Donkey Car and on the course car. A live vehicle closes the loop by returning a new camera frame after commands are applied. Video mode computes proposed commands without sending them to a vehicle.

~~~mermaid
flowchart TD
    W[Race page] --> M[Run manager]
    M --> P[Processing pipeline]
    S[Frame source] --> P
    P --> V[Lane detector]
    V --> C[Controller]
    C --> A[Vehicle adapter]
    A --> S
    P --> R[Overlay and recorder]
    P --> M
    M --> W
~~~

The page receives frames and command state through the run manager. In video mode there is no vehicle adapter. The recorder writes to disk independently of the page.

## Components

| Component | Responsibility |
| --- | --- |
| `core.models` | Defines frames, lane estimates, commands and the stop command. |
| `vision.lane_detector` | Selects the configured detector and returns an ordered path with validity and confidence. |
| `vision.dark_dashes` | Finds dark dashes by local contrast, links them on an approximate floor plane and uses recent path history. |
| `vision.yellow_divider` | Detects a yellow divider for the simulator example. The default `bands` algorithm fits a marking from HSV bands. |
| `control.controller` | Computes image-based steering or pure-pursuit steering. Pursuit uses floor coordinates, a lookahead target and optional offsets. |
| `control.speed` | Optionally estimates motion from successive dashes and trims throttle. The estimate is in camera heights per second. |
| `core.recovery` | When reverse is enabled and the last steering command was sufficiently large, pauses, backs up with opposite steering and pauses before resuming. Attempts are bounded. |
| `adapters` | Reads video, steps the Donkey environment or communicates with the car over RTSP and UDP. |
| `core.pipeline` | Coordinates detection, control, optional lane hold or recovery, overlay and recording. |
| `recording.recorder` | Writes original video, a smaller overlay, command CSV, telemetry CSV and a summary. |
| `web.server` | Manages one run at a time, serves the race page and exposes token-protected status and control endpoints. |

## Data and coordinates

- A `Frame` contains a BGR image, index and source timestamp. Live car timestamps are relative to the adapter's monotonic clock at receipt.
- A `LaneEstimate` contains near-to-far image points, a heuristic confidence and a validity flag. The configured target can be on or offset from a marking. The detector does not directly prove the car is inside both physical boundaries.
- A `ControlCommand` uses steering from -1 to 1 and forward throttle from 0 to 1. Negative steering is left. An optional reverse command uses a separately configured reverse byte.
- The command CSV records `time,frame,wheel,speed`. Wheel is a 0–100 command scale with 50 at center. Speed is commanded throttle in percent. Actual speed is not measured by that column.
- Floor distances in the pursuit and speed modules are in camera heights, using a flat-floor projection. Slopes and camera changes introduce error.

## Frame processing

1. Read the latest frame and detect the target marking.
2. Compute steering and throttle. When enabled, speed hold adjusts throttle using visual dash motion.
3. Start the vehicle only after a valid lane estimate. Apply commands while the run is active.
4. If the lane becomes invalid, use only the configured hold budget. With reverse enabled, a hard-turn loss can trigger bounded recovery. Otherwise request a stop.
5. Draw the overlay and queue the frame and command for recording. A full recording queue ends a live run rather than silently dropping queued frames.
6. On stop, timeout or error, request a vehicle stop and close the resources.

## Safety and limitations

The Wi-Fi adapter requires both `--arm` and `safety_confirmed`. Its heartbeat sends neutral when commands or camera frames become stale and disarms an active run. A car may take time to stop if communication is lost. Verify the hardware's behavior and keep a physical cutoff accessible.

The car configuration controls steering endpoints, throttle bytes and lane-hold and reverse options. The white-mat settings permit up to eight held frames. Reverse is disabled unless a reverse byte is configured. The hill configuration enables it and requires separate physical verification.

The web server binds to localhost by default. A token of at least 16 characters is required. Network access from a phone requires a reachable laptop address and a trusted network.
