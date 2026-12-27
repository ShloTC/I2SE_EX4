"""A slow climb followed by an easy stretch must not launch the car."""
from collections import deque

import numpy as np
import pytest

from racer.adapters.wifi_car import CarConfig, packet_for
from racer.config import load_components
from racer.core.models import ControlCommand
from racer.control.speed import SpeedHold


def peak_after_climb(ease_off):
    config = load_components("config/hill.json")[1].config
    car = CarConfig.load("config/car.hill.json")
    hold = SpeedHold(config.speed_straight, config.speed_bend, config.speed_gain,
                     config.speed_trim_down, config.speed_trim_up, ease_off)
    base, speed, driven, peak, slowest = config.max_throttle, 0.5, 0.0, 0.0, 9.0
    sent = deque([148] * 7)  # frames of delay
    for i in range(450):
        now = i / 25
        dashes = np.arange(1.45, 5.4, 0.01)
        dashes = [(0.0, z) for z in np.arange(1.45 + (-driven - 1.45) % 0.89, 5.4, 0.89)]
        trim = hold.update(dashes, 0.0, now)
        throttle = min(1.0, max(0.07, base + trim))
        sent.append(packet_for(ControlCommand(0, throttle), car)[10])
        load = 146.6 if 2 < now < 10 else 142.5  # climb, then flat
        speed += (max(0.0, 0.95 * (sent.popleft() - load)) - speed) * 0.12
        driven += speed / 25
        if now > 10:
            peak = max(peak, speed)
        if now > 12:
            slowest = min(slowest, speed)
    return peak, slowest


def test_eases_off_after_a_climb_without_stalling():
    before, _ = peak_after_climb(0.0)
    after, slowest = peak_after_climb(load_components("config/hill.json")[1].config.speed_ease_off)
    assert after < before - 0.7  # model speeds, not measured ones
    assert slowest > 1.2


def test_off_by_default():
    assert load_components("config/white_mat.steady.json")[1].speed_hold.ease_off == 0


@pytest.mark.parametrize("value", [-0.1, 0.7])
def test_invalid(value):
    from racer.control.controller import ControlConfig
    with pytest.raises(ValueError):
        ControlConfig(speed_ease_off=value)
