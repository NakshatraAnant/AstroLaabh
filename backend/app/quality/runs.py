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
    "held_out": ("Held-out set", "Labelled synthetic conversations that were not used while the rules and prompts were written. The fairer measure of new material.", ("hw", "hc")),
    "reviewed": ("Reviewed examples", "Conversations in which a reviewer corrected the AI and a second person approved the correction. Shows whether the current version now comes to the same result.", ()),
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


def cases(name: str, s: Session) -> list[dict]:
    """The labelled sets come with the product. Reviewed examples grow in the database."""
    return reviewed(s) if name == "reviewed" else [c for c in benchmark.load(held_out=name == "held_out") if c["id"][:2] in SETS[name][2]]


def reviewed(s: Session) -> list[dict]:
    """Conversations with corrections that a second person approved. A later correction of the same thing replaces an earlier one."""
    rows = s.execute(
        select(m.ReviewerFeedback, m.Conversation.title, m.Conversation.type).join(m.Conversation, m.Conversation.id == m.ReviewerFeedback.conversation_id)
        .where(m.ReviewerFeedback.dataset_status == "approved").order_by(m.ReviewerFeedback.created_at, m.ReviewerFeedback.id))
    found: dict[uuid.UUID, dict] = {}
    for f, title, kind in rows:
        case = found.setdefault(f.conversation_id, {"id": f"r-{f.conversation_id.hex[:12]}", "conversation_id": str(f.conversation_id), "title": title, "type": kind, "corrections": {}})
        subject = tuple(str(f.original.get(k, "")) for k in ("parameter", "ref", "text", "statement", "kind", "title"))
        case["corrections"][f.target_type, subject] = {"target": f.target_type, "about": f.original, "want": f.corrected}
    return [{**c, "corrections": list(c["corrections"].values()), "tests": f"{len(c['corrections'])} approved correction{'s' if len(c['corrections']) > 1 else ''}"} for c in found.values()]


def _content(name: str, case: dict, s: Session) -> dict:
    """What the analysis needs for one case: the lines, what is known about the source, and the rubric that applies."""
    if name != "reviewed":
        return {"lines": checks.lines_of(case), "quality": {}, "rubric": rubrics.rubric_key("call" if case["id"][:2] in ("ca", "hc") else "whatsapp", case["type"])}
    from ..services import pipeline

    c = s.get(m.Conversation, uuid.UUID(case["conversation_id"]))
    return {"lines": pipeline.lines_from(pipeline.utterances(s, c.id)), "quality": dict(c.input_quality or {}), "rubric": rubrics.rubric_key(c.channel, c.type)}


def sync_datasets(s: Session) -> None:
    """Registers the labelled sets that come with the product. A changed set becomes a new version."""
    for key, (title, description, _) in SETS.items():
        found = cases(key, s)
        if not found:
            continue
        version = hashlib.sha256(json.dumps([{**c, "title": None} if key == "reviewed" else c for c in found], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
        if not s.scalar(select(m.EvaluationDataset.id).where(m.EvaluationDataset.name == key, m.EvaluationDataset.version == version)):
            s.add(m.EvaluationDataset(name=key, version=version, description=f"{title}. {description}", is_synthetic=key != "reviewed", case_count=len(found)))
    s.flush()


def latest(s: Session, name: str) -> m.EvaluationDataset | None:
    return s.scalar(select(m.EvaluationDataset).where(m.EvaluationDataset.name == name).order_by(m.EvaluationDataset.created_at.desc()).limit(1))


def start(s: Session, name: str, *, trigger: str, rules_only: bool, only: list[str] | None = None, user_id: uuid.UUID | None = None) -> tuple[m.EvaluationRun, m.Job]:
    sync_datasets(s)
    dataset = latest(s, name)
    chosen = [c["id"] for c in cases(name, s) if not only or c["id"] in only]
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
    """Runs the labelled cases through the same analysis code that customers' conversations use. Nothing about the conversations themselves is changed."""
    from ..services import verification
    from .reference import sample_knowledge

    with session_scope() as s:
        run = s.get(m.EvaluationRun, run_id)
        run.status, run.started_at = "running", now()
        config, name = dict(run.config), s.get(m.EvaluationDataset, run.dataset_id).name
        active = {r.rubric_key: r.definition for r in s.scalars(select(m.RubricVersion).where(m.RubricVersion.status == "active"))}
        chosen = [c for c in cases(name, s) if c["id"] in config["cases"]]
        content = {c["id"]: _content(name, c, s) for c in chosen}
        rules_only = config["rules_only"]
        base = verification.load(s) if name == "reviewed" else sample_knowledge(embeddings=not rules_only)
    if not rules_only:
        benchmark.remember(base, [(content[c["id"]]["lines"], c["type"]) for c in chosen])
    everything, rows = [], []
    try:
        for n, case in enumerate(chosen):
            progress(2 + 95 * n // len(chosen), f"Case {n + 1} of {len(chosen)}: {case['id']}")
            c = content.pop(case["id"])
            draft, found, seconds = benchmark.run_case(case, base, use_model=not rules_only, lines=c["lines"], quality=c["quality"], rubric=active.get(c["rubric"]))
            everything += found
            about = {"conversation_id": case["conversation_id"]} if name == "reviewed" else {"title": case.get("title")}
            rows.append({"case": case["id"], **about, "type": case["type"], "seconds": seconds, "score": draft.overall.score, "checks": checks.as_rows(found)})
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
