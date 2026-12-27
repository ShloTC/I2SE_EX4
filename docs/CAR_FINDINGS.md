# Course car findings

Measured on 27 December 2026 with car `WL_FPV_CAR_99122235` on the white mat.
"Camera heights" is a relative distance on the floor, not centimetres.

## Result

First complete autonomous lap: about 22 seconds, estimated from the video
(run `20261227-170535-caf74b`, commit `87b7b08`). One lap only, so
repeatability is not yet known. The car left the lane in the tight corners. It
turned in too early and steering takes about 0.26 seconds to act. The `pursuit`
controller was added to fix this. Its first settings got lost at the first bend
because they were tuned for a car half as fast. The current ones were tuned on
a map of the track rebuilt from the good lap, where the car does up to about 4.5
camera heights per second and cannot turn tighter than a radius of about 2.5-3.
`config/white_mat.first_lap.json` keeps the steering that finished the lap.

Run `20261227-172221-2d31f3` (commit `b537948`, tag `drove-60s`) then drove the
full 60 seconds: laps of 20.3 and 25.3 seconds and part of a third. It cut over
the inside line in left bends and slowed by 38% in bends on the second lap.

Changes since then, not yet tried on the car:

- Video decoding on one thread and sending commands at once. In a local test
  this cut our part of the delay from about 190 to 55 ms.
- Speed hold: throttle is trimmed to keep speed steady, up to byte 151.
- `line_offset` 0 and `lookahead` 3.2, tuned for delays of 0.12-0.26 s.
- One second of steady video, with retries, is required before driving off.

## Car

| Item | Finding |
| --- | --- |
| Network | Open Wi-Fi, car at 172.16.11.1, laptop gets 172.16.11.2 |
| Camera | 1280x720, about 27 fps, wide angle, horizon near mid-frame |
| Steering | Byte 9: 128 is straight, lower is left. We now use 0-255. The course example uses only 64-192, which ran wide in bends |
| Throttle | Byte 10: 128 is stop. Wheels turn from about 132-134 in the air. On the mat 135-138 only creeps, 142 is slow, 146-149 drives |
| Lost commands | Wheels stop by themselves within 5 seconds (reported as quickly) |
| Battery | No level reading found. Charge by USB-C with the car switched off |

## Known problems

- The video sometimes freezes for 3-4 seconds. The run then stops safely. Many
  nearby cars share channel 1, so interference is suspected but not proven.
- Speed drops in tight bends and probably varies with battery charge.
- With no track in view the detector still reports a lane in 8 of 275 frames.
- The inner lane edge is only about 1.0-1.3 camera heights from the dashes in
  bends (1.8 left, 1.3 right on straights). With `line_offset` -0.3 the car cut
  over it in left bends. The setting is now 0, tested in simulation only.
- Edge distances from `racer.analyze` are unreliable in bends.
- For this car only, `lane_hold_frames` lets it drive through up to 8 frames
  without a lane. The default is still to stop at once.

## Running it

The laptop needs a second internet connection if you want to stay online.

For the presentation page, run `scripts/present.sh`, or
`scripts/present.sh --replay-only` without the car. By hand:

~~~bash
nmcli con up rc-car
.venv/bin/racer car --config config/white_mat.json --car-config config/car.white_mat.json --arm --seconds 60
.venv/bin/python -m racer.analyze runs/<run>/original.mp4 --config config/white_mat.json
~~~

Record the camera without driving with `scripts/record_lap.sh`. The files in
`runs/` may show people and are not committed.
