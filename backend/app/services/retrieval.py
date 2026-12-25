"""Finds approved passages relevant to a question or statement.

Combines word matching (after folding Hinglish spellings and gemstone names to one form) with multilingual
embeddings. The library is small, so vectors are compared exactly in memory; see docs/ARCHITECTURE_DECISIONS.md.
"""
from __future__ import annotations

import gc
import logging
import math
import threading
import uuid
from collections import Counter
from dataclasses import dataclass

import numpy as np

from ..core.config import get_settings
from ..domain import glossary as g

log = logging.getLogger("astro.retrieval")
_STOP = {g.fold(w) for w in "a an the is are of for to in on and or it this that with be as at by from ka ki ke hai hain ko se me mein aur ya ye yeh wo kya".split()}


def terms(text: str) -> list[str]:
    words = [w for w, _, _ in g.tokens(text) if w not in _STOP and len(w) > 1]
    for kind in ("gemstone", "metal", "finger", "day", "planet"):
        words += [f"{kind}:{key}" for key in g.keys(kind, text)]
    return words


class Embedder:
    """multilingual-e5-small, int8, on CPU. Loaded on first use."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._session = self._tokenizer = None

    @property
    def available(self) -> bool:
        settings = get_settings()
        return settings.retrieval_dense and (settings.models_dir / "embed" / "onnx" / "model_quantized.onnx").is_file()

    def encode(self, texts: list[str], kind: str) -> np.ndarray:
        with self._lock:
            if self._session is None:
                import onnxruntime as ort
                from tokenizers import Tokenizer

                folder = get_settings().models_dir / "embed"
                options = ort.SessionOptions()
                options.intra_op_num_threads = 4
                options.enable_cpu_mem_arena = False  # hand memory back between batches
                options.enable_mem_pattern = False
                self._session = ort.InferenceSession(str(folder / "onnx" / "model_quantized.onnx"), options, providers=["CPUExecutionProvider"])
                self._tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
                self._tokenizer.enable_truncation(384)
                self._tokenizer.enable_padding(pad_id=1, pad_token="<pad>")  # noqa: S106
        vectors = []
        needed = {i.name for i in self._session.get_inputs()}
        for i in range(0, len(texts), 4):
            batch = self._tokenizer.encode_batch([f"{kind}: {t}" for t in texts[i:i + 4]])
            ids = np.array([b.ids for b in batch], dtype=np.int64)
            mask = np.array([b.attention_mask for b in batch], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
            hidden = self._session.run(None, {k: v for k, v in feed.items() if k in needed})[0]
            pooled = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            vectors.append(pooled / np.linalg.norm(pooled, axis=1, keepdims=True))
        return np.concatenate(vectors).astype(np.float32)

    def release(self) -> None:
        with self._lock:
            loaded, self._session, self._tokenizer = self._session is not None, None, None
        if loaded:
            gc.collect()


embedder = Embedder()


@dataclass(frozen=True)
class Entry:
    id: uuid.UUID
    version_id: uuid.UUID
    title: str
    category: str
    heading: str | None
    location: str | None
    text: str
    is_sample: bool
    vector: np.ndarray | None = None


@dataclass(frozen=True)
class Hit:
    entry: Entry
    score: float
    lexical: float
    dense: float | None


class Index:
    def __init__(self, entries: list[Entry]):
        self.entries = entries
        self.documents = [Counter(terms(f"{e.heading or ''} {e.text}")) for e in entries]
        self.lengths = [sum(d.values()) or 1 for d in self.documents]
        self.average = sum(self.lengths) / len(entries) if entries else 1
        frequency = Counter(t for d in self.documents for t in d)
        self.idf = {t: math.log(1 + (len(entries) - n + 0.5) / (n + 0.5)) for t, n in frequency.items()}
        have = [e.vector for e in entries]
        self.matrix = np.stack(have) if entries and all(v is not None for v in have) else None

    def search(self, query: str, limit: int = 5, category: str | None = None, dense: bool = True) -> list[Hit]:
        """dense=False uses word matching only, which needs no model in memory."""
        if not self.entries:
            return []
        wanted = terms(query)
        lexical = np.array([
            sum(self.idf.get(t, 0) * d[t] * 2.2 / (d[t] + 1.2 * (0.25 + 0.75 * n / self.average)) for t in wanted if t in d)
            for d, n in zip(self.documents, self.lengths, strict=True)
        ])
        best = sum(sorted((self.idf.get(t, 0) * 2.2 for t in set(wanted)), reverse=True)[:8]) or 1.0
        lexical = np.clip(lexical / best, 0, 1)
        meaning = None
        if dense and self.matrix is not None and embedder.available:
            try:
                # e5 similarities sit between about 0.7 and 0.95; stretch that range to 0-1
                meaning = np.clip((self.matrix @ embedder.encode([query], "query")[0] - 0.75) / 0.17, 0, 1)
            except Exception:
                log.exception("embedding search failed; using word matching only")
        combined = lexical if meaning is None else 0.5 * lexical + 0.5 * meaning
        order = [i for i in np.argsort(-combined) if category is None or self.entries[i].category == category][:limit]
        return [Hit(self.entries[i], round(float(combined[i]), 3), round(float(lexical[i]), 3), None if meaning is None else round(float(meaning[i]), 3)) for i in order if combined[i] > 0.08]
