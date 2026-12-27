"""Check reversing with the WHEELS OFF THE GROUND. Join the car's Wi-Fi first.

    .venv/bin/python scripts/test_reverse.py
"""
import socket
import time

from racer.adapters.wifi_car import CarConfig, packet_for
from racer.core.models import ControlCommand, STOP

config = CarConfig.load("config/car.hill.json")
if input("Are all wheels off the ground and clear of hands? Type yes: ").strip().lower() != "yes":
    raise SystemExit("Nothing was sent.")
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.connect((config.host, config.port))
if not sock.getsockname()[0].startswith("172.16.11."):
    raise SystemExit("Not on the car's Wi-Fi. Nothing was sent.")


def hold(name, command, seconds):
    print(name, flush=True)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        sock.send(packet_for(command, config))
        time.sleep(0.05)


try:
    hold("Stopped for 3 seconds", STOP, 3)
    hold("BACKWARDS for 1 second, wheels straight", ControlCommand(0, 0, reverse=True), 1)
    hold("Stopped", STOP, 2)
    hold("Forwards for 1 second", ControlCommand(0, 0.01), 1)
    hold("Stopped", STOP, 0.3)
    hold("BACKWARDS straight after forwards, wheels right", ControlCommand(1, 0, reverse=True), 1.3)
finally:
    for _ in range(20):
        try:
            sock.send(packet_for(STOP, config))
        except OSError as error:
            print("Could not send stop:", error)
        time.sleep(0.05)
    print("Done, stop sent.")
