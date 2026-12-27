import argparse
import csv
import os
import threading
import uuid
from datetime import datetime
from pathlib import Path

import cv2

from racer.adapters.donkey_sim import DonkeySimulator
from racer.adapters.recorded_run import RecordedRun
from racer.adapters.video_file import VideoFileSource
from racer.adapters.wifi_car import CarConfig, WifiCar
from racer.config import load_components
from racer.core.pipeline import run_session
from racer.web.server import RunManager, make_server


def output_path(base):
    return Path(base) / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6])


def recorded_seconds(path):
    """Length of a recorded run from the log beside it, or None without one."""
    try:
        with (Path(path).resolve().parent / "commands.csv").open(newline="", encoding="utf-8") as handle:
            times = [float(row["time"]) for row in csv.DictReader(handle)]
        return round(times[-1] - times[0], 1) or None
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None


def make_run(args, mode):
    detector, controller = load_components(args.config)
    if mode == "video" and not args.video:
        raise ValueError("Video mode needs a video path")
    if mode == "car" and (not args.arm or not args.car_config):
        raise ValueError("Car mode needs --car-config and --arm")

    def run(event, on_frame=None):
        if event.is_set():
            return "operator stop"
        vehicle = None
        if mode == "video":
            source = (RecordedRun if getattr(args, "recorded_run", False) else VideoFileSource)(args.video)
        elif mode == "sim":
            source = vehicle = DonkeySimulator(args.exe, args.env)
        else:
            source = vehicle = WifiCar(CarConfig.load(args.car_config), armed_by_user=args.arm, cancel=event)
        return run_session(source, vehicle, output_path(args.output), event, detector, controller,
                           seconds=args.seconds, realtime=args.realtime, on_frame=on_frame)
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description="RC racing baseline")
    parser.add_argument("mode", choices=["video", "sim", "car", "serve"])
    parser.add_argument("--video", help="Input video path")
    parser.add_argument("--exe", help="Path to Donkey simulator executable")
    parser.add_argument("--env", default="donkey-generated-track-v0")
    parser.add_argument("--config", help="Vision/control JSON configuration")
    parser.add_argument("--car-config", help="Verified physical car JSON configuration")
    parser.add_argument("--arm", action="store_true", help="Allow physical car commands")
    parser.add_argument("--output", default="runs", help="Parent directory for new runs")
    parser.add_argument("--seconds", type=float, default=None)
    parser.add_argument("--realtime", action="store_true", help="Pace video playback to source timestamps")
    parser.add_argument("--serve-mode", choices=["video", "sim", "car"], default="video")
    parser.add_argument("--replay", help="Recorded video the web page can replay")
    parser.add_argument("--host", default="127.0.0.1", help="Web bind address")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    mode = args.serve_mode if args.mode == "serve" else args.mode
    if args.seconds is not None and args.seconds <= 0:
        parser.error("--seconds must be positive")
    if args.seconds is None and mode != "video":
        args.seconds = 60
    # Avoid OpenCV creating a large thread pool on small images.
    cv2.setNumThreads(1)
    try:
        run = make_run(args, mode)
        if args.mode == "serve":
            replay = None
            if args.replay:
                replay_args = argparse.Namespace(**{**vars(args), "video": args.replay, "recorded_run": True, "realtime": True,
                                                    "seconds": None, "output": str(Path(args.output) / "replays")})
                replay = make_run(replay_args, "video")
            manager = RunManager(run, replay, limit=args.seconds,
                                 replay_limit=recorded_seconds(args.replay) if args.replay else None,
                                 car_host=CarConfig.load(args.car_config).host if mode == "car" else None)
            server = make_server((args.host, args.port), os.environ.get("RACER_WEB_TOKEN", ""), manager)
            print(f"Web UI: http://{args.host}:{args.port} (token required)", flush=True)
            try:
                server.serve_forever()
            finally:
                manager.stop()
                manager.wait(10)
                server.server_close()
        else:
            print(f"Run finished: {run(threading.Event())}")
            print(f"Results are under {args.output}")
    except KeyboardInterrupt:
        print("Stopped.")
    except (OSError, ValueError, RuntimeError, TypeError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()

