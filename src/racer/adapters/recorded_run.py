"""Play a recorded run at the speed it really happened."""
import csv
from pathlib import Path

from racer.adapters.video_file import VideoFileSource
from racer.core.models import Frame


class RecordedRun(VideoFileSource):
    """A run's original.mp4, timed by the commands.csv next to it if there is one."""

    def __init__(self, path):
        super().__init__(path)
        self._times = []
        log = Path(path).resolve().parent / "commands.csv"
        if log.is_file():
            with log.open(newline="", encoding="utf-8") as handle:
                times = [float(row["time"]) for row in csv.DictReader(handle)]
            self._times = [time - times[0] for time in times]

    def read(self) -> Frame | None:
        frame = super().read()
        if frame is not None and frame.index < len(self._times):
            frame.timestamp = self._times[frame.index]
        return frame
