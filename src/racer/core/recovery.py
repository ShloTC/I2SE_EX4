"""Back up and turn when a corner is too tight for the car."""
from racer.core.models import ControlCommand, STOP

PAUSE = 5          # frames stopped before changing direction
BACK_AT_LEAST = 12  # frames, so the car gains room before trying again
BACK_AT_MOST = 32
SEEN = 3           # frames with a lane before driving on
TRIES = 3          # attempts before giving up
GOOD_FRAMES = 40   # driving frames after which the attempts count again
MIN_STEERING = 0.4  # only a hard turn counts as a corner


class Recovery:
    """Steps through stop, reverse, stop. The car swings its nose the way it was turning."""

    def __init__(self):
        self.active = False
        self._tries = self._good = 0

    def drove(self):
        """Call for every frame of normal driving."""
        self._good += 1
        if self._good >= GOOD_FRAMES:
            self._tries = 0

    def begin(self, last_steering):
        """Start backing up. False means the car should simply stop."""
        self._good = 0
        if self._tries >= TRIES or abs(last_steering) < MIN_STEERING:
            return False
        self._tries += 1
        self.active, self._frame, self._seen, self._ending = True, 0, 0, None
        # Backing up with opposite lock keeps turning the nose the same way.
        self._steering = -1.0 if last_steering > 0 else 1.0
        return True

    def step(self, lane_valid):
        """Command for this frame, or None once the car should give up."""
        self._frame += 1
        if self._ending is not None:
            self._ending += 1
            if self._ending > PAUSE:
                self.active = False
            return STOP
        if self._frame <= PAUSE:
            return STOP
        self._seen = self._seen + 1 if lane_valid else 0
        backed = self._frame - PAUSE
        if backed >= BACK_AT_LEAST and self._seen >= SEEN:
            self._ending = 0
            return STOP
        if backed > BACK_AT_MOST:
            self.active = False
            return None
        return ControlCommand(self._steering, 0.0, reverse=True)
