# Simulation Review

## Choice and implementation

Donkey Car is the implemented simulator integration. The adapter uses Gymnasium to reset the environment, converts RGB observations to BGR and steps the environment with steering and throttle. The pipeline receives the next frame after each step. Simulator telemetry can be recorded for scoring.

The default environment is `donkey-generated-track-v0`. The example configuration in [sim.example.json](../config/sim.example.json) uses yellow-divider detection and image-based control. It is separate from the black-dash white-mat configuration used on the car.

## Alternatives considered

| Option | Advantages | Limitations |
| --- | --- | --- |
| Donkey Car | Camera observations and steering/throttle through the Python integration | Requires a compatible executable and environment. Vehicle response may differ from the course car. |
| Webots | Configurable sensors and vehicle models | A matching vehicle and track would need to be configured. |
| Custom 2D simulator | Fast controller experiments | A top-down model alone cannot validate the front-camera detector. |

## Running Donkey

Install the optional simulator dependencies with Git available.

~~~bash
python -m pip install '.[sim]'
python -m racer sim --exe /path/to/donkey_sim --env donkey-generated-track-v0 --config config/sim.example.json --seconds 60
~~~

Replace the executable path with the one installed on your computer. On Windows, quote a path containing spaces. The example uses the course simulator's yellow-divider settings, which may need adjustment for a different environment.

## Evaluation

1. Check that the camera view opens and steering moves in the expected direction.
2. Run on straights and bends from several starting positions.
3. Review the overlay and `commands.csv`. Record laps, departures, interventions and timing.
4. Compare the simulator camera and steering response with the physical car. Tune the two configurations separately.

The repository includes adapter tests with a fake Gymnasium environment. These verify the interface. A full live simulator benchmark is not documented here, so record its results when available. The physical white-mat results are in [car findings](CAR_FINDINGS.md).

## References

- [Donkey simulator guide](https://docs.donkeycar.com/guide/deep_learning/simulator/)
- [Webots sensors](https://www.cyberbotics.com/doc/guide/sensors)
- [Webots automobile documentation](https://www.cyberbotics.com/doc/automobile/index)
- [Course RC control example](https://github.com/naomital/my-car-control/tree/master)
