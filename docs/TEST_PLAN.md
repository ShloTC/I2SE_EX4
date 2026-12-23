# Test Plan

## Automated checks

| Area | Cases | Expected result |
| --- | --- | --- |
| Lane detection | Straight, bend, partly hidden lane and blurred frame | Find the center when visible and mark unreliable estimates. |
| Controller | Centered lane, left/right offset, sharp turn and invalid estimate | Correct in the right direction, stay within limits and stop on invalid input. |
| Adapters | End of file, missing frames and failed command | Report the issue and request a stop if the car may be moving. |
| Recording | Known frames and commands | Video and CSV have matching order, indices and values. |
| Run manager | Start, stop, repeated requests and fault | Motion starts only after an explicit request. A fault prevents automatic restart. |

Use synthetic images and fake adapters for unit tests. Add cases from real clips when we find failures.

## Video checks

1. Pick course clips with straights, turns and different lighting where available.
2. Inspect the lane overlay and commands at the source frame rate.
3. Compare CSV rows with video frames and measure processing time.
4. Keep at least one clip aside for evaluation.

## Simulation checks

1. Check the camera feed and steering direction.
2. Start at low throttle and try straights, bends and different starting positions.
3. Run for one minute and record laps, departures, interventions and timing.
4. Test the stop control and invalid input. Save the settings used.

## Physical checks

1. Check the camera, steering direction, neutral and stop behavior in a controlled area. Test connection loss before autonomous driving.
2. If possible, tape a closed loop on a flat floor. Include visible boundaries and a start/finish line. Leave enough room for the car to turn.
3. Start slowly with someone ready to stop the car. Check delay and steering response.
4. Try a full lap, then a one-minute run. Record departures and interventions and adjust the settings as needed.
5. Save the original video, overlay and CSV for the class demo.

## Demo checklist

- Show the lane and command overlay on course video.
- Show autonomous driving in the simulator and the phone interface.
- Verify a physical lap under 60 seconds without leaving the course lane.
- Bring the recordings and a short summary of results.

Fill in measured results after running the tests.
