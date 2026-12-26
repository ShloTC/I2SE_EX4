import cv2
import numpy as np

from racer.core.models import ControlCommand, Frame, LaneEstimate


def draw_overlay(frame: Frame, lane: LaneEstimate, command: ControlCommand) -> np.ndarray:
    image = frame.image.copy()
    if len(lane.centerline) >= 2:
        points = np.array(lane.centerline, dtype=np.int32).reshape((-1, 1, 2))
        cv2.polylines(image, [points], False, (0, 255, 255) if lane.valid else (0, 0, 255), 2)
    wheel = 50 + 50 * command.steering
    speed = 100 * command.throttle
    label = f"Wheel {wheel:.1f}%  Speed cmd {speed:.1f}%"
    status = f"Lane {'OK' if lane.valid else 'LOST'}  Confidence {lane.confidence:.2f}  Frame {frame.index}"
    for i, text in enumerate((label, status)):
        pos = (8, 20 + 22 * i)
        cv2.putText(image, text, pos, cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(image, text, pos, cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
    return image

