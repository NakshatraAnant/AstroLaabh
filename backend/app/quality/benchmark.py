"""Runs the analysis on labelled conversations and counts how often it agrees with the labels.

    python -m app.quality.benchmark --no-model                     rules only, a few seconds
    python -m app.quality.benchmark --cases wa01,wa02              chosen cases with the default model
    python -m app.quality.benchmark --model llm/Qwen3.5-4B-Q4_K_M.gguf --out results.json
    python -m app.quality.benchmark --held-out                     the cases never used while writing rules and prompts
    python -m app.quality.benchmark --part 2/4 --out part2.json    a share of the cases, for several computers
    python -m app.quality.benchmark --merge part*.json --out all.json

Held-out cases are left out unless they are asked for, so that nobody tunes the rules on them by accident.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from ..core.config import get_settings
from ..domain import rubrics
from ..services import llm, prompts
from ..services.analysis import NEAREST, analyse, looked_up
from ..services.retrieval import embedder
from . import checks
from .reference import sample_knowledge


def load(names: list[str] | None = None, sets: tuple[str, ...] = ("whatsapp", "calls"), held_out: bool = False) -> list[dict]:
    root = Path(get_settings().datasets_dir)
    found = [json.loads(f.read_text(encoding="utf-8")) for s in sets for f in sorted((root / s).glob("*.json"))]
    return [c for c in found if (c["id"] in names if names else c["id"].startswith("h") == held_out)]


def remember(base, conversations: list[tuple[list, str]]) -> None:
    """Looks up the references for every conversation (its lines and type) once and keeps the answers, so the search model can be unloaded."""
    from ..services.verification import from_wording

    found, search = {}, base.index.search
    for lines, kind in conversations:
        for d in from_wording(lines, kind):
            found.setdefault(looked_up(d), search(looked_up(d), NEAREST))
    base.index.search = lambda query, limit=5, category=None, dense=True: found[query] if query in found and limit == NEAREST else search(query, limit, category, dense)
    embedder.release()


def run_case(case: dict, base, *, model_file: str | None = None, use_model: bool = True, lines=None, quality: dict | None = None, rubric: dict | None = None):
    """Analyses one case and compares the result with its labels, or with the corrections of a reviewer."""
    lines = lines or checks.lines_of(case)
    channel = "call" if case["id"].startswith(("ca", "hc")) else "whatsapp"
    rubric = rubric or rubrics.DEFAULTS[rubrics.rubric_key(channel, case["type"])]()
    started = time.monotonic()
    draft = analyse(lines, case["type"], rubric, base, quality=quality or {}, model_file=model_file, use_model=use_model)
    found = checks.agrees(case, draft) if "corrections" in case else checks.check(case, draft, lines)
    return draft, found, round(time.monotonic() - started, 1)


def shorten(result: dict, about: str) -> dict:
    """What belongs in docs/results: the totals and every check that failed, without the answers of the model."""
    cases = [{"case": c["case"], "seconds": c["seconds"], "score": c["score"], "failed": [f"{x['area']}: {x['name']}, expected {x['expected']}, got {x['actual']}" for x in c["checks"] if not x["ok"]]} for c in result["cases"]]
    return {"about": about, "prompt_version": result["prompt_version"], "model": None if result["rules_only"] else Path(result["model"]).name, "areas": result["areas"], "cases": cases}


def merge(files: list[Path], out: str | None, short: str | None = None, about: str = "") -> None:
    parts = [json.loads(f.read_text("utf-8")) for f in files]
    first = {k: parts[0][k] for k in ("prompt_version", "model", "rules_only")}
    if any({k: p[k] for k in first} != first for p in parts):
        raise SystemExit("These results were made with different models or prompts.")
    cases = sorted((c for p in parts for c in p["cases"]), key=lambda c: c["case"])
    areas = checks.summarise([checks.Check(x["area"], x["name"], x["expected"], x["actual"], x["ok"]) for c in cases for x in c["checks"]])
    for area, a in areas.items():
        print(f"{area:18} {a['passed']:4}/{a['total']:<4} {a['share']:5.1f}%")
    seconds = sorted(c["seconds"] for c in cases)
    print(f"{len(cases)} cases, {seconds[len(seconds) // 2]:.0f} s each in the middle, {seconds[-1]:.0f} s the longest")
    result = {**first, "areas": areas, "cases": cases}
    if out:
        Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), "utf-8")
    if short:
        Path(short).write_text(json.dumps(shorten(result, about), ensure_ascii=False, indent=1) + "\n", "utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases")
    parser.add_argument("--sets", default="whatsapp,calls")
    parser.add_argument("--model")
    parser.add_argument("--no-model", action="store_true")
    parser.add_argument("--held-out", action="store_true")
    parser.add_argument("--out")
    parser.add_argument("--part", help="for example 2/4")
    parser.add_argument("--merge", nargs="+", type=Path, help="adds up results that were written with --out")
    parser.add_argument("--short", help="with --merge: writes only totals and failed checks, for docs/results")
    parser.add_argument("--about", default="", help="with --short: one sentence on what was measured")
    parser.add_argument("--all", action="store_true", help="also list the checks that passed")
    args = parser.parse_args()
    if args.merge:
        return merge(args.merge, args.out, args.short, args.about)
    base = sample_knowledge(embeddings=not args.no_model)
    everything, report = [], []
    cases = load(args.cases.split(",") if args.cases else None, tuple(args.sets.split(",")), args.held_out)
    if args.part:
        number, of = map(int, args.part.split("/"))
        cases = cases[number - 1::of]
    if not args.no_model:  # search first for all cases, then let the language model have the memory
        remember(base, [(checks.lines_of(c), c["type"]) for c in cases])
    for case in cases:
        draft, found, seconds = run_case(case, base, model_file=args.model, use_model=not args.no_model)
        everything += found
        failed = [c for c in found if not c.ok]
        print(f"{case['id']} {seconds:5.1f}s score {draft.overall.score} coverage {draft.overall.coverage:g}%  {len(found) - len(failed)}/{len(found)} checks passed", flush=True)
        for c in found if args.all else failed:
            print(f"      {'ok  ' if c.ok else 'FAIL'} {c.area}: {c.name} — expected {c.expected}, got {c.actual}")
        report.append({"case": case["id"], "seconds": seconds, "score": draft.overall.score, "usage": draft.usage, "checks": checks.as_rows(found), "answers": draft.answers,
                       "claims": [{"ref": c.draft.ref, "statement": c.draft.statement, "status": c.status, "why": c.explanation, "source": c.source.source_text[:200] if getattr(c, "source", None) and hasattr(c.source, "source_text") else None} for c in draft.claims],
                       "facts": draft.facts, "summary": draft.customer_report})
    print()
    for area, a in checks.summarise(everything).items():
        print(f"{area:18} {a['passed']:4}/{a['total']:<4} {a['share']:5.1f}%")
    if args.out:
        Path(args.out).write_text(json.dumps({"prompt_version": prompts.PROMPT_VERSION, "model": args.model or llm.standard(), "rules_only": args.no_model, "areas": checks.summarise(everything), "cases": report}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    llm.server.stop()


if __name__ == "__main__":
    main()
