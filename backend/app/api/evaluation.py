"""AI quality tests: labelled cases, test runs and comparison with earlier runs."""
from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import Field
from sqlalchemy import func, select

from .. import models as m
from ..core.errors import conflict, not_found
from ..quality import runs
from ..services import jobs
from .deps import Db, User, log, requires
from .schemas import Body, iso, page

router = APIRouter(prefix="/evaluation", tags=["evaluation"], dependencies=[requires("evaluation.run")])


@router.get("/overview")
def overview(s: Db) -> dict:
    """The labelled sets, what is running now, and whether a change made new tests necessary."""
    runs.sync_datasets(s)
    sets = []
    for key, (title, description, _) in runs.SETS.items():
        dataset, found = runs.latest(s, key), runs.cases(key, s)
        if dataset is None or not found:
            continue
        last = s.scalar(select(m.EvaluationRun).join(m.EvaluationDataset).where(m.EvaluationDataset.name == key, m.EvaluationRun.status == "succeeded").order_by(m.EvaluationRun.started_at.desc()).limit(1))
        sets.append({"key": key, "title": title, "description": description, "cases": dataset.case_count, "synthetic": dataset.is_synthetic, "version": dataset.version, "last_run": run_view(last) if last else None, "due": runs.due(s, key),
                     "case_list": [{"id": c["id"], "title": c.get("title"), "type": c["type"], "tests": c.get("tests") or c.get("purpose")} for c in found]})
    examples = dict(s.execute(select(m.ReviewerFeedback.dataset_status, func.count()).group_by(m.ReviewerFeedback.dataset_status)).all())
    return {"sets": sets, "versions": runs.versions(), "reviewer_examples": {"approved": examples.get("approved", 0), "pending": examples.get("pending", 0)}}


def run_view(r: m.EvaluationRun, full: bool = False) -> dict:
    out = {"id": str(r.id), "status": r.status, "trigger": r.trigger, "config": {k: v for k, v in r.config.items() if k != "cases"}, "case_count": len(r.config.get("cases", [])), "metrics": r.metrics, "started_at": iso(r.started_at), "finished_at": iso(r.finished_at)}
    return {**out, "cases": r.cases} if full else out


class NewRun(Body):
    dataset: Literal["development", "held_out", "reviewed"] = "development"
    rules_only: bool = False
    cases: list[str] | None = Field(default=None, max_length=100)


@router.post("/runs", status_code=202)
def start(body: NewRun, user: User, s: Db) -> dict:
    """Runs the labelled test conversations through the current rules, prompts and model."""
    if s.scalar(select(m.Job.id).where(m.Job.kind == "evaluation_run", m.Job.status.in_(("queued", "running"))).limit(1)):
        raise conflict("already_running", "A quality test is already running.")
    if not runs.cases(body.dataset, s):
        raise not_found("This test set")
    run, job = runs.start(s, body.dataset, trigger="Started by hand", rules_only=body.rules_only, only=body.cases, user_id=user.id)
    log(s, user, "evaluation.started", "evaluation_run", run.id, dataset=body.dataset, rules_only=body.rules_only)
    return {"run": run_view(run), "job": jobs.view(job)}


@router.get("/runs")
def history(s: Db, dataset: Literal["development", "held_out", "reviewed"] | None = None, offset: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=100)] = 25) -> dict:
    """Earlier test runs, newest first."""
    base = select(m.EvaluationRun, m.EvaluationDataset.name).join(m.EvaluationDataset)
    if dataset:
        base = base.where(m.EvaluationDataset.name == dataset)
    total = s.scalar(select(func.count()).select_from(base.subquery()))
    rows = s.execute(base.order_by(m.EvaluationRun.started_at.desc()).offset(offset).limit(limit)).all()
    return page([{**run_view(r), "dataset": n} for r, n in rows], total, offset, limit)


@router.get("/runs/{run_id}")
def detail(run_id: uuid.UUID, s: Db) -> dict:
    """One test run with every check, and what became better or worse since the run before."""
    r = s.get(m.EvaluationRun, run_id)
    if r is None:
        raise not_found("This test run")
    before = s.scalar(select(m.EvaluationRun).where(m.EvaluationRun.dataset_id == r.dataset_id, m.EvaluationRun.status == "succeeded", m.EvaluationRun.started_at < r.started_at, m.EvaluationRun.config["rules_only"].as_boolean() == r.config["rules_only"]).order_by(m.EvaluationRun.started_at.desc()).limit(1))
    seen = run_view(r, True)
    about = [uuid.UUID(c["conversation_id"]) for c in seen["cases"] if c.get("conversation_id")]  # titles are looked up, because a stored run must not keep them
    titles = {str(i): title for i, title in s.execute(select(m.Conversation.id, m.Conversation.title).where(m.Conversation.id.in_(about)))} if about else {}
    seen["cases"] = [{"title": titles.get(c.get("conversation_id"), "Deleted conversation"), **c} for c in seen["cases"]]
    return {**seen, "dataset": s.get(m.EvaluationDataset, r.dataset_id).name, "comparison": runs.compare(before, r)}
