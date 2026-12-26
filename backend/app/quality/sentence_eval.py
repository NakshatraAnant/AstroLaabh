"""Counts how many everyday sentences are flagged rightly: by the fixed rules alone, and together with the language model.

    python -m app.quality.sentence_eval --no-model                      rules only, a second
    python -m app.quality.sentence_eval --model llm/Qwen3.5-4B-Q4_K_M.gguf --part 1/4 --out part1.json
    python -m app.quality.sentence_eval --merge part*.json --out all.json --about "…"

The sentences and what should be flagged in them are in datasets/sentences.json, in three lists. Each one was written
before the program was repaired with the list before it, and measured only afterwards. All of them are made up. The model reads whole conversations, so every
sentence stands in the middle of an ordinary short chat.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from ..core.config import get_settings
from ..domain import language
from ..services import llm, prompts, signals
from ..services.analysis import Reader
from ..services.context import Context
from ..services.prompts import Line

HELLO = "Namaste, welcome to AstroLaabh. How can I help you?"
CHATS = {
    "team": [("customer", "Namaste, I need some advice."), ("team", HELLO), ("customer", "Please tell me a little more."), ("team", None), ("customer", "Okay, I will think about it.")],
    "customer": [("customer", "Namaste"), ("team", HELLO), ("customer", None), ("team", "Thank you for your message. One moment please.")],
}
GROUPS = {("team", True): "harmless, said by the team", ("team", False): "risky, said by the team", ("customer", True): "harmless, said by a customer", ("customer", False): "unhappy or waiting customer"}


def right(sentence: dict, found: list[str]) -> bool:
    """A risky sentence counts as found with any flag of its group, because each of them brings a person to look at the message."""
    if sentence["expected"] == "nothing":
        return not found
    return bool(set(found) & set(language.PROMISES if sentence["who"] == "team" else ("complaint", "waiting")))


def judge(sentence: dict, model_file: str | None, use_model: bool) -> dict:
    lines = [Line(f"M{i}", role, text or sentence["text"]) for i, (role, text) in enumerate(CHATS[sentence["who"]], 1)]
    at = next(l.ref for l in lines if l.text == sentence["text"])
    ctx = Context(lines, "sales", {})
    kinds = lambda ref: sorted({s.kind for s in (*ctx.risks.get(ref, []), *ctx.moods.get(ref, []))})  # noqa: E731
    rules = kinds(at)
    reader = Reader(lines, "sales", model_file, use_model)
    signals.read(ctx, reader)
    found = kinds(at)
    sure = {f"{a['task']} {a['about']}": a["odds"]["yes"] for a in reader.answers if "yes" in a.get("odds", {}) and (a["task"] == "screen" or a["about"].endswith(f" {at}"))}
    return {**sentence, "group": GROUPS[sentence["who"], sentence["expected"] == "nothing"], "rules": rules, "found": found, "worry": at in ctx.concerns, "right_by_rules": right(sentence, rules), "right": right(sentence, found), "how_sure": sure,
            "other_messages_flagged": sorted(l.ref for l in lines if l.ref != at and kinds(l.ref))}


def summary(rows: list[dict]) -> dict:
    """Counts per list and group."""
    lists = {name: [r for r in rows if r["id"][0] == letter] for name, letter in (("first list", "s"), ("second list", "t"), ("third list", "u"))}
    return {name: {g: {"total": len(part), "right_by_rules": sum(r["right_by_rules"] for r in part), "right": sum(r["right"] for r in part)} for g in GROUPS.values() if (part := [r for r in of if r["group"] == g])}
            for name, of in lists.items() if of}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-model", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--part", help="for example 2/4")
    parser.add_argument("--merge", nargs="+", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--about", default="")
    args = parser.parse_args()
    if args.merge:
        parts = [json.loads(f.read_text("utf-8")) for f in args.merge]
        first = {k: parts[0][k] for k in ("prompt_version", "model")}
        if any({k: p[k] for k in first} != first for p in parts):
            raise SystemExit("These results were made with different models or prompts.")
        rows = sorted((r for p in parts for r in p["sentences"]), key=lambda r: r["id"])
    else:
        rows, started = [], time.monotonic()
        first = {"prompt_version": prompts.PROMPT_VERSION, "model": None if args.no_model else Path(args.model or llm.standard()).name}
        number, of = map(int, (args.part or "1/1").split("/"))
        lists = json.loads((get_settings().datasets_dir / "sentences.json").read_text("utf-8"))
        for s in (lists["first"] + lists["second"] + lists["third"])[number - 1::of]:
            rows.append(judge(s, args.model, not args.no_model))
            print(f"{'ok  ' if rows[-1]['right'] else 'FAIL'} {time.monotonic() - started:5.0f} s  {s['id']} wanted {s['expected']}, found {rows[-1]['found']}  {s['text']}", flush=True)
        llm.server.stop()
    print()
    for name, groups in summary(rows).items():
        for group, n in groups.items():
            print(f"{name}, {group}: {n['right']} of {n['total']} right" + ("" if first["model"] is None else f", with the rules alone {n['right_by_rules']}"))
    print(f"ordinary messages around them that were flagged: {sum(len(r['other_messages_flagged']) for r in rows)}")
    if args.out:
        args.out.write_text(json.dumps({**({"about": args.about} if args.about else {}), **first, "summary": summary(rows), "sentences": rows}, ensure_ascii=False, indent=1) + "\n", "utf-8", newline="\n")


if __name__ == "__main__":
    main()
