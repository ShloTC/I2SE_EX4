from dataclasses import dataclass

from racer.core.models import ControlCommand, LaneEstimate, STOP


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


@dataclass(frozen=True)
class ControlConfig:
    max_throttle: float = 0.25
    position_gain: float = 1.6
    heading_gain: float = 1.2
    turn_slowdown: float = 0.75

    def __post_init__(self):
        if not 0 <= self.max_throttle <= 1 or not 0 <= self.turn_slowdown <= 1:
            raise ValueError("Throttle and slowdown must be between 0 and 1")
        if self.position_gain < 0 or self.heading_gain < 0:
            raise ValueError("Gains must be nonnegative")


class Controller:
    def __init__(self, config: ControlConfig | None = None):
        self.config = config or ControlConfig()

    def compute(self, lane: LaneEstimate, image_width: int) -> ControlCommand:
        if image_width <= 0:
            raise ValueError("Image width must be positive")
        if not lane.valid or len(lane.centerline) < 2:
            return STOP
        near_x = lane.centerline[0][0]
        far_x = lane.centerline[-1][0]
        position = (near_x - image_width / 2) / (image_width / 2)
        heading = (far_x - near_x) / (image_width / 2)
        steering = clamp(self.config.position_gain * position + self.config.heading_gain * heading, -1.0, 1.0)
        throttle = self.config.max_throttle * (1 - self.config.turn_slowdown * abs(steering))
        return ControlCommand(steering, clamp(throttle, 0.0, 1.0))

