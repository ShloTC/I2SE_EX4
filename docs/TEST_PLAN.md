# Test Plan

## Automated checks

Install the development dependencies and run the suite from the repository root.

~~~bash
python -m pip install -e '.[dev]'
python -m pytest -q
~~~

On Windows PowerShell, use `.\.venv\Scripts\python.exe` if the environment is not activated.

| Area | Coverage in the repository |
| --- | --- |
| Vision | `test_dark_dashes.py`, `test_vision.py`, `test_yellow_divider.py` and `test_lane_offset.py` exercise synthetic markings, offsets, glare and invalid frames. |
| Control | `test_controller.py`, `test_speed.py` and `test_speed_surge.py` check steering, speed trimming and a modeled speed surge. |
| Tracking in bends | `test_white_mat_line.py` uses a simple delayed vehicle model with the white-mat settings. |
| Recovery | `test_recovery.py` checks bounded backing up, stop phases and the opt-in reverse setting. |
| Adapters | `test_simulator.py`, `test_video_file.py`, `test_recorded_run.py`, `test_wifi_car.py` and `test_wifi_car_live.py` use fake inputs or a local UDP listener. |
| Pipeline and page | `test_pipeline.py` and `test_web.py` check run lifecycle, recording and web controls. |
| Configuration and review | `test_config.py`, `test_calibrate.py` and `test_analyze.py` check configuration and evaluation helpers. |

The fake-camera tests do not drive a physical car. Run the suite on the submission machine and record the result with the commit SHA.

## Video checks

1. Select a local course clip with straights and bends.
2. Run video mode with the matching configuration.
3. Inspect `overlay.mp4` and compare its command labels with `commands.csv`.
4. Use `racer.analyze` to review valid detections, motion and approximate edge distances. Inspect difficult frames manually.
5. Keep evaluation clips separate from clips used for tuning.

~~~bash
python -m racer video --video path/to/input.mp4 --config config/white_mat.json
~~~

## Simulation checks

1. Install the simulator extras and start a compatible Donkey environment.
2. Check camera orientation and the steering sign.
3. Run from different starting positions for up to 60 seconds.
4. Record lap times, departures, interventions and frame timing. Check the stop behavior.

The adapter has tests with a fake environment. Record live simulator results separately.

## Physical checks

1. Verify the car's neutral, steering direction, throttle and connection-loss behavior with the wheels clear of the ground. Keep a physical cutoff accessible.
2. Connect to the car's Wi-Fi and check that the track and settings match.
3. Start slowly in a controlled area. Check the lane overlay and steering response.
4. Run a lap, then a timed 60-second session. Record any departure or intervention and review the phone video.
5. Stop the car and save the run folder and configuration.

## Recorded evidence

The [car findings](CAR_FINDINGS.md) report a full 60-second white-mat run with three counted laps. The [replay](media/final_run.mp4) and [phone video](media/final_run_phone.mp4) are included. Earlier runs showed tight-turn and processing-delay problems.

The lap counter measures crossings of a turquoise finish line. Assess the physical lane-boundary requirement from the video. A valid detector output or lap count alone does not establish that the car stayed inside the lane.

## Submission checklist

- Run the automated tests and record the result.
- Show a video overlay and the race page.
- Include the simulator demonstration and its results if required by the course.
- Review the physical video for the full lap, timing and lane departures.
- Include the settings, revision and known limitations with the results.
