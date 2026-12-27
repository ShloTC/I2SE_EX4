import json
from pathlib import Path

import numpy as np
import pytest

from racer.adapters.wifi_car import CarConfig, packet_for
from racer.control.controller import ControlConfig, Controller
from racer.control.speed import dashes_only
from racer.core.models import LaneEstimate, STOP
from racer.vision.dark_dashes import FOCAL, HORIZON

W, H = 1280, 720
CONFIG = Path(__file__).parents[1] / "config"


def lane(travelled):
    """A straight line of dashes, seen after driving some distance."""
    ahead = [z for z in np.arange(20) * 0.89 - travelled % 0.89 if 1.6 < z < 5]
    return LaneEstimate([(W / 2, HORIZON * H + FOCAL * W / z) for z in ahead], 1, True)


def controller(**changes):
    return Controller(ControlConfig(algorithm="pursuit", turn_slowdown=0.6, speed_hold=True, **changes))


def drive(control, speed, seconds, start=0.0, fps=26):
    command = None
    for i in range(int(seconds * fps)):
        t = start + i / fps
        command = control.compute(lane(speed * t), W, H, timestamp=t)
    return command


@pytest.mark.parametrize("speed", [1.0, 2.5, 3.6, 4.5])
def test_estimates_speed_from_dashes(speed):
    control = controller()
    drive(control, speed, 3)
    assert control.speed_hold.speed == pytest.approx(speed, abs=0.2)


def test_slow_car_gets_more_throttle_and_fast_car_less():
    assert drive(controller(), 2.5, 3).throttle > 0.3
    assert drive(controller(), 4.8, 3).throttle < 0.2


def test_trim_is_bounded_and_does_not_wind_up():
    control = controller()
    assert drive(control, 1.5, 60).throttle == pytest.approx(0.6)
    # A few seconds at high speed is enough to take the extra throttle off again.
    assert drive(control, 5.0, 5, start=60).throttle < 0.25


def test_stationary_car_gets_no_extra_throttle():
    assert drive(controller(), 0.0, 20).throttle == pytest.approx(0.25)
    # Stuck after a slow stretch: at most one throttle byte is kept.
    control = controller()
    drive(control, 1.5, 20)
    stuck = 1.5 * 20
    for i in range(130):
        command = control.compute(lane(stuck), W, H, timestamp=20 + i / 26)
    assert command.throttle <= 0.25 + 0.125 + 1e-9


def test_trim_fades_without_a_clear_estimate():
    control = controller()
    drive(control, 1.5, 20)
    rng = np.random.default_rng(1)
    for i in range(130):
        # One link only: too little to measure movement.
        z = rng.uniform(4.3, 5)
        points = [(W / 2, HORIZON * H + FOCAL * W / d) for d in (z, z + 0.5)]
        command = control.compute(LaneEstimate(points, 1, True), W, H, timestamp=20 + i / 26)
    assert command.throttle < 0.27


def test_lost_lane_stops_and_clears_the_trim():
    control = controller()
    drive(control, 1.5, 20)
    assert control.compute(LaneEstimate([], 0, False), W, H, timestamp=20.0) == STOP
    assert control.compute(lane(30), W, H, timestamp=20.5).throttle == pytest.approx(0.25)


def test_reset_and_a_restarted_clock_clear_the_trim():
    control = controller()
    drive(control, 1.5, 20)
    control.reset()
    assert control.speed_hold.trim == 0
    drive(control, 1.5, 20)
    assert control.compute(lane(0), W, H, timestamp=0.0).throttle == pytest.approx(0.25)


def test_off_or_without_time_matches_fixed_throttle():
    fixed = Controller(ControlConfig(algorithm="pursuit", turn_slowdown=0.6))
    assert drive(fixed, 1.5, 5).throttle == pytest.approx(0.25)
    assert controller().compute(lane(0), W, H) == fixed.compute(lane(0), W, H)


def test_extended_point_is_dropped():
    points = [(100, 340), (110, 300), (120, 260), (150, 230)]
    assert dashes_only(points) == points[1:]
    assert dashes_only(points[1:]) == points[1:]


def test_course_settings_stay_inside_the_approved_throttle():
    control = Controller(ControlConfig(**json.loads((CONFIG / "white_mat.json").read_text())["control"]))
    car = CarConfig.load(CONFIG / "car.white_mat.json")
    highest = control.config.max_throttle + control.config.speed_trim_up
    command = drive(control, 1.5, 60)
    assert command.throttle <= highest
    assert packet_for(command, car)[10] <= 152
