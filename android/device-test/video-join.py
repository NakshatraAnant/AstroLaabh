"""Joins the films of one part. The film runs in real time: nothing is cut or sped up. Where one film of the phone ended and the next began, the last picture stays."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

out, name = Path(sys.argv[1]), sys.argv[2]
found = json.loads((out / "segments.json").read_text("utf-8"))


def readable(film: dict) -> bool:
    place = out / "segments" / film["file"]
    seen = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets,duration", "-of", "csv=p=0", str(place)], check=False, capture_output=True, text=True)
    good = place.is_file() and seen.returncode == 0 and seen.stdout.strip() != ""
    print(film["file"], f"{film['end'] - film['start']:.1f} s", place.stat().st_size if place.is_file() else "missing", seen.stdout.strip(), seen.stderr.strip()[-200:], flush=True)
    if not good:
        print(f"::warning title={name} {film['file']}::This film cannot be read ({film['end'] - film['start']:.0f} s). {seen.stderr.strip()[-200:]}")
    return good


films, ready = [f for f in found["films"] if readable(f)], []
if not films:
    raise SystemExit("No film was recorded")
finish = max(s["end"] for s in found["steps"])
lost = [f for f in found["films"] if f not in films]  # the last picture before stays for as long as these would have lasted
if films[-1]["end"] < finish:
    print(f"::error title={name}::{len(films)} of {len(found['films'])} films can be read, and the last one ends {films[-1]['end'] - finish:.0f} s after the last step")
    raise SystemExit(1)
films[-1]["end"] = min(films[-1]["end"], finish + 1)
began = films[0]["start"]
for n, film in enumerate(films):
    end = films[n + 1]["start"] if n + 1 < len(films) else film["end"]
    long, target = end - film["start"], out / "segments" / f"r{film['file']}"
    made = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out / "segments" / film["file"]), "-an", "-vf", f"fps=30,scale=720:1600:force_original_aspect_ratio=decrease,pad=720:1600:(ow-iw)/2:(oh-ih)/2,setsar=1,tpad=stop_mode=clone:stop_duration={long:.3f}",
                           "-t", f"{long:.3f}", "-c:v", "libx264", "-crf", "21", "-preset", "medium", "-pix_fmt", "yuv420p", "-video_track_timescale", "30000", str(target)], check=False, capture_output=True, text=True)
    if made.returncode:
        print(f"::error title={name} {film['file']}::{' '.join(made.stderr.split())[-600:]}")
        raise SystemExit(1)
    ready.append(target)
(out / "list.txt").write_text("".join(f"file '{r.resolve()}'\n" for r in ready))
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(out / "list.txt"), "-c", "copy", "-movflags", "+faststart", str(out / f"{name}.mp4")], check=True)


def clock(seconds: float) -> str:
    s = max(0.0, seconds)
    return f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{s % 60:06.3f}"


with (out / f"{name}-timeline.csv").open("w", newline="", encoding="utf-8") as fh:
    table = csv.writer(fh)
    table.writerow(["film", "start", "end", "seconds", "step", "test_passed", "filmed"])
    for s in found["steps"]:
        table.writerow([f"{name}.mp4", clock(s["start"] - began), clock(s["end"] - began), f"{s['end'] - s['start']:.1f}", s["step"], "yes" if s.get("ok") else "NO", "NOT COMPLETELY" if any(f["start"] < s["end"] and f["end"] > s["start"] for f in lost) else "yes"])
for f in [*(out / "segments").glob("*"), out / "list.txt", out / "segments.json"]:
    f.unlink()
(out / "segments").rmdir()
