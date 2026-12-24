"""Quality test runs kept in the database, so results before and after a change can be compared."""
from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..core.config import get_settings
from ..core.db import session_scope
from ..core.security import now
from ..domain import rubrics
from ..services import jobs, prompts
from . import benchmark, checks

SETS = {
    "development": ("Development set", "Labelled synthetic conversations used while the rules and prompts were written. Results here are optimistic.", ("wa", "ca")),
    "held_out": ("Held-out set", "Labelled synthetic conversations written after the rules were frozen. The fairer measure of new material.", ("hw", "hc")),
}
WATCHED = ("domain/asks.py", "domain/glossary.py", "domain/language.py", "domain/rubrics.py", "domain/scoring.py", "domain/slots.py", "services/analysis.py", "services/behaviours.py", "services/consultation.py", "services/context.py", "services/prompts.py", "services/verification.py",
           "services/whatsapp_export.py", "services/whatsapp_screenshot.py", "services/transcript_files.py", "services/speech.py", "domain/spelling.py", "services/isolated.py")


@lru_cache
def versions() -> dict[str, str]:
    """What the results depend on. When any of these changes, the tests are due again."""
    from ..services import speech  # brings in the audio libraries, which the rest of the API does not need

    root = Path(__file__).resolve().parents[1]
    code = hashlib.sha256()
    for name in WATCHED:
        code.update((root / name).read_bytes().replace(b"\r\n", b"\n"))
    return {"prompts": prompts.PROMPT_VERSION, "model": get_settings().llm_model_id, "speech_model": speech.standard(), "rules": code.hexdigest()[:12]}


def cases(name: str) -> list[dict]:
    return [c for c in benchmark.load(None) if c["id"][:2] in SETS[name][2]]


def sync_datasets(s: Session) -> None:
    """Registers the labelled sets that come with the product. A changed set becomes a new version."""
    for key, (title, description, _) in SETS.items():
        found = cases(key)
        if not found:
            continue
        version = hashlib.sha256(json.dumps(found, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
        if not s.scalar(select(m.EvaluationDataset.id).where(m.EvaluationDataset.name == key, m.EvaluationDataset.version == version)):
            s.add(m.EvaluationDataset(name=key, version=version, description=f"{title}. {description}", is_synthetic=True, case_count=len(found)))
    s.flush()


def latest(s: Session, name: str) -> m.EvaluationDataset | None:
    return s.scalar(select(m.EvaluationDataset).where(m.EvaluationDataset.name == name).order_by(m.EvaluationDataset.created_at.desc()).limit(1))


def start(s: Session, name: str, *, trigger: str, rules_only: bool, only: list[str] | None = None, user_id: uuid.UUID | None = None) -> tuple[m.EvaluationRun, m.Job]:
    sync_datasets(s)
    dataset = latest(s, name)
    chosen = [c["id"] for c in cases(name) if not only or c["id"] in only]
    run = m.EvaluationRun(dataset_id=dataset.id, status="queued", trigger=trigger[:60], config={**versions(), "rules_only": rules_only, "cases": chosen}, created_by=user_id)
    s.add(run)
    s.flush()
    return run, jobs.enqueue(s, "evaluation_run", payload={"run_id": str(run.id)}, user_id=user_id, attempts=1)


def due(s: Session, name: str = "development") -> str | None:
    """Why the tests should be repeated, or None when the last finished run still matches the running versions."""
    last = s.scalar(select(m.EvaluationRun).join(m.EvaluationDataset).where(m.EvaluationDataset.name == name, m.EvaluationRun.status.in_(("queued", "running", "succeeded"))).order_by(m.EvaluationRun.started_at.desc()).limit(1))
    if last is None:
        return "no test run yet"
    changed = [k.replace("_", " ") for k, v in versions().items() if last.config.get(k) != v]
    return f"changed: {', '.join(changed)}" if changed else None


def execute(run_id: uuid.UUID, progress: Callable[[int, str], None]) -> dict:
    """Runs the labelled cases through the same analysis code that customers' conversations use."""
    from .reference import sample_knowledge

    with session_scope() as s:
        run = s.get(m.EvaluationRun, run_id)
        run.status, run.started_at = "running", now()
        config, name = dict(run.config), s.get(m.EvaluationDataset, run.dataset_id).name
        active = {r.rubric_key: r.definition for r in s.scalars(select(m.RubricVersion).where(m.RubricVersion.status == "active"))}
    chosen = [c for c in cases(name) if c["id"] in config["cases"]]
    rules_only = config["rules_only"]
    base = sample_knowledge(embeddings=not rules_only)
    if not rules_only:
        benchmark.remember(base, chosen)
    everything, rows = [], []
    try:
        for n, case in enumerate(chosen):
            progress(2 + 95 * n // len(chosen), f"Case {n + 1} of {len(chosen)}: {case['id']}")
            key = rubrics.rubric_key("call" if case["id"][:2] in ("ca", "hc") else "whatsapp", case["type"])
            draft, found, seconds = benchmark.run_case(case, base, use_model=not rules_only, rubric=active.get(key))
            everything += found
            rows.append({"case": case["id"], "title": case.get("title"), "type": case["type"], "seconds": seconds, "score": draft.overall.score, "checks": checks.as_rows(found)})
            with session_scope() as s:  # partial results survive a stopped run
                s.get(m.EvaluationRun, run_id).cases = rows
    except BaseException:
        with session_scope() as s:
            row = s.get(m.EvaluationRun, run_id)
            row.status, row.finished_at, row.metrics = "failed", now(), {"areas": checks.summarise(everything)}
        raise
    metrics = {"areas": checks.summarise(everything), "passed": sum(c.ok for c in everything), "total": len(everything), "seconds": round(sum(r["seconds"] for r in rows), 1)}
    with session_scope() as s:
        row = s.get(m.EvaluationRun, run_id)
        row.status, row.finished_at, row.metrics, row.cases = "succeeded", now(), metrics, rows
    return metrics


def compare(before: m.EvaluationRun | None, after: m.EvaluationRun) -> dict | None:
    """Checks that passed before and fail now, and the other way round."""
    if before is None:
        return None
    index = lambda run: {(c["case"], x["area"], x["name"]): x["ok"] for c in run.cases for x in c["checks"]}  # noqa: E731
    old, new = index(before), index(after)
    name = lambda k: {"case": k[0], "area": k[1], "check": k[2]}  # noqa: E731
    return {"run_id": str(before.id), "started_at": before.started_at.isoformat(), "worse": [name(k) for k, ok in new.items() if not ok and old.get(k)], "better": [name(k) for k, ok in new.items() if ok and old.get(k) is False], "compared": len(old.keys() & new.keys())}
