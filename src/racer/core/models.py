from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass
class Frame:
    image: NDArray[np.uint8]  # OpenCV BGR image
    index: int
    timestamp: float  # seconds in the source's time base


@dataclass
class LaneEstimate:
    centerline: list[tuple[float, float]]  # near to far, image x/y
    confidence: float
    valid: bool

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("Confidence must be between 0 and 1")
        if self.valid and len(self.centerline) < 2:
            raise ValueError("A valid lane needs at least two points")


@dataclass(frozen=True)
class ControlCommand:
    steering: float  # -1 left, 0 straight, +1 right
    throttle: float  # 0 off, 1 maximum forward command
    reverse: bool = False  # back up gently at a fixed speed; throttle must be 0

    def __post_init__(self) -> None:
        if not -1.0 <= self.steering <= 1.0:
            raise ValueError("Steering must be between -1 and 1")
        if not 0.0 <= self.throttle <= 1.0:
            raise ValueError("Throttle must be between 0 and 1")
        if self.reverse and self.throttle:
            raise ValueError("Reverse uses a fixed speed")


STOP = ControlCommand(0.0, 0.0)

