"""Runs the analysis on labelled conversations and counts how often it agrees with the labels.

    python -m app.quality.benchmark --no-model                     rules only, a few seconds
    python -m app.quality.benchmark --cases wa01,wa02              chosen cases with the default model
    python -m app.quality.benchmark --model llm/Qwen3.5-4B-Q4_K_M.gguf --out results.json
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from ..core.config import get_settings
from ..domain import rubrics
from ..services import llm, prompts
from ..services.analysis import analyse
from ..services.retrieval import embedder
from . import checks
from .reference import sample_knowledge


def load(names: list[str] | None = None, sets: tuple[str, ...] = ("whatsapp", "calls")) -> list[dict]:
    root = Path(get_settings().datasets_dir)
    found = [json.loads(f.read_text(encoding="utf-8")) for s in sets for f in sorted((root / s).glob("*.json"))]
    return [c for c in found if names is None or c["id"] in names]


def remember(base, cases: list[dict]) -> None:
    """Looks up the references for every case once and keeps the answers, so the search model can be unloaded."""
    from ..services.verification import from_wording

    found, search = {}, base.index.search
    for case in cases:
        for d in from_wording(checks.lines_of(case), case["type"]):
            found.setdefault(d.statement, search(d.statement, 1))
    base.index.search = lambda query, limit=5, category=None, dense=True: found[query] if query in found and limit == 1 else search(query, limit, category, dense)
    embedder.release()


def run_case(case: dict, base, *, model_file: str | None = None, use_model: bool = True, lines=None, quality: dict | None = None, rubric: dict | None = None):
    lines = lines or checks.lines_of(case)
    channel = "call" if case["id"].startswith(("ca", "hc")) else "whatsapp"
    rubric = rubric or rubrics.DEFAULTS[rubrics.rubric_key(channel, case["type"])]()
    started = time.monotonic()
    draft = analyse(lines, case["type"], rubric, base, quality=quality or {}, model_file=model_file, use_model=use_model)
    found = checks.check(case, draft, lines)
    return draft, found, round(time.monotonic() - started, 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases")
    parser.add_argument("--sets", default="whatsapp,calls")
    parser.add_argument("--model")
    parser.add_argument("--no-model", action="store_true")
    parser.add_argument("--out")
    parser.add_argument("--all", action="store_true", help="also list the checks that passed")
    args = parser.parse_args()
    base = sample_knowledge(embeddings=not args.no_model)
    everything, report = [], []
    cases = load(args.cases.split(",") if args.cases else None, tuple(args.sets.split(",")))
    if not args.no_model:  # search first for all cases, then let the language model have the memory
        remember(base, cases)
    for case in cases:
        draft, found, seconds = run_case(case, base, model_file=args.model, use_model=not args.no_model)
        everything += found
        failed = [c for c in found if not c.ok]
        print(f"{case['id']} {seconds:5.1f}s score {draft.overall.score} coverage {draft.overall.coverage:g}%  {len(found) - len(failed)}/{len(found)} checks passed", flush=True)
        for c in found if args.all else failed:
            print(f"      {'ok  ' if c.ok else 'FAIL'} {c.area}: {c.name} — expected {c.expected}, got {c.actual}")
        report.append({"case": case["id"], "seconds": seconds, "score": draft.overall.score, "usage": draft.usage, "checks": checks.as_rows(found)})
    print()
    for area, a in checks.summarise(everything).items():
        print(f"{area:18} {a['passed']:4}/{a['total']:<4} {a['share']:5.1f}%")
    if args.out:
        Path(args.out).write_text(json.dumps({"prompt_version": prompts.PROMPT_VERSION, "model": args.model or get_settings().llm_model_file, "rules_only": args.no_model, "areas": checks.summarise(everything), "cases": report}, ensure_ascii=False, indent=1), encoding="utf-8")
    llm.server.stop()


if __name__ == "__main__":
    main()
