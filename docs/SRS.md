# Software Requirements Specification

## Goal

The car should use its front camera to follow a changing course and complete as many laps as possible in one minute. The course minimum is one complete lap in under 60 seconds without leaving the lane.

## Operating modes

- **Video** processes a local clip and records proposed commands. It sends no commands to a vehicle.
- **Simulation** feeds commands to Donkey Car and reads the resulting observations.
- **Physical car** reads the RTSP camera stream and sends UDP control packets through the Wi-Fi adapter.
- **Race page** starts and stops a selected mode and displays the preview and run status.

## Requirements and checks

| ID | Requirement | Implementation and verification |
| --- | --- | --- |
| FR-01 | Read frames from video, simulator and car. | Video and Donkey sources and the Wi-Fi camera adapter are implemented. Check each with its actual input. |
| FR-02 | Estimate and display the lane center. | The detector returns a target path, confidence and validity. The white-mat settings follow the dashed marking with bend offsets. Review the overlay and physical lane position on straights and bends. |
| FR-03 | Calculate steering and throttle. | Image and pursuit controllers produce bounded commands. Compare overlay values with the command log. |
| FR-04 | Drive in simulation and on the physical car. | Both adapters use the processing pipeline. A live simulator run and a car run require separate checks. |
| FR-05 | Complete a lap in under 60 seconds without leaving the lane. | The final white-mat report records three laps during 60 seconds. Review the phone video to assess lane departures. See [car findings](CAR_FINDINGS.md). |
| FR-06 | Provide start, stop and status controls on a web page. | The token-protected server serves the race page. Phone access also needs a reachable laptop address. |
| FR-07 | Save original video, overlay and command data aligned with the source frames. | The recorder writes both videos, command and telemetry CSV files and a summary. The overlay is at most 640 pixels wide. Live input may skip frames before processing, so the recorded rate needs checking. |
| FR-08 | Tune and evaluate the detector and controller. | Use the calibration and analysis tools, synthetic tests and recorded runs. See [benchmarks](TRAINING_BENCHMARK.md). |
| FR-09 | Stop on operator request or when input becomes unusable. | The adapter sends neutral on timeout. Configured lane hold and optional bounded reverse recovery can continue briefly after a lost detection. Review this exception against the course safety requirement and verify the car's physical response separately. |

## Constraints

- The driving controller uses camera observations. Simulator telemetry may be recorded for evaluation.
- Steering, throttle and vision settings depend on the car and track.
- Camera delay, processing time, Wi-Fi interruptions, battery state and tight turns affect performance.
- A controlled test area and accessible physical cutoff are required for physical runs.
- A network stop request may take time to affect the car. Check the actual hardware behavior before arming.

## Acceptance evidence

The repository includes [final replay](media/final_run.mp4), [phone video](media/final_run_phone.mp4) and the team's [run findings](CAR_FINDINGS.md). The page's lap count is based on a turquoise finish line or a manual mark. Review the video for the no-departure requirement as well as the lap times.

Automated tests cover software behavior using synthetic images, fake cameras and simulated vehicles. They do not establish physical safety or track performance.

Source for the course requirements is [Assignment 4](https://docs.google.com/document/d/14_jicoe6Cy0URttLHZS8wWPrPN0YX39p/edit).
