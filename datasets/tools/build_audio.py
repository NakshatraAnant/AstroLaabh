"""Builds the labelled synthetic recordings in datasets/audio, with exact words, speakers and times.

    python datasets/tools/build_audio.py [au01 au02 ...]
    python datasets/tools/build_audio.py --held-out [ha01 ...]     recordings that are only used for measuring
    python datasets/tools/build_audio.py --long                    one consultation of realistic length

Needs the development requirements and the voice model (scripts/setup/fetch_models.py --stage dev). The finished
files are part of the repository, so this only has to run again when a case changes.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import av
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import cases_audio  # noqa: E402
import cases_audio_held_out  # noqa: E402
import cases_audio_long  # noqa: E402
import cases_calls  # noqa: E402
from voices import RATE, speak  # noqa: E402

_LINE = re.compile(r"^([ABC]) (~?)([^|]*)(?:\|(.*))?$")
CODECS = {"mp3": ("libmp3lame", 24_000, 48_000), "m4a": ("aac", 24_000, 48_000), "aac": ("aac", 24_000, 48_000), "wav": ("pcm_s16le", 24_000, None), "flac": ("flac", 24_000, None), "ogg": ("libopus", 48_000, 24_000),
          "opus": ("libopus", 48_000, 24_000), "mp4": ("aac", 24_000, 48_000), "mov": ("aac", 24_000, 48_000), "webm": ("libopus", 48_000, 32_000), "mkv": ("libopus", 48_000, 32_000), "avi": ("libmp3lame", 24_000, 48_000), "wma": ("wmav2", 22_050, 48_000)}
VIDEO = {"mp4": "mpeg4", "mov": "mpeg4", "webm": "libvpx", "mkv": "mpeg4", "avi": "mpeg4"}


def script(case: dict) -> list[dict]:
    talk = case.get("talk") or next(c["talk"] for c in cases_calls.CASES if c["id"] == case["call"])
    out = []
    for raw in talk.strip().splitlines():
        who, hard, text, say = _LINE.match(raw).groups()
        if say is None:
            say = text
            for written, spoken in {**case.get("spoken", {}), **cases_audio.SPOKEN}.items():
                say = re.sub(rf"\b{re.escape(written)}\b", spoken, say)
        out.append({"speaker": who, "text": text.strip(), "say": say.strip(), "unclear": bool(hard)})
    return out


def band(samples: np.ndarray, low: float, high: float) -> np.ndarray:
    spectrum = np.fft.rfft(samples)
    f = np.fft.rfftfreq(len(samples), 1 / RATE)
    keep = 1 / (1 + (np.maximum(f, 1e-3) / high) ** 8) * (1 / (1 + (low / np.maximum(f, 1e-3)) ** 8) if low else 1)
    return np.fft.irfft(spectrum * keep, len(samples)).astype(np.float32)


def pink(n: int, rng: np.random.Generator) -> np.ndarray:
    spectrum = np.fft.rfft(rng.standard_normal(n))
    f = np.maximum(np.fft.rfftfreq(n, 1 / RATE), 20)
    x = np.fft.irfft(spectrum / np.sqrt(f), n)
    return (x / np.sqrt((x ** 2).mean())).astype(np.float32)


def level(x: np.ndarray) -> float:
    loud = np.abs(x) > 0.02 * np.abs(x).max()
    return float(np.sqrt((x[loud] ** 2).mean())) if loud.any() else 0.0


def mix(case: dict) -> tuple[np.ndarray, list[dict]]:
    """Samples (one or two channels) and the labels with exact times."""
    rng = np.random.default_rng(int(case["id"][2:]))
    parts, at, lines = [], 0.6, script(case)
    for i, line in enumerate(lines):
        x = speak(line["say"], case["voices"][line["speaker"]])
        x = x * (0.09 / level(x)) * (0.75 if line["speaker"] == "C" else 1.0)
        if line["unclear"]:
            x = band(x, 0, 420) * 0.8 + pink(len(x), rng) * 0.07  # a hand over the microphone and loud noise
        if i in case.get("overlap", []):
            at = max(0.0, lines[i - 1]["end"] - 1.2)
        line["start"], line["end"] = round(at, 2), round(at + len(x) / RATE, 2)
        parts.append((int(at * RATE), x, line["speaker"]))
        at = line["end"] + float(rng.uniform(0.35, 0.9))
    total = int((at + 0.4) * RATE)
    channels = 2 if case.get("stereo") else 1
    out = np.zeros((total, channels), dtype=np.float32)
    for start, x, who in parts:
        if channels == 1:
            out[start:start + len(x), 0] += x
        else:
            side = 0 if who == "A" else 1
            out[start:start + len(x), side] += x
            out[start:start + len(x), 1 - side] += 0.02 * x  # a little of the other person leaks in, as on real lines
    if db := case.get("noise_db"):
        noise = pink(total, rng) + 0.8 * np.roll(out[::-1, 0], RATE * 7) / 0.09  # hum plus other voices in the room
        out[:, 0] += noise / np.sqrt((noise ** 2).mean()) * 0.09 / 10 ** (db / 20)
    if case.get("phone"):
        out = np.stack([band(out[:, c], 300, 3300) for c in range(channels)], axis=1)
    out += rng.standard_normal(out.shape).astype(np.float32) * 0.0006
    return np.clip(out, -0.98, 0.98), lines


def encode(path: Path, samples: np.ndarray, kind: str, rate: int | None = None) -> None:
    codec, usual, bitrate = CODECS[kind]
    layout = "stereo" if samples.shape[1] == 2 else "mono"
    with av.open(str(path), "w", format={"m4a": "ipod", "opus": "ogg", "aac": "adts", "mkv": "matroska", "wma": "asf"}.get(kind, kind)) as container:
        picture = container.add_stream(VIDEO[kind], rate=2) if kind in VIDEO else None
        if picture:
            picture.codec_context.width, picture.codec_context.height, picture.codec_context.pix_fmt, picture.codec_context.bit_rate = 320, 180, "yuv420p", 20_000
        sound = container.add_stream(codec, rate=rate or usual, layout=layout)
        if bitrate:
            sound.codec_context.bit_rate = bitrate
        sound.codec_context.open()
        resampler = av.AudioResampler(format=sound.codec_context.format, layout=layout, rate=rate or usual, frame_size=sound.codec_context.frame_size or None)
        packed = (samples * 32767).astype(np.int16).reshape(1, -1)
        frame = av.AudioFrame.from_ndarray(packed, format="s16", layout=layout)
        frame.sample_rate = RATE
        for piece in [*resampler.resample(frame), *resampler.resample(None)]:
            container.mux(sound.encode(piece))
        container.mux(sound.encode(None))
        if picture:
            still = np.full((180, 320, 3), (37, 83, 87), dtype=np.uint8)
            for _ in range(int(len(samples) / RATE * 2)):
                container.mux(picture.encode(av.VideoFrame.from_ndarray(still, format="rgb24")))
            container.mux(picture.encode(None))


def build(root: Path, cases: list[dict], wanted: list[str]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for case in cases:
        if wanted and case["id"] not in wanted:
            continue
        samples, lines = mix(case)
        encode(root / f"{case['id']}.{case['format']}", samples, case["format"], 8_000 if case.get("phone") else None)
        labels = {"id": case["id"], "title": case["title"], "purpose": case["purpose"], "synthetic": True, "file": f"{case['id']}.{case['format']}", "seconds": round(len(samples) / RATE, 1), "speakers": len(case["voices"]),
                  "noise_db": case.get("noise_db"), "call": case.get("call"), "lines": [{k: l[k] for k in ("speaker", "text", "start", "end", "unclear")} for l in lines]}
        (root / f"{case['id']}.json").write_text(json.dumps(labels, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{case['id']}: {labels['seconds']} s, {(root / labels['file']).stat().st_size / 1000:.0f} kB", flush=True)


if __name__ == "__main__":
    folder, names = Path(__file__).resolve().parents[1] / "audio", [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--held-out" in sys.argv:
        build(folder / "held_out", cases_audio_held_out.CASES, names)
    elif "--long" in sys.argv:
        build(folder / "long", cases_audio_long.CASES, names)
    else:
        build(folder, cases_audio.CASES, names)
