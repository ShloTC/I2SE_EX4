import pytest

from racer.adapters.wifi_car import CarConfig, WifiCar, packet_for
from racer.core.models import ControlCommand, STOP


def test_packet_checksum_and_mapping():
    config = CarConfig()
    packet = packet_for(ControlCommand(0.5, 0.5), config)
    assert len(packet) == 16
    assert packet[9] == 160
    assert packet[10] == 133
    assert packet[14] == packet[9] ^ packet[10] ^ packet[11]


def test_stop_packet():
    config = CarConfig()
    packet = packet_for(STOP, config)
    assert packet[9] == config.steering_center
    assert packet[10] == config.throttle_stop


def test_throttle_start_skips_the_dead_zone():
    config = CarConfig(throttle_start=134)
    assert packet_for(STOP, config)[10] == 128
    assert packet_for(ControlCommand(0, 0.01), config)[10] == 134
    assert packet_for(ControlCommand(0, 1), config)[10] == 138


def test_car_cannot_start_unverified():
    with pytest.raises(PermissionError):
        WifiCar(CarConfig(), armed_by_user=True)
    with pytest.raises(PermissionError):
        WifiCar(CarConfig(safety_confirmed=True), armed_by_user=False)


@pytest.mark.parametrize("kwargs", [
    {"port": 0}, {"steering_left": -1}, {"throttle_forward": 128},
    {"frame_timeout": 0}, {"throttle_start": 128}, {"throttle_start": 139}, {"lane_hold_frames": 11}, {"stream": "http://example"},
])
def test_invalid_car_config(kwargs):
    with pytest.raises(ValueError):
        CarConfig(**kwargs)

