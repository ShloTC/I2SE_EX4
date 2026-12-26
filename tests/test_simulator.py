import numpy as np
import pytest

from racer.adapters.donkey_sim import DonkeySimulator
from racer.core.models import ControlCommand


class FakeEnv:
    def __init__(self):
        self.actions = []
        self.closed = False

    def reset(self):
        return np.array([[[255, 0, 0]]], dtype=np.uint8), {}

    def step(self, action):
        self.actions.append(action.copy())
        return np.zeros((1, 1, 3), np.uint8), 0, False, False, {"cte": 0.2}

    def close(self):
        self.closed = True


def test_simulator_adapter():
    env = FakeEnv()
    sim = DonkeySimulator(env=env)
    frame = sim.read()
    assert frame.image[0, 0].tolist() == [0, 0, 255]
    sim.start()
    sim.apply(ControlCommand(-0.2, 0.3))
    assert env.actions[0] == pytest.approx([-0.2, 0.3])
    assert sim.read().index == 1
    sim.close()
    assert env.actions[-1] == pytest.approx([0, 0])
    assert env.closed


def test_simulator_requires_start():
    sim = DonkeySimulator(env=FakeEnv())
    with pytest.raises(RuntimeError):
        sim.apply(ControlCommand(0, 0))
    sim.close()

