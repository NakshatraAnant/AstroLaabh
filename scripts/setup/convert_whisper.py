"""Converts a Whisper checkpoint (safetensors) to the CTranslate2 format used for fast CPU transcription.

The usual converter needs PyTorch and Transformers, which are large downloads only used once. This script reads
the published weights directly with numpy and writes 8-bit weights. The weights themselves are not retrained.

    python scripts/setup/convert_whisper.py models/src/hinglish-swift models/asr/hinglish-swift
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from ctranslate2.specs import common_spec, whisper_spec

# Published in the generation_config.json of openai/whisper-base and openai/whisper-large-v3-turbo
BASE_HEADS = {(6, 8): [[3, 1], [4, 2], [4, 3], [4, 7], [5, 1], [5, 2], [5, 4], [5, 6]], (4, 20): [[2, 4], [2, 11], [3, 3], [3, 6], [3, 11], [3, 14]]}
_TYPES = {"F16": np.float16, "F32": np.float32, "F64": np.float64, "I64": np.int64}


class Weights:
    """Reads tensors one at a time from a safetensors file, so a large model does not have to fit in memory."""

    def __init__(self, path: Path):
        with path.open("rb") as fh:
            size = int.from_bytes(fh.read(8), "little")
            self.header = json.loads(fh.read(size))
        self.header.pop("__metadata__", None)
        self.data = np.memmap(path, dtype=np.uint8, mode="r", offset=8 + size)
        self.used: set[str] = set()

    def __call__(self, name: str) -> np.ndarray:
        entry = self.header[name]
        if entry["dtype"] == "BF16":  # the upper half of a 32-bit float
            start, end = entry["data_offsets"]
            self.used.add(name)
            half = np.frombuffer(self.data[start:end].tobytes(), dtype=np.uint16)
            return (half.astype(np.uint32) << 16).view(np.float32).reshape(entry["shape"])
        if entry["dtype"] not in _TYPES:
            raise SystemExit(f"{name} is stored as {entry['dtype']}, which this script does not read.")
        start, end = entry["data_offsets"]
        self.used.add(name)
        return np.frombuffer(self.data[start:end].tobytes(), dtype=_TYPES[entry["dtype"]]).reshape(entry["shape"]).astype(np.float32)

    def has(self, name: str) -> bool:
        return name in self.header


def linear(spec, w: Weights, name: str) -> None:
    spec.weight = w(f"{name}.weight")
    if w.has(f"{name}.bias"):
        spec.bias = w(f"{name}.bias")


def norm(spec, w: Weights, name: str) -> None:
    spec.gamma, spec.beta = w(f"{name}.weight"), w(f"{name}.bias")


def attention(spec, w: Weights, name: str, own: bool) -> None:
    parts = []
    for part in ("q_proj", "k_proj", "v_proj"):
        layer = common_spec.LinearSpec()
        linear(layer, w, f"{name}.{part}")
        weight = layer.weight
        bias = layer.bias if isinstance(layer.bias, np.ndarray) else np.zeros(weight.shape[0], np.float32)  # Whisper has no bias on keys
        parts.append((weight, bias))

    def fuse(target, chosen) -> None:
        target.weight = np.concatenate([c[0] for c in chosen])
        target.bias = np.concatenate([c[1] for c in chosen])

    if own:
        fuse(spec.linear[0], parts)
    else:
        fuse(spec.linear[0], parts[:1])
        fuse(spec.linear[1], parts[1:])
    linear(spec.linear[-1], w, f"{name}.out_proj")


def layers(specs, w: Weights, side: str) -> None:
    for i, spec in enumerate(specs):
        at = f"model.{side}.layers.{i}"
        attention(spec.self_attention, w, f"{at}.self_attn", True)
        norm(spec.self_attention.layer_norm, w, f"{at}.self_attn_layer_norm")
        if side == "decoder":
            attention(spec.attention, w, f"{at}.encoder_attn", False)
            norm(spec.attention.layer_norm, w, f"{at}.encoder_attn_layer_norm")
        linear(spec.ffn.linear_0, w, f"{at}.fc1")
        linear(spec.ffn.linear_1, w, f"{at}.fc2")
        norm(spec.ffn.layer_norm, w, f"{at}.final_layer_norm")


def vocabulary(source: Path, size: int) -> list[str]:
    tokenizer = json.loads((source / "tokenizer.json").read_text(encoding="utf-8"))
    ids = dict(tokenizer["model"]["vocab"])
    ids.update({t["content"]: t["id"] for t in tokenizer.get("added_tokens", [])})
    tokens = [t for t, _ in sorted(ids.items(), key=lambda x: x[1])][:size]
    return tokens + [f"<|{i * 0.02:.2f}|>" for i in range(size - len(tokens))]


def convert(source: Path, target: Path, quantization: str) -> None:
    config = json.loads((source / "config.json").read_text(encoding="utf-8"))
    generation = json.loads((source / "generation_config.json").read_text(encoding="utf-8"))
    w = Weights(source / "model.safetensors")
    spec = whisper_spec.WhisperSpec(config["encoder_layers"], config["encoder_attention_heads"], config["decoder_layers"], config["decoder_attention_heads"])
    for n in (1, 2):
        conv = getattr(spec.encoder, f"conv{n}")
        conv.weight, conv.bias = w(f"model.encoder.conv{n}.weight"), w(f"model.encoder.conv{n}.bias")
    for side in ("encoder", "decoder"):
        part = getattr(spec, side)
        part.position_encodings.encodings = w(f"model.{side}.embed_positions.weight")
        norm(part.layer_norm, w, f"model.{side}.layer_norm")
        layers(part.layer, w, side)
    embedding = w("model.decoder.embed_tokens.weight")
    spec.decoder.embeddings.weight = embedding
    spec.decoder.projection.weight = w("proj_out.weight") if w.has("proj_out.weight") else embedding
    spec.config.suppress_ids = generation.get("suppress_tokens") or []
    spec.config.suppress_ids_begin = generation.get("begin_suppress_tokens") or [220, 50257]
    # Word times need to know which attention heads follow the audio. Fine-tuned models often leave this out;
    # they keep the heads of the model they were trained from.
    heads = generation.get("alignment_heads") or BASE_HEADS.get((config["decoder_layers"], config["decoder_attention_heads"]))
    spec.config.alignment_heads = heads or [[layer, head] for layer in range(config["decoder_layers"] // 2, config["decoder_layers"]) for head in range(config["decoder_attention_heads"])]
    if generation.get("lang_to_id"):
        spec.config.lang_ids = sorted(generation["lang_to_id"].values())
    spec.register_vocabulary(vocabulary(source, config["vocab_size"]))
    left = set(w.header) - w.used
    if left:
        raise SystemExit(f"Some weights were not used, so the layout is not what this script expects: {sorted(left)[:5]}")
    spec.validate()
    spec.optimize(quantization=quantization)
    target.mkdir(parents=True, exist_ok=True)
    spec.save(str(target))
    for name in ("tokenizer.json", "preprocessor_config.json"):
        if (source / name).exists():
            shutil.copy2(source / name, target / name)
    print(f"wrote {target} ({sum(f.stat().st_size for f in target.iterdir()) / 1e6:.0f} MB, {quantization})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--quantization", default="int8")
    args = parser.parse_args()
    convert(args.source, args.target, args.quantization)
