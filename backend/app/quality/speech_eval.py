"""Measures the speech pipeline against recordings whose exact words, speakers and times are known.

    python -m app.quality.speech_eval --model hinglish-apex
    python -m app.quality.speech_eval --folder my-recordings     # own authorised recordings, see below
    python -m app.quality.speech_eval --folder ../datasets/audio/long --minutes 59     # time and memory at the length limit

For own recordings put `name.mp3` next to `name.txt` with the correct words. Lines may start with a speaker and a
colon. Word errors, details and speed are then measured; times and speakers only when a label file exists.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import statistics
import tempfile
import threading
import time
import wave
from pathlib import Path

import numpy as np

from ..core.config import PROJECT_ROOT, get_settings
from ..domain import glossary as g
from ..domain import slots
from ..services import audio, speech
from ..services.extraction import ExtractionError

SOUNDS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".mp4", ".mov", ".webm", ".mkv", ".amr", ".avi", ".wma"}
_ROMAN = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ", "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h l".split(), strict=True))
_SIGNS = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "े": "e", "ै": "e", "ो": "o", "ौ": "o", "ृ": "ri", "ं": "n", "ँ": "n", "ः": "", "़": "", "ॉ": "o", "ॅ": "e"}
_VOWELS = {"अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ए": "e", "ऐ": "e", "ओ": "o", "औ": "o", "ऋ": "ri", "ऑ": "o", "ऍ": "e"}


def roman(word: str) -> str:
    """Devanagari in Latin letters, close enough to compare two spellings of the same word."""
    out = []
    for i, c in enumerate(word):
        following = word[i + 1] if i + 1 < len(word) else ""
        if c in _ROMAN:
            out.append(_ROMAN[c] + ("" if following in _SIGNS and following not in "ंँः़" or following == "्" or not following else "a"))
        else:
            out.append(_SIGNS.get(c, _VOWELS.get(c, "" if c == "्" else c)))
    return "".join(out)


def plain(text: str) -> list[str]:
    return re.findall(r"[\u0900-\u097f]+|[\w']+", re.sub(r"(?<=\d)[.,](?=\d)", "", text.lower().replace("’", "'")))


def heard_as(text: str) -> list[str]:
    """Words by sound, with numbers as digits, so 'chaahie' equals 'chahiye' and 'five point two five' equals '5.25'."""
    low = text.lower()
    for value, start, end in sorted(g.numbers(low), key=lambda x: -x[1]):
        low = f"{low[:start]} {value:g} {low[end:]}"
    out = []
    for word in re.findall(r"\d+(?:\.\d+)?|[\u0900-\u097f]+|[^\W\d_]+", low):
        if not word[0].isdigit():
            word = g.fold(roman(word) if re.search(r"[\u0900-\u097f]", word) else word)
            word = re.sub(r"(?<=[aeiou])h(?=[^aeiou]|$)|(?<=[aeiou])[yv](?=[aeiou])|w|(?<=.)a$|(?<=[a-z])n$", lambda m: "v" if m.group() == "w" else "", word) or word
        out.append(word)
    return out


def errors(truth: list[str], said: list[str]) -> int:
    row = np.arange(len(said) + 1)
    for i, a in enumerate(truth, 1):
        previous, row[0] = row[0], i
        for j, b in enumerate(said, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (a != b))
    return int(row[-1])


def details(text: str) -> list[tuple[str, str]]:
    """What must not go wrong: gemstones, weights, prices, fingers, days, metals, repetitions."""
    found = [(s.attribute, f"{s.value:g}" if isinstance(s.value, float) else str(s.value)) for s in slots.extract(text)] + [("gemstone", k) for k in g.keys("gemstone", text)]
    return [(a, v) for a, v in found if a not in ("mantra", "nature")]


class Memory:
    """Highest memory use of this process while something runs."""

    def __enter__(self) -> Memory:
        self.peak, self._stop = 0, threading.Event()
        self._thread = threading.Thread(target=self._watch, daemon=True)
        self._thread.start()
        return self

    def _watch(self) -> None:
        while not self._stop.is_set():
            self.peak = max(self.peak, used_mb())
            self._stop.wait(0.25)

    def __exit__(self, *_) -> None:
        self._stop.set()
        self._thread.join()


def used_mb() -> int:
    if os.name != "nt":
        found = re.search(r"VmRSS:\s+(\d+)", Path("/proc/self/status").read_text())
        return int(found.group(1)) >> 10 if found else 0
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in ("peak", "now", "a", "b", "c", "d", "pagefile", "peak_pagefile")]

    counters = Counters()
    counters.size = ctypes.sizeof(Counters)
    read = ctypes.windll.psapi.GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    return counters.pagefile >> 20 if read(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.size) else 0


def measure(file: Path, labels: dict, model: str, people: int | None = None) -> dict:
    settings = get_settings()
    started = time.monotonic()
    with Memory() as memory, audio.open_recording(file, max_seconds=settings.max_recording_minutes * 60, temp_dir=settings.temp_dir) as recording:
        seconds = recording.seconds
        found, how = speech.transcribe(recording, model=model, speakers=people)
    took = time.monotonic() - started
    lines, items = labels["lines"], found.items
    clear = [l for l in lines if not l.get("unclear")]
    timed = all("start" in l for l in lines)

    def near(l: dict) -> str:
        return " ".join(i.text for i in items if i.end_ms / 1000 > l["start"] - 0.3 and i.start_ms / 1000 < l["end"] + 0.3)

    # Words that were hard to hear on purpose are judged by the flag, not by the words.
    skip = [(l["start"], l["end"]) for l in lines if l.get("unclear")] if timed else []
    said = " ".join(i.text for i in items if not any(min(i.end_ms / 1000, b) - max(i.start_ms / 1000, a) > 0.5 * (i.end_ms - i.start_ms) / 1000 for a, b in skip) and i.text != speech.UNCLEAR)
    truth = " ".join(l["text"] for l in clear)
    a, b, c, d = plain(truth), plain(said), heard_as(truth), heard_as(said)
    wanted, kept = details(truth), details(said)
    missing, extra = list(wanted), []
    for x in kept:
        missing.remove(x) if x in missing else extra.append(x)
    out = {
        "id": labels["id"], "title": labels.get("title"), "seconds": round(seconds, 1), "words": len(a), "strict_errors": errors(a, b), "sound_errors": errors(c, d), "details": len(wanted), "details_missing": [" ".join(x) for x in missing],
        "details_extra": [" ".join(x) for x in extra if x not in wanted], "processing_seconds": round(took, 1), "memory_mb": memory.peak, "warnings": [n["code"] for n in found.quality.get("notes", []) if n["severity"] == "warning"], "timings": how["timings"],
        "transcript": [{"speaker": i.speaker, "start": i.start_ms / 1000, "end": i.end_ms / 1000, "confidence": i.confidence, "flags": i.flags, "text": i.text} for i in items],
    }
    if timed:
        out |= _speakers(lines, items) | {"times": _times(lines, items)}
        hard = [l for l in lines if l.get("unclear")]
        flagged = [i for i in items if "unclear" in i.flags]
        out["unclear_total"], out["unclear_found"] = len(hard), sum(any(i.end_ms / 1000 > l["start"] and i.start_ms / 1000 < l["end"] for i in flagged) for l in hard)
        out["clear_total"], out["clear_flagged"] = len(clear), sum(any(min(i.end_ms / 1000, l["end"]) - max(i.start_ms / 1000, l["start"]) > 0.5 * (l["end"] - l["start"]) for i in flagged) for l in clear)
    return out


def _speakers(lines: list[dict], items: list) -> dict:
    """Share of the speaking time given to the right person, with the best matching of numbers to people."""
    step, real, given = 0.1, {}, {}
    for l in lines:
        for t in range(int(l["start"] / step) + 1, int(l["end"] / step)):
            real.setdefault(t, set()).add(l["speaker"])
    for i in items:
        for t in range(int(i.start_ms / 1000 / step), int(i.end_ms / 1000 / step)):
            given[t] = i.speaker
    alone = [t for t, who in real.items() if len(who) == 1 and given.get(t)]
    people, labels = sorted({l["speaker"] for l in lines}), sorted({i.speaker for i in items if i.speaker})
    best = 0
    for order in itertools.permutations(people + [None] * max(0, len(labels) - len(people)), len(labels)):
        names = dict(zip(labels, order, strict=True))
        best = max(best, sum(names[given[t]] in real[t] for t in alone))
    return {"speakers": len(people), "speakers_found": len(labels), "speaker_right": best, "speaker_checked": len(alone), "speaker_uncertain": sum("speaker_uncertain" in i.flags or "speaker_unknown" in i.flags for i in items)}


def _times(lines: list[dict], items: list) -> list[float]:
    """Difference between the labelled start of a line and the start of the nearest passage of the transcript."""
    starts = [i.start_ms / 1000 for i in items]
    return [round(min(abs(s - l["start"]) for s in starts), 2) for l in lines if not l.get("unclear")] if starts else []


def load(folder: Path) -> list[tuple[Path, dict]]:
    out = []
    for file in sorted(f for f in folder.iterdir() if f.suffix.lower() in SOUNDS):
        labels, words = file.with_suffix(".json"), file.with_suffix(".txt")
        if labels.is_file():
            out.append((file, json.loads(labels.read_text(encoding="utf-8"))))
        elif words.is_file():
            out.append((file, {"id": file.stem, "lines": [{"text": re.sub(r"^[^:]{1,30}:\s*", "", l)} for l in words.read_text(encoding="utf-8").splitlines() if l.strip()]}))
    return out


def repeated(file: Path, labels: dict, minutes: float, folder: Path) -> tuple[Path, dict]:
    """The same recording again and again until it is this long. This shows what length does to time, memory and time marks."""
    with audio.open_recording(file, max_seconds=get_settings().max_recording_minutes * 60, temp_dir=get_settings().temp_dir) as recording:
        once = (np.clip(recording.samples(), -1, 1) * 32767).astype("<i2")
    long, seconds = folder / f"{file.stem}-{minutes:g}-minutes.wav", len(once) / audio.RATE
    whole = np.resize(once, int(minutes * 60 * audio.RATE))
    with wave.open(str(long), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(audio.RATE)
        out.writeframes(whole.tobytes())
    lines = [l | {"start": l["start"] + n * seconds, "end": l["end"] + n * seconds} for n in range(int(minutes * 60 / seconds) + 1) for l in labels["lines"]]
    return long, labels | {"id": f"{labels['id']}, {minutes:g} min", "lines": [l for l in lines if l["end"] < minutes * 60]}


def summary(results: list[dict]) -> dict:
    def share(a: str, b: str) -> float | None:
        total = sum(r.get(b, 0) for r in results)
        return round(100 * sum(r.get(a, 0) for r in results) / total, 1) if total else None

    times = sorted(t for r in results for t in r.get("times", []))
    wanted = sum(r["details"] for r in results)
    return {
        "recordings": len(results), "minutes": round(sum(r["seconds"] for r in results) / 60, 1), "word_error_rate": share("strict_errors", "words"), "word_error_rate_by_sound": share("sound_errors", "words"),
        "details_kept_percent": round(100 * (1 - sum(len(r["details_missing"]) for r in results) / wanted), 1) if wanted else None, "details_total": wanted, "details_not_said": sum(len(r["details_extra"]) for r in results),
        "speaker_right_percent": share("speaker_right", "speaker_checked"), "speaker_count_right": sum(r.get("speakers") == r.get("speakers_found") for r in results if "speakers" in r), "start_error_median_s": statistics.median(times) if times else None,
        "start_error_p90_s": times[int(len(times) * 0.9)] if times else None, "unclear_found_percent": share("unclear_found", "unclear_total"), "clear_flagged_percent": share("clear_flagged", "clear_total"),
        "real_time_factor": round(sum(r["processing_seconds"] for r in results) / sum(r["seconds"] for r in results), 2), "peak_memory_mb": max(r["memory_mb"] for r in results),
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", default=speech.standard(), choices=list(speech.MODELS))
    p.add_argument("--folder", type=Path, default=PROJECT_ROOT / "datasets/audio")
    p.add_argument("--only", nargs="*")
    p.add_argument("--tell-speakers", action="store_true", help="give the number of speakers, as a person can in the app")
    p.add_argument("--minutes", type=float, help="repeat each recording until it is this long")
    p.add_argument("--save", type=Path)
    a = p.parse_args()
    results = []
    temporary = tempfile.TemporaryDirectory(prefix="long-")
    for file, labels in load(a.folder):
        if a.only and labels["id"] not in a.only:
            continue
        if a.minutes:
            file, labels = repeated(file, labels, a.minutes, Path(temporary.name))
        try:
            r = measure(file, labels, a.model, labels.get("speakers") if a.tell_speakers else None)
        except ExtractionError as exc:
            print(f"{labels['id']}: could not be processed: {exc.message}")
            continue
        results.append(r)
        print(f"{r['id']}  {r['seconds']:>6} s  word errors {r['strict_errors']}/{r['words']}, by sound {r['sound_errors']}  details lost {r['details_missing'] or '-'}  not said {r['details_extra'] or '-'}  "
              f"speakers {r.get('speakers_found', '?')}/{r.get('speakers', '?')} {100 * r.get('speaker_right', 0) / max(1, r.get('speaker_checked', 1)):.0f}%  unclear {r.get('unclear_found', '-')}/{r.get('unclear_total', '-')} wrongly {r.get('clear_flagged', '-')}  "
              f"{r['processing_seconds'] / r['seconds']:.2f}x  {r['memory_mb']} MB", flush=True)
    if not results:
        raise SystemExit("No labelled recordings were found.")
    total = {"model": a.model, "settings": {k: getattr(get_settings(), k) for k in ("asr_beam_size", "asr_compute_type", "speaker_threshold")} | {"speakers_told": a.tell_speakers}, "measured_at": time.strftime("%Y-%m-%d %H:%M"), **summary(results)}
    print(json.dumps(total, indent=1))
    if a.save:
        a.save.parent.mkdir(parents=True, exist_ok=True)
        a.save.write_text(json.dumps({"summary": total, "recordings": results}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
