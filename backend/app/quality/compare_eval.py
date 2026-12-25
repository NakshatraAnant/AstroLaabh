"""Measures how statements in free words are checked against approved passages: finding the passage, then the model's answer.

    python -m app.quality.compare_eval                    the pairs used while writing the prompt
    python -m app.quality.compare_eval --held-out         the pairs kept for the final measurement
    python -m app.quality.compare_eval --no-model         only which passage is found

The pairs and their labels are in datasets/comparisons.json. All of them are made up.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from ..core.config import get_settings
from ..services import llm, prompts, verification
from ..services.analysis import Reader, closest
from ..services.prompts import Line
from ..services.retrieval import embedder
from ..services.verification import ClaimDraft
from .reference import sample_knowledge

STATUS = {"supports": "supported", "contradicts": "contradicted"}


def expected(pair: dict) -> str:
    """The status a person would give. What no reference covers goes to an expert when it is about effects."""
    return STATUS.get(pair["label"]) or ("requires_expert_review" if pair["topic"] in verification.NEEDS_EXPERT else "not_verifiable")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--held-out", action="store_true")
    parser.add_argument("--no-model", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    pairs = [p for p in json.loads((get_settings().datasets_dir / "comparisons.json").read_text("utf-8"))["pairs"] if p["id"].startswith("h") == args.held_out]
    base = sample_knowledge(embeddings=True)
    drafts = [ClaimDraft("M2", p["statement"], p["topic"], p.get("subject")) for p in pairs]
    found = [closest(d, base) for d in drafts]
    embedder.release()
    rows, started = [], time.monotonic()
    for pair, draft, (fact, around) in zip(pairs, drafts, found, strict=True):
        odds = None
        if fact and not args.no_model:
            lines = [Line("M1", "customer", "Please tell me more."), Line("M2", "team", pair["statement"])]
            odds = Reader(lines, "sales", args.model).ask(prompts.compare(pair["statement"], around)).odds
        status = verification.from_text(draft, odds, fact).status
        rows.append({**pair, "passage": fact.source_text if fact else None, "odds": {k: round(v, 3) for k, v in (odds or {}).items()}, "status": status, "expected": expected(pair), "ok": status == expected(pair)})
        print(f"{pair['id']} {'ok  ' if rows[-1]['ok'] else 'FAIL'} wanted {expected(pair)}, got {status} {rows[-1]['odds']}\n      {pair['statement']}\n      {rows[-1]['passage']}", flush=True)
    right, total = Counter(r["label"] for r in rows if r["ok"]), Counter(r["label"] for r in rows)
    wrong_way = [r["id"] for r in rows if (r["label"], r["status"]) in {("supports", "contradicted"), ("contradicts", "supported")}]
    print("\n" + ", ".join(f"{k}: {right[k]} of {n}" for k, n in total.items()) + f". Turned around: {wrong_way or 'none'}. {time.monotonic() - started:.0f} s")
    if args.out:
        args.out.write_text(json.dumps({"prompt_version": prompts.PROMPT_VERSION, "model": args.model or get_settings().llm_model_file, "right": dict(right), "total": dict(total), "turned_around": wrong_way, "pairs": rows}, ensure_ascii=False, indent=1), "utf-8")
    llm.server.stop()


if __name__ == "__main__":
    main()
