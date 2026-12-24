"""Opens a recording, converts it to 16 kHz speech audio and measures how usable it is.

Samples are kept in a temporary file instead of memory, so an hour-long recording does not need hundreds of
megabytes. The temporary file is deleted as soon as the recording has been processed.
"""
from __future__ import annotations

import logging
import math
import os
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import av
import numpy as np

from .extraction import ExtractionError

log = logging.getLogger("astro.audio")
RATE = 16_000
# Uploaded files are untrusted: FFmpeg may only read the file itself, and only as one of these containers.
_SAFE = {"protocol_whitelist": "file", "format_whitelist": "mp3,wav,w64,mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,ogg,aac,flac,amr,amrnb,amrwb,avi,asf,mpeg,mpegts,caf,aiff"}
SAME_CHANNELS = 0.98  # correlation above this means both channels carry the same sound


@dataclass
class Audio:
    path: Path  # raw 16-bit samples, channels interleaved
    channels: int
    frames: int
    has_video: bool
    codec: str
    source_rate: int
    separate_channels: bool = False
    quality: dict = field(default_factory=dict)

    @property
    def seconds(self) -> float:
        return self.frames / RATE

    def samples(self, channel: int | None = None) -> np.ndarray:
        """Speech samples from -1 to 1. Without a channel number, channels are mixed together."""
        raw = np.memmap(self.path, dtype=np.int16, mode="r", shape=(self.frames, self.channels))
        if self.channels == 1:
            return raw[:, 0].astype(np.float32) / 32768.0
        if channel is not None:
            return raw[:, channel].astype(np.float32) / 32768.0
        return (raw[:, 0].astype(np.float32) + raw[:, 1].astype(np.float32)) / 65536.0

    def close(self) -> None:
        self.path.unlink(missing_ok=True)

    def __enter__(self) -> "Audio":
        return self

    def __exit__(self, *_) -> None:
        self.close()


def open_recording(source: str | Path, *, max_seconds: int, temp_dir: Path, progress: Callable[[float], None] = lambda share: None) -> Audio:
    """Decodes any audio or video file FFmpeg understands. Raises ExtractionError with a clear message otherwise."""
    try:
        container = av.open(Path(source), options=_SAFE)
    except (av.error.FFmpegError, UnicodeDecodeError, ValueError) as exc:  # damaged or unknown files; mistakes in our own code must not look like that
        log.info("could not open recording: %s", exc)
        raise ExtractionError("unsupported_recording", "This file could not be opened as audio or video. It may be damaged or in an unsupported format.") from exc
    temp_dir.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(prefix="speech-", suffix=".raw", dir=temp_dir)
    target = Path(name)
    try:
        with container, os.fdopen(handle, "wb") as out:
            stream = next((s for s in container.streams if s.type == "audio"), None)
            if stream is None:
                raise ExtractionError("no_audio", "This file has no audio track, so there is nothing to transcribe.")
            known = float(container.duration or 0) / 1_000_000
            if known > max_seconds + 1:
                raise ExtractionError("too_long", f"This recording is {known / 60:.0f} minutes long. The limit is {max_seconds // 60} minutes.")
            channels = 2 if (stream.codec_context.channels or 1) >= 2 else 1
            resampler = av.AudioResampler(format="s16", layout="stereo" if channels == 2 else "mono", rate=RATE)
            frames, damaged = 0, 0
            for packet in container.demux(stream):
                try:
                    decoded = packet.decode()
                except av.error.InvalidDataError:
                    damaged += 1
                    continue
                for frame in decoded:
                    for piece in resampler.resample(frame):
                        data = piece.to_ndarray()
                        frames += data.shape[1] // channels
                        out.write(data.tobytes())
                if frames > (max_seconds + 5) * RATE:
                    raise ExtractionError("too_long", f"This recording is longer than the limit of {max_seconds // 60} minutes.")
                if known:
                    progress(min(1.0, frames / RATE / known))
            for piece in resampler.resample(None):
                data = piece.to_ndarray()
                frames += data.shape[1] // channels
                out.write(data.tobytes())
            info = dict(has_video=any(s.type == "video" and not (s.disposition and "attached_pic" in str(s.disposition).lower()) for s in container.streams), codec=stream.codec_context.name, source_rate=stream.codec_context.sample_rate or 0)
        if frames < RATE // 2:
            raise ExtractionError("too_short", "This recording has less than half a second of sound.")
        audio = Audio(target, channels, frames, **info)
        audio.quality = measure(audio)
        audio.quality["damaged_packets"] = damaged
        audio.separate_channels = channels == 2 and audio.quality["channel_similarity"] < SAME_CHANNELS and audio.quality["both_channels_used"]
        return audio
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def _db(value: float) -> float:
    return round(20 * math.log10(max(value, 1e-6)), 1)


def measure(audio: Audio) -> dict:
    """Loudness, clipping, background noise and channel use, from 20 ms slices of the whole recording."""
    raw = np.memmap(audio.path, dtype=np.int16, mode="r", shape=(audio.frames, audio.channels))
    slice_size, chunk = RATE // 50, RATE * 60
    levels: list[list[np.ndarray]] = [[] for _ in range(audio.channels)]
    clipped = 0
    dot = left_energy = right_energy = 0.0
    for start in range(0, audio.frames, chunk):
        block = raw[start:start + chunk].astype(np.float32) / 32768.0
        clipped += int((np.abs(block) > 0.985).sum())
        usable = len(block) // slice_size * slice_size
        if usable:
            shaped = block[:usable].reshape(-1, slice_size, audio.channels)
            rms = np.sqrt((shaped ** 2).mean(1))
            for c in range(audio.channels):
                levels[c].append(rms[:, c])
        if audio.channels == 2:
            dot += float((block[:, 0] * block[:, 1]).sum())
            left_energy += float((block[:, 0] ** 2).sum())
            right_energy += float((block[:, 1] ** 2).sum())
    joined = [np.concatenate(x) if x else np.zeros(1) for x in levels]
    loudest = np.max(joined, axis=0) if audio.channels == 2 else joined[0]
    speech, noise = float(np.percentile(loudest, 90)), float(np.percentile(loudest, 10))
    result = {
        "seconds": round(audio.seconds, 1), "speech_level_db": _db(speech), "noise_level_db": _db(noise), "signal_to_noise_db": round(min(80.0, _db(speech) - _db(noise)), 1),
        "clipped_share": round(clipped / max(1, audio.frames * audio.channels), 5), "source_rate": audio.source_rate, "codec": audio.codec, "channels": audio.channels,
    }
    if audio.channels == 2:
        similar = dot / math.sqrt(left_energy * right_energy) if left_energy > 0 and right_energy > 0 else 1.0
        peaks = [float(np.percentile(x, 95)) for x in joined]
        result["channel_similarity"] = round(similar, 3)
        result["both_channels_used"] = min(peaks) > 0.1 * max(peaks) and min(peaks) > 1e-3
    return result


def concerns(quality: dict, speech_share: float) -> list[tuple[str, str]]:
    """Plain-language warnings about the recording."""
    out = []
    if quality["speech_level_db"] < -38:
        out.append(("quiet_recording", "The recording is very quiet, so some words may be missed."))
    if quality["signal_to_noise_db"] < 12:
        out.append(("noisy_recording", "There is a lot of background noise. Check the transcript before relying on it."))
    if quality["clipped_share"] > 0.002:
        out.append(("distorted_recording", "Parts of the recording are too loud and distorted."))
    if quality.get("damaged_packets", 0) > 3:
        out.append(("damaged_recording", "Parts of the file are damaged, so some speech may be missing."))
    if speech_share < 0.15:
        out.append(("little_speech", "Very little speech was found in this recording."))
    return out
