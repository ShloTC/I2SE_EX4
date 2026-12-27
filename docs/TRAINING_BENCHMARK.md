# Tuning and Benchmarks

## Approach

The current system uses a rule-based detector and controller. There is no trained neural network in the driving pipeline. Tune the image thresholds, target offsets, pursuit lookahead, steering gain and throttle settings for each track and vehicle.

## Video evaluation

Use labelled clips to measure the marking error. Keep complete clips together when splitting tuning and evaluation data so adjacent frames do not appear in both sets.

The labels CSV has `frame,y,x` columns. Coordinates are normalized to the image dimensions, with 0 at the top or left and values below 1. Multiple labelled points can share a frame.

~~~bash
python -m racer.calibrate --video path/to/clip.mp4 --labels path/to/labels.csv --check-config config/white_mat.json
python -m racer.calibrate --video path/to/clip.mp4 --labels path/to/labels.csv --output tuned.json
~~~

The calibration command scores missing or invalid paths and searches HSV-band settings. Its generated configuration uses the default band detector and default control settings. It does not tune the dark-dash pursuit controller. Use the first command to evaluate an existing configuration.

For a recorded run, inspect the analysis output.

~~~bash
python -m racer.analyze runs/REPLACE_WITH_RUN_FOLDER/original.mp4 --config config/white_mat.json
~~~

This writes `review.csv` and `review.png` beside the video. Motion and edge distances are estimates. Edge distances are unreliable in bends.

## Simulation

Start at low throttle, then vary the starting position and track. Record lap time, departures, intervention count, frame rate and settings. Simulator position data can score a run. The driving controller uses camera observations.

## Physical evaluation

Check neutral and steering direction in a controlled area before driving. Review the camera and command delay, then run a lap and a timed 60-second session. Record the configuration, revision, duration, laps, lane departures and any intervention.

## Recorded results

The white-mat final run lasted 60 seconds. The race page counted laps of 17.1, 18.2 and 19.0 seconds. Earlier runs and limitations are in [car findings](CAR_FINDINGS.md). These results do not establish repeatability across all tracks.

No held-out labelled-video error or live Donkey benchmark is reported here. Add those measurements when available.
