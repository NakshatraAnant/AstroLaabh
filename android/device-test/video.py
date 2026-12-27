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


def ask(*command: str, seconds: float = 60) -> str | None:
    """What adb answers, or nothing while the phone cannot be reached."""
    try:
        done = subprocess.run(["adb", *command], capture_output=True, timeout=seconds, text=True)
    except subprocess.TimeoutExpired:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


class Camera(threading.Thread):
    """One film after the other. Each runs on the phone by itself, so a broken connection does not end it, and is copied before anything else goes on."""

    def __init__(self, folder: Path):
        super().__init__(daemon=True)
        self.folder, self.films, self.ending, self.copies = folder, [], threading.Event(), []
        folder.mkdir(parents=True, exist_ok=True)

    def run(self) -> None:
        while not self.ending.is_set():
            name = f"{len(self.films) + 1:03d}.mp4"
            film = {"file": name, "start": time.time()}
            ask("shell", f"setsid nohup screenrecord --bit-rate 6000000 --time-limit {LENGTH} /data/local/tmp/{name} > /dev/null 2>&1 < /dev/null &")
            time.sleep(1)
            while time.time() - film["start"] < LENGTH + 60 and ask("shell", "pidof screenrecord || echo none") != "none":
                time.sleep(0.4)
            film["end"] = time.time()
            self.films.append(film)
            copy = threading.Thread(target=self.fetch, args=(name,), daemon=False)  # a thread started here would otherwise end with the program
            self.copies.append(copy)
            copy.start()

    def fetch(self, name: str) -> None:
        for _ in range(8):
            time.sleep(2)
            ask("pull", f"/data/local/tmp/{name}", str(self.folder / name), seconds=170)
            size = ask("shell", f"stat -c %s /data/local/tmp/{name}")
            if size and (self.folder / name).is_file() and str((self.folder / name).stat().st_size) == size:
                ask("shell", f"rm -f /data/local/tmp/{name}")
                return
        print(f"::warning::The film {name} could not be copied", flush=True)

    def finish(self) -> None:
        self.ending.set()
        self.join(LENGTH + 90)  # the last film runs to its own end: one that is interrupted cannot be read
        for copy in self.copies:
            copy.join(400)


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
