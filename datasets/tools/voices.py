"""Speaks the labelled sample calls with an open-source voice model (Kokoro 82M, Apache-2.0).

Development tool only. Hindi is written in Devanagari and English in Latin letters, so mixed sentences are
pronounced the way people say them. espeak-ng (GPL-3.0) supplies the pronunciation; it is not part of the product.
"""
from __future__ import annotations

import ctypes
import hashlib
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "models/tts/kokoro-int8-multi-lang-v1_0"
RATE = 24_000
VOICES = {"bella": 2, "heart": 3, "sarah": 9, "fenrir": 14, "michael": 16, "onyx": 17, "emma": 21, "isabella": 22, "george": 26, "alpha": 31, "beta": 32, "omega": 33, "psi": 34}
_JOINED = {"a^ɪ": "I", "a^ʊ": "W", "d^z": "ʣ", "d^ʒ": "ʤ", "e^ɪ": "A", "o^ʊ": "O", "ə^ʊ": "Q", "t^s": "ʦ", "t^ʃ": "ʧ", "ɔ^ɪ": "Y"}


@lru_cache
def _espeak():
    import espeakng_loader

    lib = ctypes.cdll.LoadLibrary(espeakng_loader.get_library_path())
    if lib.espeak_Initialize(2, 0, str(MODEL).encode(), 0) < 0:
        raise RuntimeError("espeak-ng could not start")
    lib.espeak_TextToPhonemes.restype = ctypes.c_char_p
    return lib


def _sounds(text: str, language: str) -> str:
    lib = _espeak()
    if lib.espeak_SetVoiceByName(language.encode()) != 0:
        raise RuntimeError(f"no pronunciation for {language}")
    raw = ctypes.create_string_buffer(text.encode())
    at, out = ctypes.c_void_p(ctypes.addressof(raw)), []
    while at.value:
        out.append(lib.espeak_TextToPhonemes(ctypes.byref(at), 1, 0x02 | (ord("^") << 8) | 0x80).decode())
    joined = " ".join(out)
    for a, b in _JOINED.items():
        joined = joined.replace(a, b)
    return unicodedata.normalize("NFD", joined.replace("^", "").replace("ç", "\0")).replace("\0", "ç")


def pronounce(text: str) -> str:
    """Every run of Devanagari is read as Hindi, everything else as English. Punctuation is kept for the melody."""
    out = []
    for part in re.findall(r"[\u0900-\u097f\s]+|[^\u0900-\u097f]+", text):
        language = "hi" if re.search(r"[\u0900-\u097f]", part) else "en-us"
        for chunk, mark in re.findall(r"([^.,;:!?।]*)([.,;:!?।]?)", part):
            if chunk.strip():
                out.append(" " + _sounds(chunk.strip(), language).strip())
            out.append({"।": "."}.get(mark, mark))
    return "".join(out).strip()


@lru_cache
def _model():
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 6
    session = ort.InferenceSession(str(MODEL / "model.int8.onnx"), options, providers=["CPUExecutionProvider"])
    voices = np.fromfile(MODEL / "voices.bin", dtype=np.float32).reshape(-1, 510, 1, 256)
    symbols = {}
    for line in (MODEL / "tokens.txt").read_text(encoding="utf-8").splitlines():
        symbol, number = line.rsplit(" ", 1)
        symbols[symbol] = int(number)
    return session, voices, symbols


def speak(text: str, voice: str, speed: float = 1.0) -> np.ndarray:
    """24 kHz samples. Results are cached, because this model is slow without a graphics card."""
    cache = ROOT / ".runtime/voices" / (hashlib.sha256(f"{text}|{voice}|{speed}|2".encode()).hexdigest()[:24] + ".npy")
    if cache.is_file():
        return np.load(cache).astype(np.float32) / 32767
    session, voices, symbols = _model()
    pieces, sentences = [], re.findall(r"[^.!?।]+[.!?।]*", text)
    for sentence in sentences:
        ids = [symbols[c] for c in pronounce(sentence) if c in symbols][:509]
        if not ids:
            continue
        audio = session.run(None, {"tokens": np.array([[0, *ids, 0]], dtype=np.int64), "style": voices[VOICES[voice], len(ids)].astype(np.float32), "speed": np.array([speed], dtype=np.float32)})[0]
        pieces.append(np.asarray(audio, dtype=np.float32).reshape(-1))
    out = _trim(np.concatenate(pieces))
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, (np.clip(out, -1, 1) * 32767).astype(np.int16))
    return out


def _trim(samples: np.ndarray, level: float = 0.01) -> np.ndarray:
    """Removes silence at both ends, so that the labelled times are the times of the voice."""
    loud = np.flatnonzero(np.abs(samples) > level)
    return samples[max(0, loud[0] - 240): loud[-1] + 480] if len(loud) else samples
