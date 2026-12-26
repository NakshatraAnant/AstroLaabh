"""Runs the unchanged phone test while Android's own screenrecord films the screen, and writes down when each step began.

Usage: like run.py. Adds to --out: segments/*.mp4 and segments.json, which video-join.py turns into one film per part.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import run
from phone import Journal

HOLD = 2.0  # seconds that the result of a step stays on the screen
LENGTH = 170  # screenrecord stops after 180 seconds, so the next film starts before


class Camera(threading.Thread):
    def __init__(self, folder: Path):
        super().__init__(daemon=True)
        self.folder, self.films, self.ending, self.now = folder, [], threading.Event(), None
        folder.mkdir(parents=True, exist_ok=True)

    def run(self) -> None:
        while not self.ending.is_set():
            name = f"{len(self.films) + 1:03d}.mp4"
            film = {"file": name, "start": time.time()}
            self.now = subprocess.Popen(["adb", "shell", f"screenrecord --bit-rate 6000000 --time-limit {LENGTH} /data/local/tmp/{name}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.now.wait()
            film["end"] = time.time()
            self.films.append(film)
            threading.Thread(target=self.fetch, args=(name,)).start()  # the next film does not wait for the copy
            if film["end"] - film["start"] < 2:
                time.sleep(2)

    def fetch(self, name: str) -> None:
        time.sleep(4)
        subprocess.run(["adb", "pull", f"/data/local/tmp/{name}", str(self.folder / name)], capture_output=True, timeout=170)
        subprocess.run(["adb", "shell", f"rm -f /data/local/tmp/{name}"], capture_output=True, timeout=60)

    def finish(self) -> None:
        self.ending.set()
        self.join(LENGTH + 90)  # the last film runs to its own end: one that is interrupted cannot be read
        time.sleep(3)
        for t in threading.enumerate():
            if t is not threading.current_thread() and not t.daemon:
                t.join(180)


out = Path(sys.argv[sys.argv.index("--out") + 1])
steps: list[dict] = []
plain_step = Journal.step


@contextmanager
def filmed(self, title: str, vital: bool = False):
    row = {"part": self.area, "step": title, "start": time.time()}
    steps.append(row)
    try:
        with plain_step(self, title, vital) as note:
            yield note
    finally:
        row["ok"] = self.rows[-1]["ok"]
        time.sleep(HOLD)
        row["end"] = time.time()


Journal.step = filmed
subprocess.run(["adb", "shell", "settings put system show_touches 1; settings put system show_password 0"], check=False)  # fingers are visible, letters of passwords are not
camera = Camera(out / "segments")
camera.start()
try:
    code = run.main()
finally:
    camera.finish()
    (out / "segments.json").write_text(json.dumps({"films": camera.films, "steps": steps}, ensure_ascii=False, indent=1), encoding="utf-8")
sys.exit(code)
