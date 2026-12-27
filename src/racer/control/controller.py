import math
from dataclasses import dataclass

from racer.control.speed import SpeedHold, dashes_only
from racer.core.models import ControlCommand, LaneEstimate, STOP
from racer.vision.dark_dashes import to_floor


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


@dataclass(frozen=True)
class ControlConfig:
    max_throttle: float = 0.25
    position_gain: float = 1.6
    heading_gain: float = 1.2
    turn_slowdown: float = 0.75
    # "image" compares near and far image points. "pursuit" aims at a point on
    # the floor; its distances are in camera heights.
    algorithm: str = "image"
    lookahead: float = 2.2
    pursuit_gain: float = 1.3
    line_offset: float = 0.0  # drive this far right of the marking
    axle_back: float = 0.7  # rear axle behind the camera
    # Extra room on the inside of right bends, where the lane is narrowest.
    right_bend_offset: float = 0.0
    # The same for left bends, where the car cuts towards the inner edge.
    left_bend_offset: float = 0.0
    # Trim the throttle to hold these speeds, in camera heights per second.
    # Needs the pursuit algorithm. Off leaves the fixed throttle.
    speed_hold: bool = False
    speed_straight: float = 3.8
    speed_bend: float = 3.5
    speed_gain: float = 0.08
    speed_trim_down: float = 0.1
    speed_trim_up: float = 0.35
    speed_ease_off: float = 0.0  # throttle to drop at once when far too fast

    def __post_init__(self):
        if self.algorithm not in ("image", "pursuit"):
            raise ValueError("Unknown control algorithm")
        if not (0.5 <= self.lookahead <= 6 and 0 < self.pursuit_gain <= 5
                and -2 <= self.line_offset <= 2 and 0 <= self.axle_back <= 3
                and 0 <= self.right_bend_offset <= 1.5
                and 0 <= self.left_bend_offset <= 1.5):
            raise ValueError("Invalid pursuit settings")
        if not 0 <= self.max_throttle <= 1 or not 0 <= self.turn_slowdown <= 1:
            raise ValueError("Throttle and slowdown must be between 0 and 1")
        if self.position_gain < 0 or self.heading_gain < 0:
            raise ValueError("Gains must be nonnegative")
        if type(self.speed_hold) is not bool:
            raise ValueError("Speed hold must be true or false")
        if not (0.6 < self.speed_bend <= self.speed_straight <= 5 and 0 <= self.speed_gain <= 0.3
                and 0 <= self.speed_trim_down <= 0.5 and 0 <= self.speed_trim_up <= 0.5
                and 0 <= self.speed_ease_off <= 0.6):
            raise ValueError("Invalid speed settings")


def floor_path(lane, width, height):
    """Centerline as (right, forward) floor points, in camera heights."""
    return to_floor(lane.centerline, width, height)


def shift_path(points, offset):
    """Move a path sideways, to its right for a positive offset."""
    if len(points) < 2 or not offset:
        return points
    shifted = []
    for i, (x, z) in enumerate(points):
        (ax, az), (bx, bz) = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
        length = math.hypot(bx - ax, bz - az) or 1.0
        shifted.append((x + offset * (bz - az) / length, z - offset * (bx - ax) / length))
    return shifted


def point_at(points, distance):
    """First place where the path is the given distance from the origin."""
    previous = points[0]
    for point in points[1:]:
        r0, r1 = math.hypot(*previous), math.hypot(*point)
        if r0 <= distance <= r1:
            f = (distance - r0) / (r1 - r0) if r1 > r0 else 0.0
            return tuple(a + f * (b - a) for a, b in zip(previous, point))
        previous = point
    return min(points, key=lambda p: abs(math.hypot(*p) - distance))


class Controller:
    def __init__(self, config: ControlConfig | None = None):
        self.config = config or ControlConfig()
        c = self.config
        self.speed_hold = None
        if c.speed_hold and c.algorithm == "pursuit":
            self.speed_hold = SpeedHold(c.speed_straight, c.speed_bend, c.speed_gain,
                                        c.speed_trim_down, c.speed_trim_up, c.speed_ease_off)

    def reset(self):
        """Forget the previous run."""
        if self.speed_hold is not None:
            self.speed_hold.reset()

    def compute(self, lane: LaneEstimate, image_width: int, image_height: int | None = None,
                timestamp: float | None = None) -> ControlCommand:
        command = self._steer(lane, image_width, image_height)
        if self.speed_hold is None or timestamp is None or command.throttle <= 0:
            return command
        config = self.config
        bend = 0.0
        if config.turn_slowdown > 0:
            bend = clamp((1 - command.throttle / config.max_throttle) / config.turn_slowdown, 0.0, 1.0)
        dashes = to_floor(dashes_only(lane.centerline), image_width, image_height or image_width * 9 / 16)
        trim = self.speed_hold.update(dashes, bend, timestamp)
        # Below this the car sends byte 146, where it nearly stalled in bends.
        low = min(command.throttle, 0.07)
        return ControlCommand(command.steering, clamp(command.throttle + trim, low, 1.0))

    def _steer(self, lane: LaneEstimate, image_width: int, image_height: int | None) -> ControlCommand:
        if image_width <= 0:
            raise ValueError("Image width must be positive")
        if not lane.valid or len(lane.centerline) < 2:
            return STOP
        if self.config.algorithm == "pursuit":
            return self._pursue(floor_path(lane, image_width, image_height or image_width * 9 / 16))
        near_x = lane.centerline[0][0]
        far_x = lane.centerline[-1][0]
        position = (near_x - image_width / 2) / (image_width / 2)
        heading = (far_x - near_x) / (image_width / 2)
        steering = clamp(self.config.position_gain * position + self.config.heading_gain * heading, -1.0, 1.0)
        throttle = self.config.max_throttle * (1 - self.config.turn_slowdown * abs(steering))
        return ControlCommand(steering, clamp(throttle, 0.0, 1.0))

    def _pursue(self, points) -> ControlCommand:
        if len(points) < 2:
            return STOP
        config = self.config
        (ax, az), (bx, bz) = points[-2], points[-1]
        bend = clamp(math.atan2(bx - ax, bz - az) / math.radians(70), -1.0, 1.0)
        offset = (config.line_offset - config.right_bend_offset * max(bend, 0.0)
                  + config.left_bend_offset * max(-bend, 0.0))
        path = [(x, z + config.axle_back) for x, z in shift_path(points, offset)]
        x, z = point_at(path, config.lookahead + config.axle_back)
        curvature = 2 * x / max(0.5, x * x + z * z)
        steering = clamp(config.pursuit_gain * curvature, -1.0, 1.0)
        # Slow for the bend ahead as well as the current turn.
        (ax, az), (bx, bz) = path[-2], path[-1]
        ahead = min(1.0, abs(math.atan2(bx - ax, bz - az)) / math.radians(70))
        throttle = config.max_throttle * (1 - config.turn_slowdown * max(abs(steering), ahead))
        return ControlCommand(steering, clamp(throttle, 0.0, 1.0))
