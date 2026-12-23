# Training and Benchmarks

## First approach

We plan to start with a rule-based detector and controller. We will tune the image thresholds, the part of the frame we look at, steering response and throttle limits. If that approach is unreliable, we can try a learned detector or controller later.

## Real videos

1. Split the course clips into tuning and evaluation sets. Keep frames from the same clip in one set.
2. Mark lane boundaries or center points on a sample of frames. Note frames where the lane is hard to see.
3. Tune on the first set and save the settings.
4. Check the held-out clips. Measure centerline error in pixels at fixed image rows, the fraction of valid detections and processing time per frame. Report ambiguous frames separately.

A recorded clip lets us check the overlay and commands. It cannot show whether those commands would have kept the car in the lane.

## Simulation

1. Set the camera and markings as close to the course videos as practical.
2. Tune at low throttle and change one setting at a time.
3. Test on starting positions or tracks we did not use for tuning.
4. Record laps, lap time, lane departures, interventions and command timing in a one-minute run.

Simulator position data can help score runs. The driving controller should use the camera feed.

## Physical car

Once stop behavior is checked, measure steering response and camera/control delay at low speed. If we can make a temporary track, use it to tune the controller before testing a full lap.

For each run, record the date, software revision, settings, track or clip, metrics and problems. Results are pending testing.
