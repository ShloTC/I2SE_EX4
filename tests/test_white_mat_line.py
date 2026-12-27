"""Drive a simple model of the car through bends with the white mat settings."""
import math
from pathlib import Path

import pytest

from racer.config import load_components
from racer.core.models import LaneEstimate

CONFIG = Path(__file__).parents[1] / "config" / "white_mat.json"
STEP = 0.04  # seconds
DELAY = 7  # frames, about 0.28 s


def bend(side, radius=2.6, angle=2.4):
    """Points 0.1 apart: a straight, a bend to one side, and a straight."""
    x = z = heading = 0.0
    points = []
    turn_steps = round(angle * radius / 0.1)
    for i in range(60 + turn_steps + 80):
        points.append((x, z, heading))
        if 60 <= i < 60 + turn_steps:
            heading += side * 0.1 / radius
        x, z = x + 0.1 * math.sin(heading), z + 0.1 * math.cos(heading)
    return points


def drive(side, speed):
    """Largest distance of the car's rear axle from the dashes towards the inside."""
    track = bend(side)
    controller = load_components(CONFIG)[1]
    x = z = heading = 0.0
    commands = [0.0] * (DELAY + 1)
    nearest, inside = 0, 0.0
    while nearest < len(track) - 60:
        sin, cos = math.sin(heading), math.cos(heading)
        seen = []
        for px, pz, _ in track[nearest:nearest + 70:8]:
            dx, dz = px - x - 0.7 * sin, pz - z - 0.7 * cos
            right, forward = dx * cos - dz * sin, dx * sin + dz * cos
            if 1.43 < forward < 5.4 and abs(right) < 1.3 * forward:
                depth = 0.377 * 1280 / forward
                seen.append((640 + right * depth, 0.495 * 720 + depth))
        assert len(seen) >= 3, "lost the dashes"
        commands.append(controller.compute(LaneEstimate(seen, 1, True), 1280, 720).steering)
        curvature = 0.36 * math.tanh(1.6 * commands[-1 - DELAY]) / math.tanh(1.6)
        heading += curvature * speed * STEP
        x, z = x + speed * STEP * math.sin(heading), z + speed * STEP * math.cos(heading)
        nearest = min(range(nearest, min(nearest + 20, len(track))),
                      key=lambda i: math.hypot(track[i][0] - x, track[i][1] - z))
        px, pz, direction = track[nearest]
        right = (x - px) * math.cos(direction) - (z - pz) * math.sin(direction)
        inside = max(inside, side * right)
    return inside


@pytest.mark.parametrize("speed", [3, 4])
@pytest.mark.parametrize("side", [-1, 1])
def test_bends_do_not_cross_the_inner_edge(side, speed):
    # The inner edge is about 1.2 camera heights from the dashes in both
    # left and right bends, although the lane is lopsided on the straights.
    # Below about 2.5 heights a second this model still touches the inner edge.
    assert drive(side, speed) < 1.2
