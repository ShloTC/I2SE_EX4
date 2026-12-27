import threading
import time

from racer.control.controller import Controller
from racer.core.models import ControlCommand, STOP
from racer.core.recovery import Recovery
from racer.recording.recorder import AsyncRecorder
from racer.vision.lane_detector import LaneDetector
from racer.vision.overlay import draw_overlay


def run_session(source, vehicle, output, stop_event: threading.Event,
                detector: LaneDetector, controller: Controller, seconds=None,
                realtime=False, on_frame=None):
    """Process a source. A vehicle is present only in closed-loop modes.

    The caller owns source/vehicle cleanup, even if recorder creation fails.
    """
    recorder = None
    started = False
    start = drive_start = time.monotonic()
    invalid = 0
    held = 0
    consecutive_invalid = 0
    last_valid_command = None
    recovery = Recovery()
    reason = "end of source"
    try:
        controller.reset()
        recorder = AsyncRecorder(output, source.fps, live=vehicle is not None)
        while not stop_event.is_set():
            if seconds is not None and vehicle is not None and time.monotonic() - drive_start >= seconds:
                reason = "time limit"
                break
            frame = source.read()
            if frame is None:
                if stop_event.is_set():
                    reason = "operator stop"
                elif getattr(source, "episode_ended", False):
                    reason = "simulator episode ended"
                break
            if seconds is not None and vehicle is None and frame.timestamp >= seconds:
                reason = "time limit"
                break
            if realtime and vehicle is None:
                delay = start + frame.timestamp - time.monotonic()
                if delay > 0 and stop_event.wait(delay):
                    break
            lane = detector.detect(frame)
            command = controller.compute(lane, frame.image.shape[1], frame.image.shape[0],
                                         timestamp=frame.timestamp)
            if not lane.valid:
                invalid += 1
                consecutive_invalid += 1
            else:
                consecutive_invalid = 0
            info = dict(getattr(source, "info", {}) or {})
            if vehicle is not None:
                if recovery.active:
                    command = recovery.step(lane.valid)
                    if command is None:
                        command = STOP
                        reason = "lane lost"
                        vehicle.stop()
                    else:
                        vehicle.apply(command)
                        consecutive_invalid = 0
                elif not lane.valid:
                    budget = getattr(vehicle, "lane_hold_frames", 0)
                    if started and last_valid_command is not None and consecutive_invalid <= budget:
                        # Continue briefly at reduced throttle using the last valid
                        # steering command. The car does this only if configured.
                        command = ControlCommand(last_valid_command.steering,
                            min(last_valid_command.throttle, 0.10) *
                            (1 - (consecutive_invalid - 1) / (budget + 1)))
                        vehicle.apply(command)
                        held += 1
                    elif (started and last_valid_command is not None and getattr(vehicle, "can_reverse", False)
                          and recovery.begin(last_valid_command.steering)):
                        command = recovery.step(False)
                        vehicle.apply(command)
                        consecutive_invalid = 0
                    else:
                        reason = "lane lost"
                        vehicle.stop()
                else:
                    if not started:
                        vehicle.start()
                        started = True
                        # Waiting for the camera does not use up the time limit.
                        drive_start = time.monotonic()
                    vehicle.apply(command)
                    last_valid_command = command
                    recovery.drove()
            overlay = draw_overlay(frame, lane, command)
            # The command and telemetry belong to the frame before the next step.
            recorder.write(frame, overlay, command, lane, info)
            if on_frame:
                on_frame(overlay, recorder.count, lane.valid, frame=frame, lane=lane, command=command)
            if reason == "lane lost":
                break
        else:
            reason = "operator stop"
    except BaseException as exc:
        reason = f"error: {type(exc).__name__}: {exc}"
        raise
    finally:
        # Stop motion before writing the summary or releasing video files.
        try:
            if vehicle is not None:
                vehicle.stop()
        finally:
            try:
                if recorder is not None:
                    recorder.close()
                    recorder.summary({"frames": recorder.count, "invalid_frames": invalid,
                                      "sim_hold_frames": held,
                                      "elapsed_seconds": round(time.monotonic() - start, 3),
                                      "reason": reason, "recording_fps": source.fps})
            finally:
                if vehicle is not None and vehicle is not source:
                    vehicle.close()
                source.close()
    return reason

