# Simulation Review

We need a simulator that gives us a forward camera view and lets us steer and change throttle. We also want its view and response to be close to the course car.

## Options

| Option | Advantages | Things to check |
| --- | --- | --- |
| Donkey Car simulator | Provides camera images and steering/throttle controls through a Python integration. The camera position, angle and field of view can be configured. | Setup takes some work. The tracks and vehicle response may differ from the course car. |
| Webots | Supports vehicle models and configurable cameras. | We may need to build a matching track and configure the vehicle ourselves. |
| Small custom simulator | A simple 2D model could help test the controller quickly. | A top-down view alone cannot test our FPV detector. Rendering a forward view adds work. |

## Our starting choice

We plan to try Donkey Car first. The first check is whether we can get a camera frame, send a steering command and see the next frame change. If setup or the camera view is a poor fit, we can revisit Webots.

Using the Donkey simulator does not tell us whether the physical car supports Donkey hardware. We will check the course car separately.

## What to compare

1. Compare simulator frames with the course FPV clips. Adjust the camera where possible and note differences in perspective, lighting and markings.
2. Check steering direction, throttle response and command timing.
3. Try different starting positions and tracks. Record laps, lane departures and timing.
4. Check the detector on course clips we did not use for tuning.

This comparison is based on the documentation. We have not run either simulator with our controller yet.

## Sources

- [Donkey simulator guide](https://docs.donkeycar.com/guide/deep_learning/simulator/)
- [Webots sensors](https://www.cyberbotics.com/doc/guide/sensors)
- [Webots automobile documentation](https://www.cyberbotics.com/doc/automobile/index)
- [Course RC control example](https://github.com/naomital/my-car-control/tree/master)
