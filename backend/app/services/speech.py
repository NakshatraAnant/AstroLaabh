"""Turns a recording into a transcript with times, speakers and honest confidence.

Steps: find speech -> transcribe with word times -> separate voices -> give each word to a speaker -> compare the
voice of each sentence with the voices of the whole recording -> build passages. Words that were hard to hear stay in
the transcript and are flagged. Speech that produced no words is listed as "[unclear speech]" with its time, so
nothing disappears silently.
"""
from __future__ import annotations

import bisect
import gc
import itertools
import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ..core.config import get_settings
from ..core.resources import memory_mb
from ..domain import spelling
from . import audio as sound
from .extraction import Extraction, ExtractionError, Item

log = logging.getLogger("astro.speech")
Progress = Callable[[int, str], None]
UNCLEAR = "[unclear speech]"
CLEAR_WORD, UNCLEAR_PASSAGE = 0.5, 0.55
MODELS = {  # language None means the model decides. Latin: the model writes Hindi in Latin letters, so any other alphabet is a mistake
    "hinglish-apex": {"folder": "hinglish-apex", "language": "en", "latin": True, "label": "Whisper Hindi2Hinglish Apex (large-v3-turbo)"},
    "hinglish-swift": {"folder": "hinglish-swift", "language": "en", "latin": True, "label": "Whisper Hindi2Hinglish Swift (base)"},
    "whisper-small": {"folder": "whisper-small", "language": None, "latin": False, "label": "Whisper small, multilingual"},
}
PART = 25.0  # seconds of speech that the model hears at once. It can take 30
SURE = 0.6  # average certainty from which words of a second attempt are used
Stretch = tuple[float, float]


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
        self.foreign: list[int] = []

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
                self.foreign = _foreign(self._model.hf_tokenizer.get_vocab()) if MODELS[name]["latin"] else []
            return self._model

    def release(self) -> None:
        with self._lock:
            had, self._model, self._name = self._model is not None, None, None
        if had:
            gc.collect()


def _foreign(vocabulary: dict[str, int]) -> list[int]:
    """Pieces of words with anything but plain Latin letters, digits and signs. In the vocabulary Ġ stands for a space and Ċ for a new line."""
    return sorted(number for piece, number in vocabulary.items() if not piece.startswith("<|") and not all("!" <= c <= "~" or c in "ĠĊ" for c in piece))


recogniser = _Loaded()


def available() -> list[str]:
    root = get_settings().models_dir / "asr"
    return [k for k, v in MODELS.items() if (root / v["folder"] / "model.bin").is_file()]


def standard() -> str:
    """The model for recordings where nobody chose one. The large one needs about 5 GB, so small computers use the small one."""
    wanted, installed = get_settings().asr_model, available()
    if wanted == "auto":
        wanted = "hinglish-apex" if memory_mb()[1] >= 12_000 else "hinglish-swift"
    return wanted if wanted in installed or not installed else installed[0]


# ---------------------------------------------------------------- transcription

def loudness(samples: np.ndarray) -> np.ndarray:
    """Level in decibels of every 20 ms."""
    size = sound.RATE // 50
    usable = len(samples) // size * size
    out = np.empty(usable // size, dtype=np.float32)
    for start in range(0, usable, size * 30_000):  # ten minutes at a time
        block = samples[start:min(start + size * 30_000, usable)].reshape(-1, size)
        out[start // size:start // size + len(block)] = 20 * np.log10(np.sqrt((block ** 2).mean(1)) + 1e-7)
    return out


def sound_regions(levels: np.ndarray, speech: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Where something can be heard that is about as loud as the speakers, whether or not it was recognised as speech."""
    if not len(levels) or not speech:
        return []
    spoken = np.concatenate([levels[int(a * 50):int(b * 50) + 1] for a, b in speech])
    quiet, usual = float(np.percentile(levels, 10)), float(np.percentile(spoken, 70))
    limit = max(quiet + 9, usual - 16)
    if usual - quiet < 12:
        return []  # constant noise: loudness says nothing here, and the recording is already marked as noisy
    out: list[tuple[float, float]] = []
    for i in np.flatnonzero(levels > limit):
        at = float(i) / 50
        if out and at - out[-1][1] <= 0.4:
            out[-1] = (out[-1][0], at + 0.02)
        else:
            out.append((at, at + 0.02))
    return [(a, b) for a, b in out if b - a >= 0.8]


def speech_regions(samples: np.ndarray) -> list[Stretch]:
    """Where somebody speaks. The usual limit of 0.5 misses a third of the speech on phone lines, 0.25 finds it."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    found = get_speech_timestamps(samples, VadOptions(threshold=0.25, min_silence_duration_ms=500, speech_pad_ms=200, min_speech_duration_ms=200))
    return [(f["start"] / sound.RATE, f["end"] / sound.RATE) for f in found]


FASTEST = 60  # characters per second; quick speech stays below 30
TAIL = 0.45  # seconds before the end of a stretch of speech, most of it the margin that speech detection adds


def invented(words: list[Word], levels: np.ndarray | None = None, speech: list[tuple[float, float]] | None = None) -> set[int]:
    """Positions of words the model made up after the speaker had stopped.

    Such words have no sound of their own: the model squeezes several of them into a few hundredths of a second, places
    them where the recording is silent, or adds a doubtful short word in the quiet moment after a sentence.
    """
    out: set[int] = set()
    if levels is not None and len(levels) and words:
        def heard(w: Word) -> float:
            return float(levels[int(w.start * 50):max(int(w.start * 50) + 1, int(w.end * 50) + 1)].max(initial=-140))

        usual = float(np.median([heard(w) for w in words]))
        out |= {i for i, w in enumerate(words) if heard(w) < usual - 26}
        ends = [end for _, end in speech or []]
        out |= {i for i, w in enumerate(words) if w.probability < 0.6 and heard(w) < usual - 8 and any(-TAIL <= w.start - end <= 0.3 for end in ends)}
    for i, w in enumerate(words):
        near = words[max(0, i - 1):i + 2]
        if len(near) == 3 and sum(len(x.text.strip()) for x in near) / max(0.01, near[-1].end - near[0].start) > FASTEST:
            out.add(i)
        elif w.end - w.start <= 0.04 and w.probability < 0.2:
            out.add(i)
    for step in (1, -1):  # squeezed neighbours of invented words belong to the same burst
        for i in (range(len(words)) if step == 1 else range(len(words) - 1, -1, -1)):
            if i not in out and i - step in out and words[i].end - words[i].start <= 0.08:
                out.add(i)
    return out


def own_voice(regions: list[Stretch], levels: np.ndarray, other: np.ndarray, usual: float, usual_other: float) -> list[Stretch]:
    """Leaves out what is only the other side of the call, heard faintly: quiet for this channel while the other one speaks as usual."""
    def level(x: np.ndarray, a: float, b: float) -> float:
        return float(np.percentile(x[int(a * 50):int(b * 50) + 1], 80)) if len(x) > int(a * 50) else -140.0

    return [(a, b) for a, b in regions if not (level(levels, a, b) < usual - 10 and level(other, a, b) > usual_other - 6)]


def _usual(levels: np.ndarray, speech: list[Stretch]) -> float:
    return float(np.percentile(np.concatenate([levels[int(a * 50):int(b * 50) + 1] for a, b in speech]), 80)) if speech else -140.0


def _quietest(levels: np.ndarray, start: float, end: float) -> float:
    """The best moment to cut between two times: the quietest tenth of a second."""
    first, last = int(start * 50), max(int(start * 50) + 1, min(int(end * 50), len(levels)))
    near = levels[first:last]
    if not len(near):
        return (start + end) / 2
    return (first + int(np.argmin(np.convolve(near, np.ones(5) / 5, "same") if len(near) > 5 else near))) / 50


def parts(regions: list[Stretch], levels: np.ndarray, most: float = PART) -> list[list[Stretch]]:
    """Groups speech into parts the model can hear at once. Cuts are made in pauses, or where a long speech is quietest."""
    pieces: list[Stretch] = []
    for start, end in regions:
        while end - start > most:
            cut = _quietest(levels, start + most * 0.6, start + most)
            pieces.append((start, cut))
            start = cut
        pieces.append((start, end))
    out: list[list[Stretch]] = []
    for piece in pieces:
        if out and sum(b - a for a, b in out[-1]) + piece[1] - piece[0] <= most:
            out[-1].append(piece)
        else:
            out.append([piece])
    return out


def _halves(part: list[Stretch], levels: np.ndarray, least: float = 4.0) -> list[list[Stretch]]:
    """Two smaller parts, or nothing when the part is short already."""
    total = sum(b - a for a, b in part)
    if total < 2 * least:
        return []
    if len(part) == 1:
        start, end = part[0]
        cut = _quietest(levels, start + total * 0.3, start + total * 0.7)
        return [[(start, cut)], [(cut, end)]]
    done, best, at = 0.0, total, 1
    for n, (a, b) in enumerate(part[:-1], 1):
        done += b - a
        if abs(done - total / 2) < best:
            best, at = abs(done - total / 2), n
    return [part[:at], part[at:]]


@dataclass
class Heard:
    words: list[Word]
    weak: bool  # the model was guessing or repeating itself
    language: str

    @property
    def certain(self) -> float:
        """Seconds of recognised speech, weighted by certainty."""
        return sum(w.probability * (w.end - w.start) for w in self.words)


def _stretch_of(start: float, end: float, begins: list[float], levels: np.ndarray) -> int:
    """Which stretch of speech a word belongs to, when the pauses between them were left out.

    The model often lets the first word after a pause begin a little too early, at the silent end of the sentence before.
    So a word that lies across a joint belongs to the side on which it can be heard.
    """
    first, last = (max(0, bisect.bisect_right(begins, t) - 1) for t in (start + 0.01, max(start + 0.01, end - 0.01)))
    if first == last:
        return first
    edges = [start, *begins[first + 1:last + 1], end]
    loud = [levels[int(a * 50):max(int(a * 50) + 1, int(b * 50))].max(initial=-140) for a, b in itertools.pairwise(edges)]
    return first + int(np.argmax(loud))


def _listen(samples: np.ndarray, part: list[Stretch], name: str, language: str | None, channel: int | None, prompt: str | None) -> Heard:
    """One look at one part. Pauses are left out, and the times are put back to where the words are in the recording.

    The models are not asked for time marks: the Hinglish ones were trained without them and then skip sentences. The time of
    each word comes from where the model was listening. Nothing is drawn at random, so the same recording gives the same text.
    """
    from faster_whisper import BatchedInferencePipeline

    cut = np.concatenate([samples[int(a * sound.RATE):int(b * sound.RATE)] for a, b in part])
    segments, info = BatchedInferencePipeline(recogniser.get(name)).transcribe(
        cut, language=language, beam_size=get_settings().asr_beam_size, temperature=0.0, word_timestamps=True, without_timestamps=True, vad_filter=False,
        clip_timestamps=[{"start": 0.0, "end": len(cut) / sound.RATE}], batch_size=1, suppress_tokens=[-1, *recogniser.foreign], initial_prompt=prompt,
    )
    begins, at = [], 0.0
    for a, b in part:
        begins.append(at)
        at += b - a
    words, weak, levels = [], False, loudness(cut)
    for s in segments:
        doubtful = s.compression_ratio > 2.4 or s.avg_logprob < -1.0
        weak = weak or doubtful
        for w in s.words or []:
            n = _stretch_of(w.start, w.end, begins, levels)
            (a, b), begin = part[n], begins[n]
            start, end = (min(b, max(a, a + t - begin)) for t in (w.start, w.end))
            text = w.word if w.word.startswith(" ") or words and words[-1].end - words[-1].start > 0 and not w.word[:1].isalnum() else f" {w.word}"
            words.append(Word(text, start, max(start, end), min(w.probability, 0.2) if doubtful else float(w.probability), channel))
    if MODELS[name]["latin"]:  # these models write "nan" when nothing was said
        words = [w for w in words if w.text.strip(" .,?!").lower() != "nan"]
    return Heard(words, weak, info.language)


def recognise(samples: np.ndarray, name: str, channel: int | None, progress: Callable[[float], None], prompt: str | None = None, found: list[Stretch] | None = None,
              audible: list[Stretch] | None = None) -> tuple[list[Word], str]:
    """Word-level transcription. What was hard for the model is given to it once more in smaller parts, and only better results are used."""
    levels = loudness(samples)
    found = speech_regions(samples) if found is None else found
    audible = _joined(found + sound_regions(levels, found)) if audible is None else audible
    todo = parts(found, levels)
    language = MODELS[name]["language"]
    spare = 6 + len(todo)  # further attempts, so that a bad recording takes at most about twice as long
    words: list[Word] = []

    def best(part: list[Stretch]) -> Heard:
        nonlocal language, spare
        heard = _listen(samples, part, name, language, channel, prompt)
        language = language or heard.language
        halves = _halves(part, levels) if heard.weak and spare >= 2 else []
        if halves:
            spare -= 2
            again = [best(h) for h in halves]
            if sum(h.certain for h in again) > heard.certain:
                return Heard([w for h in again for w in h.words], any(h.weak for h in again), heard.language)
        return heard

    for n, part in enumerate(todo, 1):
        words += best(part).words
        progress(0.9 * n / len(todo))
    silent = _missed(audible, words, 0.9)
    for start, end in sorted(silent, key=lambda s: s[0] - s[1])[:max(0, spare)]:
        again = _listen(samples, [(max(0.0, start - 0.2), min(len(samples) / sound.RATE, end + 0.2))], name, language, channel, prompt)
        new = [w for w in again.words if w.end > start and w.start < end]
        if new and not again.weak and sum(w.probability for w in new) / len(new) >= SURE:
            words += new
    words.sort(key=lambda w: w.start)
    fake = invented(words, levels, found)
    if fake:
        log.info("left out %d words that had no sound", len(fake))
    progress(1.0)
    return [w for i, w in enumerate(words) if i not in fake], language or ""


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


# ---------------------------------------------------------------- whole sentences by voice

AUDIBLE = 0.7  # seconds of speech from which a voice can be compared
NEARER = 0.1  # how much more a sentence must sound like somebody else before it changes hands
_END = (".", "?", "!", "।")
Voice = Callable[[float, float], np.ndarray]


def _voice_of(samples: np.ndarray) -> Voice:
    """The voice in a part of the recording as a direction, so that the product of two of them says how alike they are."""
    import sherpa_onnx as so

    model = get_settings().models_dir / "diar" / "3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx"
    extractor = so.SpeakerEmbeddingExtractor(so.SpeakerEmbeddingExtractorConfig(model=str(model), num_threads=max(2, (os.cpu_count() or 4) - 2)))

    def voice(start: float, end: float) -> np.ndarray:
        stream = extractor.create_stream()
        stream.accept_waveform(sound.RATE, samples[max(0, int((start - 0.05) * sound.RATE)):int((end + 0.05) * sound.RATE)])
        stream.input_finished()
        found = np.asarray(extractor.compute(stream))
        return found / (np.linalg.norm(found) + 1e-9)

    return voice


class _Voices:
    """Sorts sentences by voice. Pieces are lists of positions in the words."""

    def __init__(self, words: list[Word], voice: Voice):
        self.words, self.voice, self.known = words, voice, {}
        self.sentences: list[list[int]] = []
        for i, w in enumerate(words):
            before = words[i - 1] if i else None
            if before and w.start - before.end < 0.6 and not before.text.rstrip().endswith(_END):
                self.sentences[-1].append(i)
            else:
                self.sentences.append([i])

    def seconds(self, piece: list[int]) -> float:
        return self.words[piece[-1]].end - self.words[piece[0]].start

    def heard(self, piece: list[int], least: float = AUDIBLE) -> np.ndarray | None:
        key = (piece[0], piece[-1])
        if key not in self.known:
            if self.seconds(piece) < least:
                return None
            self.known[key] = self.voice(self.words[piece[0]].start, self.words[piece[-1]].end)
        return self.known[key]

    @staticmethod
    def runs(piece: list[int], who: list[int | None]) -> list[list[int]]:
        out = [[piece[0]]]
        for i in piece[1:]:
            if who[i] == who[out[-1][-1]]:
                out[-1].append(i)
            else:
                out.append([i])
        return out

    def centres(self, who: list[int | None]) -> dict[int, np.ndarray]:
        """How each speaker sounds, from their longer sentences."""
        said: dict[int, list[tuple[np.ndarray, float]]] = {}
        for piece in (p for s in self.sentences for p in self.runs(s, who)):
            if who[piece[0]] is not None and (x := self.heard(piece)) is not None:
                said.setdefault(who[piece[0]], []).append((x, self.seconds(piece)))
        out = {}
        for speaker, found in said.items():
            total = sum(x * min(t, 6.0) for x, t in ([f for f in found if f[1] >= 1.5] or found))
            out[speaker] = total / np.linalg.norm(total)
        return out

    def settle(self, who: list[int | None]) -> list[int | None]:
        """Gives a sentence to the speaker it sounds like. A change in the middle stays when both parts sound like their speakers."""
        who = list(who)
        for _ in range(3):
            centre, changed = self.centres(who), False
            if len(centre) < 2:
                break
            for s in self.sentences:
                parts = self.runs(s, who)
                if len(parts) > 1 and all((x := self.heard(p)) is not None and max(centre, key=lambda c, x=x: float(x @ centre[c])) == who[p[0]] for p in parts):
                    continue
                if (x := self.heard(s)) is None:
                    continue
                near = sorted(centre, key=lambda c, x=x: -float(x @ centre[c]))
                most = max({who[i] for i in s}, key=lambda c, s=s: sum(who[i] == c for i in s))
                if len(parts) > 1 or most not in centre or float(x @ centre[near[0]]) - float(x @ centre[most]) >= NEARER:
                    changed = changed or any(who[i] != near[0] for i in s)
                    for i in s:
                        who[i] = near[0]
            if not changed:
                break
        return who

    def lead(self, piece: list[int], who: int | None, centre: dict[int, np.ndarray]) -> float | None:
        """How much more a piece sounds like its speaker than like anybody else."""
        x = self.heard(piece)
        if x is None or who not in centre or len(centre) < 2:
            return None
        return float(x @ centre[who]) - max(float(x @ c) for s, c in centre.items() if s != who)

    def clearness(self, who: list[int | None]) -> float:
        centre = self.centres(who)
        leads = [d for s in self.sentences for p in self.runs(s, who) if (d := self.lead(p, who[p[0]], centre)) is not None]
        return float(np.mean(leads)) if leads else -1.0

    def believable(self, who: list[int | None]) -> bool:
        """Whether these are really different people. One voice cut in two sounds alike (0.8 and more in the sample recordings, two people at most 0.67) or leaves a single odd sentence over."""
        centre = list(self.centres(who).items())
        spoken = {s: sum(self.seconds(p) for x in self.sentences for p in self.runs(x, who) if who[p[0]] == s) for s, _ in centre}
        return len(centre) > 1 and min(spoken.values()) >= 1.8 and all(float(a @ b) <= 0.75 for i, (_, a) in enumerate(centre) for _, b in centre[i + 1:])

    def afresh(self, people: int) -> list[int | None] | None:
        """Sorts the sentences without the first separation, beginning with the ones that sound least alike."""
        long = [s for s in self.sentences if self.seconds(s) >= 1.0]
        if people < 2 or len(long) < 2 * people:
            return None
        found = np.array([self.heard(s) for s in long])
        alike = found @ found.T
        seeds = [int(i) for i in np.unravel_index(np.argmin(alike), alike.shape)]
        while len(seeds) < people:
            seeds.append(int(np.argmin(alike[:, seeds].max(axis=1))))
        centre = found[seeds]
        for _ in range(20):
            nearest = np.argmax(found @ centre.T, axis=1)
            moved = np.array([found[nearest == k].sum(axis=0) if (nearest == k).any() else centre[k] for k in range(people)])
            moved /= np.linalg.norm(moved, axis=1, keepdims=True)
            if np.allclose(moved, centre):
                break
            centre = moved
        who: list[int | None] = [None] * len(self.words)
        for s in self.sentences:
            if (x := self.heard(s, 0.4)) is not None:
                for i in s:
                    who[i] = int(np.argmax(centre @ x))
        return who


def by_sentence(words: list[Word], voice: Voice, people: int | None = None) -> bool:
    """Voice separation notices a new speaker a little late and misses a short sentence between long ones. People take turns at the end of a sentence,
    so every sentence is compared with the voices of the whole recording. Returns True when the first separation had mixed the voices up and they were sorted anew."""
    voices = _Voices(words, voice)
    first = [w.speaker for w in words]
    found = len({x for x in first if x is not None})
    who, anew = voices.settle(first) if found > 1 else first, False
    if other := voices.afresh(max(found, people or 0)):
        other = voices.settle(other)
        if voices.believable(other) and ((people or 0) > found or voices.clearness(other) > voices.clearness(who) + 0.1):
            who, anew = other, True
    centre = voices.centres(who)
    for piece in (p for s in voices.sentences for p in voices.runs(s, who)):
        lead = voices.lead(piece, who[piece[0]], centre)
        for i in piece:
            if lead is not None:
                words[i].speaker_share = 0.95 if lead >= 0.2 else 0.8 if lead >= NEARER else 0.65 if lead >= 0.05 else 0.5
            elif who[i] != words[i].speaker:
                words[i].speaker_share = 0.5
            words[i].speaker = who[i]
    return anew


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


def _missed(regions: list[tuple[float, float]], words: list[Word], least: float = 1.5) -> list[tuple[float, float]]:
    """Stretches where someone could be heard but no word was recognised."""
    out, times = [], sorted((w.start, w.end) for w in words)
    for start, end in regions:
        at = start
        for a, b in times:
            if b <= at or a >= end:
                continue
            if a - at >= least:
                out.append((at, a))
            at = max(at, b)
        if end - at >= least:
            out.append((at, end))
    return out


def transcribe(recording: sound.Audio, *, model: str | None = None, speakers: int | None = None, progress: Progress = lambda p, s: None) -> tuple[Extraction, dict]:
    """Returns the passages and how they were produced. Roles stay unknown until a person confirms them."""
    name = model or standard()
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
    progress(5, "Finding speech")
    levels = [loudness(recording.samples(c)) for c in channels]
    speaking = [speech_regions(recording.samples(c)) for c in channels]
    hearing = [_joined(found + sound_regions(level, found)) for found, level in zip(speaking, levels, strict=True)]
    if recording.separate_channels:
        usual = [_usual(level, found) for level, found in zip(levels, speaking, strict=True)]
        speaking, hearing = ([own_voice(x[i], levels[i], levels[1 - i], usual[i], usual[1 - i]) for i in (0, 1)] for x in (speaking, hearing))
    words: list[Word] = []
    silent: list[tuple[float, float, int | None]] = []
    language = ""
    for i, channel in enumerate(channels):
        if not speaking[i]:
            continue
        label = "Transcribing" if channel is None else f"Transcribing channel {channel + 1} of 2"
        heard, language = recognise(recording.samples(channel), name, channel, lambda share, i=i, label=label: progress(int(8 + (57 * (i + share)) / len(channels)), label), found=speaking[i], audible=hearing[i])
        words += heard
        silent += [(a, b, channel) for a, b in _missed(hearing[i], heard, 0.9)]
    regions = [r for found in speaking for r in found]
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
        words.sort(key=lambda w: (w.start, w.end))
        turns = separate(recording.samples(), speakers, lambda share: progress(int(66 + 24 * share), "Separating speakers"))
        assign(words, turns)
        _smooth(words)
        progress(90, "Checking the speaker of each sentence")
        anew = by_sentence(words, _voice_of(recording.samples()), speakers)
        method = f"voice separation (pyannote segmentation 3.0 and CAM++), {'sentences sorted anew by voice' if anew else 'each sentence checked by voice'}"
    else:
        method = "none"
    lap("speaker_seconds")
    progress(92, "Building the transcript")
    words.sort(key=lambda w: (w.start, w.end))
    result = _build(words, silent, recording)
    speech = sum(b - a for a, b in regions) / max(1, len(channels))
    for code, message in sound.concerns(recording.quality, speech / recording.seconds):
        result.note(code, message, "warning")
    result.quality |= {"audio": recording.quality, "speech_share": round(speech / recording.seconds, 3), "speakers_found": len({w.speaker for w in words if w.speaker is not None})}
    details = {"asr_model": name, "asr_label": MODELS[name]["label"], "language": language, "diarization": method, "duration_ms": int(recording.seconds * 1000), "timings": timings,
               "real_time_factor": round(sum(timings.values()) / recording.seconds, 2)}
    return result, details


def _joined(regions: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for a, b in sorted(regions):
        if out and a <= out[-1][1] + 0.3:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def _build(words: list[Word], silent: list[tuple[float, float, int | None]], recording: sound.Audio) -> Extraction:
    """The passages in the order in which they began. Both sides of a call keep their sentences whole, even when they talk at once."""
    numbers: dict[int, int] = {}
    items: list[Item] = []
    sides = [[w for w in words if w.channel == c] for c in dict.fromkeys(w.channel for w in words)]
    for group in sorted((g for side in sides for g in passages(side)), key=lambda g: g[0].start):
        heard = "".join(w.text for w in group).strip()
        if not heard:
            continue
        text, repaired = spelling.weights(spelling.usual(heard))
        confidence = sum(w.probability * max(1, len(w.text)) for w in group) / sum(max(1, len(w.text)) for w in group)
        weak = [spelling.usual(w.text.strip()) for w in group if w.probability < CLEAR_WORD]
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
        if repaired:
            flags.append("check_numbers")
        label = None if speaker is None else f"Speaker {numbers.setdefault(speaker, len(numbers) + 1)}"
        items.append(Item(text=text, role="unknown", speaker=label, speaker_confidence=round(share, 2) if speaker is not None else 0.0, confidence=round(confidence, 2),
                          start_ms=int(group[0].start * 1000), end_ms=int(group[-1].end * 1000), flags=flags,
                          meta=({"weak_words": weak[:12]} if weak else {}) | ({"as_heard": heard} if heard.lower() != text.lower() else {})))
    for start, end, channel in silent:
        known = channel is not None  # with one channel for each person the voice is known even when the words are not
        items.append(Item(text=UNCLEAR, role="unknown", speaker=f"Speaker {numbers.setdefault(channel, len(numbers) + 1)}" if known else None, speaker_confidence=0.95 if known else 0.0, confidence=0.0,
                          start_ms=int(start * 1000), end_ms=int(end * 1000), flags=["unclear"] if known else ["unclear", "speaker_unknown"]))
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
