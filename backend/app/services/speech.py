"""Turns a recording into a transcript with times, speakers and honest confidence.

Steps: find speech -> transcribe with word times -> separate voices -> give each word to a speaker -> build
passages. Words that were hard to hear stay in the transcript and are flagged. Speech that produced no words is
listed as "[unclear speech]" with its time, so nothing disappears silently.
"""
from __future__ import annotations

import gc
import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ..core.config import get_settings
from . import audio as sound
from .extraction import Extraction, ExtractionError, Item

log = logging.getLogger("astro.speech")
Progress = Callable[[int, str], None]
UNCLEAR = "[unclear speech]"
CLEAR_WORD, UNCLEAR_PASSAGE = 0.5, 0.55
MODELS = {  # language None means the model decides
    "hinglish-apex": {"folder": "hinglish-apex", "language": "en", "label": "Whisper Hindi2Hinglish Apex (large-v3-turbo)"},
    "hinglish-swift": {"folder": "hinglish-swift", "language": "en", "label": "Whisper Hindi2Hinglish Swift (base)"},
    "whisper-small": {"folder": "whisper-small", "language": None, "label": "Whisper small, multilingual"},
}


@dataclass
class Word:
    text: str
    start: float
    end: float
    probability: float
    channel: int | None = None
    speaker: int | None = None
    speaker_share: float = 0.0  # how much of the word falls inside that speaker's turn
    overlapped: bool = False


@dataclass
class Turn:
    start: float
    end: float
    speaker: int


class _Loaded:
    """Keeps one speech model in memory while a recording is processed."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model = None
        self._name: str | None = None

    def get(self, name: str):
        with self._lock:
            if self._model is None or self._name != name:
                self._model = None
                gc.collect()
                from faster_whisper import WhisperModel

                settings = get_settings()
                folder = settings.models_dir / "asr" / MODELS[name]["folder"]
                if not (folder / "model.bin").is_file():
                    raise ExtractionError("speech_model_missing", f"The speech model “{name}” is not installed. Run scripts/setup/setup-backend.ps1.")
                self._model = WhisperModel(str(folder), device=settings.asr_device, compute_type=settings.asr_compute_type, cpu_threads=settings.asr_threads or max(2, (os.cpu_count() or 4) - 2), local_files_only=True)
                self._name = name
            return self._model

    def release(self) -> None:
        with self._lock:
            had, self._model, self._name = self._model is not None, None, None
        if had:
            gc.collect()


recogniser = _Loaded()


def available() -> list[str]:
    root = get_settings().models_dir / "asr"
    return [k for k, v in MODELS.items() if (root / v["folder"] / "model.bin").is_file()]


# ---------------------------------------------------------------- transcription

def speech_regions(samples: np.ndarray) -> list[tuple[float, float]]:
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    found = get_speech_timestamps(samples, VadOptions(min_silence_duration_ms=500, speech_pad_ms=200, min_speech_duration_ms=200))
    return [(f["start"] / sound.RATE, f["end"] / sound.RATE) for f in found]


def recognise(samples: np.ndarray, name: str, channel: int | None, progress: Callable[[float], None], prompt: str | None = None) -> tuple[list[Word], str]:
    """Word-level transcription. Earlier text is not fed back in, which stops one mistake from repeating."""
    model = recogniser.get(name)
    segments, info = model.transcribe(
        samples, language=MODELS[name]["language"], beam_size=get_settings().asr_beam_size, word_timestamps=True, vad_filter=True, vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 200},
        condition_on_previous_text=False, hallucination_silence_threshold=2.0, no_speech_threshold=0.6, compression_ratio_threshold=2.4, initial_prompt=prompt,
    )
    words: list[Word] = []
    total = len(samples) / sound.RATE
    for s in segments:
        progress(min(1.0, s.end / total))
        # A segment that is mostly repetition or silence is likely invented by the model.
        doubtful = s.compression_ratio > 2.4 or (s.no_speech_prob > 0.6 and s.avg_logprob < -1.0)
        for w in s.words or []:
            words.append(Word(w.word, float(w.start), float(w.end), min(w.probability, 0.2) if doubtful else float(w.probability), channel))
    return words, info.language


# ---------------------------------------------------------------- speakers

def separate(samples: np.ndarray, speakers: int | None, progress: Callable[[float], None]) -> list[Turn]:
    """Who spoke when, by voice. Speakers are only numbered; a person confirms who they are."""
    import sherpa_onnx as so

    folder = get_settings().models_dir / "diar"
    segmentation = folder / "sherpa-onnx-pyannote-segmentation-3-0" / "model.int8.onnx"
    embedding = folder / "3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx"
    if not segmentation.is_file() or not embedding.is_file():
        raise ExtractionError("speaker_model_missing", "The speaker separation models are not installed. Run scripts/setup/setup-backend.ps1.")
    threads = max(2, (os.cpu_count() or 4) - 2)
    config = so.OfflineSpeakerDiarizationConfig(
        segmentation=so.OfflineSpeakerSegmentationModelConfig(pyannote=so.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(segmentation)), num_threads=threads),
        embedding=so.SpeakerEmbeddingExtractorConfig(model=str(embedding), num_threads=threads),
        clustering=so.FastClusteringConfig(num_clusters=speakers or -1, threshold=get_settings().speaker_threshold), min_duration_on=0.25, min_duration_off=0.4,
    )
    if not config.validate():
        raise ExtractionError("speaker_model_missing", "The speaker separation models could not be loaded.")

    def step(done: int, total: int) -> int:
        progress(done / max(1, total))
        return 0

    result = so.OfflineSpeakerDiarization(config).process(samples, callback=step).sort_by_start_time()
    return [Turn(float(r.start), float(r.end), int(r.speaker)) for r in result]


def assign(words: list[Word], turns: list[Turn]) -> None:
    """Gives each word to the speaker whose turn covers most of it."""
    if not turns:
        return
    first = 0
    for w in words:
        while first < len(turns) - 1 and turns[first].end < w.start - 30:
            first += 1
        length = max(0.05, w.end - w.start)
        share: dict[int, float] = {}
        for t in turns[first:]:
            if t.start > w.end:
                break
            shared = min(t.end, w.end) - max(t.start, w.start)
            if shared > 0:
                share[t.speaker] = share.get(t.speaker, 0.0) + shared / length
        if share:
            ranked = sorted(share.items(), key=lambda x: -x[1])
            w.speaker, w.speaker_share = ranked[0][0], min(1.0, ranked[0][1])
            w.overlapped = len(ranked) > 1 and ranked[1][1] > 0.5
        else:
            nearest = min(turns, key=lambda t: min(abs(t.start - w.end), abs(t.end - w.start)))
            if min(abs(nearest.start - w.end), abs(nearest.end - w.start)) <= 0.6:
                w.speaker, w.speaker_share = nearest.speaker, 0.45


def _smooth(words: list[Word]) -> None:
    """A single short word inside someone else's sentence is usually an alignment slip, not a change of speaker."""
    for i in range(1, len(words) - 1):
        a, w, b = words[i - 1], words[i], words[i + 1]
        if w.speaker != a.speaker and a.speaker == b.speaker and a.speaker is not None and w.end - w.start < 0.35 and w.start - a.end < 0.25 and b.start - w.end < 0.25 and w.speaker_share < 0.8:
            w.speaker, w.speaker_share = a.speaker, 0.5


# ---------------------------------------------------------------- passages

def passages(words: list[Word], gap: float = 1.2, longest: float = 28.0) -> list[list[Word]]:
    out: list[list[Word]] = []
    for w in words:
        last = out[-1] if out else None
        if last and last[-1].speaker == w.speaker and w.start - last[-1].end < gap:
            ended = last[-1].text.rstrip().endswith((".", "?", "!", "।"))
            if not (ended and w.start - last[0].start > longest * 0.5) and w.start - last[0].start < longest:
                last.append(w)
                continue
        out.append([w])
    return out


def _missed(regions: list[tuple[float, float]], words: list[Word]) -> list[tuple[float, float]]:
    """Stretches of at least 1.5 seconds where someone spoke but no word was recognised."""
    out, times = [], sorted((w.start, w.end) for w in words)
    for start, end in regions:
        at = start
        for a, b in times:
            if b <= at or a >= end:
                continue
            if a - at >= 1.5:
                out.append((at, a))
            at = max(at, b)
        if end - at >= 1.5:
            out.append((at, end))
    return out


def transcribe(recording: sound.Audio, *, model: str | None = None, speakers: int | None = None, progress: Progress = lambda p, s: None) -> tuple[Extraction, dict]:
    """Returns the passages and how they were produced. Roles stay unknown until a person confirms them."""
    settings = get_settings()
    name = model or settings.asr_model
    if name not in MODELS:
        raise ExtractionError("speech_model_missing", f"Unknown speech model “{name}”.")
    if name not in available():
        others = available()
        if not others:
            raise ExtractionError("speech_model_missing", "No speech model is installed. Run scripts/setup/setup-backend.ps1.")
        name = others[0]
    timings: dict[str, float] = {}
    clock = time.monotonic()

    def lap(label: str) -> None:
        nonlocal clock
        timings[label] = round(time.monotonic() - clock, 1)
        clock = time.monotonic()

    channels = [0, 1] if recording.separate_channels else [None]
    words: list[Word] = []
    regions: list[tuple[float, float]] = []
    language = ""
    for i, channel in enumerate(channels):
        samples = recording.samples(channel)
        progress(5 + 60 * i // len(channels), "Finding speech")
        found = speech_regions(samples)
        regions += found
        if not found:
            continue
        label = "Transcribing" if channel is None else f"Transcribing channel {channel + 1} of 2"
        heard, language = recognise(samples, name, channel, lambda share, i=i, label=label: progress(int(8 + (57 * (i + share)) / len(channels)), label))
        words += heard
    lap("transcription_seconds")
    recogniser.release()
    if not regions:
        raise ExtractionError("no_speech", "No speech was found in this recording.")
    turns: list[Turn] = []
    if recording.separate_channels:
        for w in words:
            w.speaker, w.speaker_share = w.channel, 0.95
        method = "separate audio channels"
    elif words:
        progress(66, "Separating speakers")
        turns = separate(recording.samples(), speakers, lambda share: progress(int(66 + 24 * share), "Separating speakers"))
        assign(words, turns)
        method = "voice separation (pyannote segmentation 3.0 and CAM++)"
    else:
        method = "none"
    lap("speaker_seconds")
    progress(92, "Building the transcript")
    words.sort(key=lambda w: (w.start, w.end))
    if not recording.separate_channels:
        _smooth(words)
    result = _build(words, regions, recording)
    speech = sum(b - a for a, b in regions) / max(1, len(channels))
    for code, message in sound.concerns(recording.quality, speech / recording.seconds):
        result.note(code, message, "warning")
    result.quality |= {"audio": recording.quality, "speech_share": round(speech / recording.seconds, 3), "speakers_found": len({w.speaker for w in words if w.speaker is not None})}
    details = {"asr_model": name, "asr_label": MODELS[name]["label"], "language": language, "diarization": method, "duration_ms": int(recording.seconds * 1000), "timings": timings,
               "real_time_factor": round(sum(timings.values()) / recording.seconds, 2)}
    return result, details


def _build(words: list[Word], regions: list[tuple[float, float]], recording: sound.Audio) -> Extraction:
    numbers: dict[int, int] = {}
    items: list[Item] = []
    for group in passages(words):
        text = "".join(w.text for w in group).strip()
        if not text:
            continue
        confidence = sum(w.probability * max(1, len(w.text)) for w in group) / sum(max(1, len(w.text)) for w in group)
        weak = [w.text.strip() for w in group if w.probability < CLEAR_WORD]
        speaker = group[0].speaker
        flags = []
        if confidence < UNCLEAR_PASSAGE or len(weak) > max(2, len(group) * 0.4):
            flags.append("unclear")
        share = sum(w.speaker_share for w in group) / len(group)
        if speaker is None:
            flags.append("speaker_unknown")
        elif share < 0.6:
            flags.append("speaker_uncertain")
        if any(w.overlapped for w in group):
            flags.append("overlapping_speech")
        label = None if speaker is None else f"Speaker {numbers.setdefault(speaker, len(numbers) + 1)}"
        items.append(Item(text=text, role="unknown", speaker=label, speaker_confidence=round(share, 2) if speaker is not None else 0.0, confidence=round(confidence, 2),
                          start_ms=int(group[0].start * 1000), end_ms=int(group[-1].end * 1000), flags=flags, meta={"weak_words": weak[:12]} if weak else {}))
    for start, end in _missed(regions, words):
        items.append(Item(text=UNCLEAR, role="unknown", speaker=None, speaker_confidence=0.0, confidence=0.0, start_ms=int(start * 1000), end_ms=int(end * 1000), flags=["unclear", "speaker_unknown"]))
    items.sort(key=lambda i: i.start_ms or 0)
    result = Extraction(items, {})
    unclear = [i for i in items if "unclear" in i.flags]
    unsure = [i for i in items if "speaker_unknown" in i.flags or "speaker_uncertain" in i.flags]
    if unclear:
        result.note("unclear_passages", f"{len(unclear)} passage{'s were' if len(unclear) > 1 else ' was'} hard to hear. Listen and correct {'them' if len(unclear) > 1 else 'it'} before analysis.", "warning")
    if unsure:
        result.note("uncertain_speakers", f"The speaker of {len(unsure)} passage{'s' if len(unsure) > 1 else ''} is uncertain.", "warning")
    if len(numbers) == 1 and len(items) > 3:
        result.note("one_voice", "Only one voice could be told apart. Set the speakers by hand if more than one person spoke.", "warning")
    if len(numbers) > 2:
        result.note("several_voices", f"{len(numbers)} different voices were found. Check who each one is.", "info")
    result.note("confirm_speakers", "Confirm which speaker is from AstroLaabh before analysis.", "info")
    return result
