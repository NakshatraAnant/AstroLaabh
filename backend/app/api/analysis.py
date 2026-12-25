"""Results of the analysis and the human decisions about them: scores, claims, risks, follow-ups and feedback."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import Field, model_validator
from sqlalchemy import case, func, or_, select

from .. import models as m
from ..core.errors import conflict, invalid, not_found
from ..core.security import now
from ..services import pipeline, reports
from .conversations import current, visible
from .deps import Db, User, log
from .schemas import Body, Reason, Short, ident, iso, page

router = APIRouter(tags=["analysis"])
Offset, Limit = Annotated[int, Query(ge=0)], Annotated[int, Query(ge=1, le=100)]
SEVERITY = case({"high": 0, "medium": 1, "low": 2}, value=m.Finding.severity)
PRIORITY = case({"high": 0, "medium": 1, "low": 2}, value=m.FollowUp.priority)


@router.get("/conversations/{conversation_id}/analysis")
def report_card(conversation_id: uuid.UUID, user: User, s: Db, revision: int | None = None) -> dict:
    """The current report card, or an earlier one. Earlier results are kept exactly as they were."""
    user.need("internal_reports.view")
    c = visible(s, conversation_id)
    analysis = current(s, c.id) if revision is None else s.scalar(select(m.Analysis).where(m.Analysis.conversation_id == c.id, m.Analysis.revision == revision))
    if analysis is None:
        raise not_found("An analysis of this conversation")
    history = s.execute(select(m.Analysis.revision, m.Analysis.overall_score, m.Analysis.evidence_coverage, m.Analysis.created_at, m.Analysis.is_current, m.RubricVersion.version).join(m.RubricVersion, m.RubricVersion.id == m.Analysis.rubric_version_id).where(m.Analysis.conversation_id == c.id).order_by(m.Analysis.revision.desc()))
    return {**reports.card(s, c, analysis), "history": [{"revision": r, "score": o, "coverage": e, "created_at": iso(t), "is_current": k, "rubric_version": v} for r, o, e, t, k, v in history]}


# ---------------------------------------------------------------- corrections

class ScoreChange(Body):
    score: int | None = Field(default=None, ge=1, le=5)
    status: Literal["assessed", "not_observable", "insufficient_context"] = "assessed"
    reason: Reason

    @model_validator(mode="after")
    def _fits(self):
        if (self.status == "assessed") != (self.score is not None):
            raise ValueError("Give a score from 1 to 5, or say why it cannot be scored.")
        return self


def _feedback(s, user, analysis: m.Analysis, target: str, target_id: uuid.UUID, original: dict, corrected: dict, reason: str) -> None:
    s.add(m.ReviewerFeedback(conversation_id=analysis.conversation_id, analysis_id=analysis.id, target_type=target, target_id=target_id, original=original, corrected=corrected, reason=reason, reviewer_id=user.id))


@router.put("/scores/{score_id}")
def change_score(score_id: uuid.UUID, body: ScoreChange, user: User, s: Db) -> dict:
    """Corrects one parameter. The AI score stays stored, and the overall score is calculated again."""
    user.need("analysis.review")
    row = s.get(m.Score, score_id)
    if row is None:
        raise not_found("This score")
    analysis = s.get(m.Analysis, row.analysis_id)
    if not analysis.is_current:
        raise conflict("old_revision", "Only the current analysis can be corrected.")
    before, overall = {"score": row.score, "status": row.status}, analysis.overall_score
    row.status, row.score = body.status, body.score
    s.flush()
    pipeline.rescore(s, analysis)
    _feedback(s, user, analysis, "score", row.id, {**before, "parameter": row.parameter_key, "ai_score": row.ai_score}, {"score": body.score, "status": body.status}, body.reason)
    log(s, user, "score.corrected", "conversation", analysis.conversation_id, parameter=row.parameter_key, before=before, after={"score": body.score, "status": body.status}, overall_before=overall, overall_after=analysis.overall_score)
    s.flush()
    return reports.card(s, s.get(m.Conversation, analysis.conversation_id), analysis)


class QuestionChange(Body):
    status: Literal["answered", "partly", "unanswered", "unclear"]
    reason: Reason


@router.put("/questions/{question_id}")
def change_question(question_id: uuid.UUID, body: QuestionChange, user: User, s: Db) -> dict:
    """Corrects whether a customer question was answered."""
    user.need("analysis.review")
    row = s.get(m.Question, question_id)
    if row is None:
        raise not_found("This question")
    analysis = s.get(m.Analysis, row.analysis_id)
    _feedback(s, user, analysis, "question", row.id, {"status": row.status, "text": row.text, "ref": row.ref}, {"status": body.status}, body.reason)
    log(s, user, "question.corrected", "conversation", analysis.conversation_id, ref=row.ref, before=row.status, after=body.status)
    row.status = body.status
    s.flush()
    return reports.card(s, s.get(m.Conversation, analysis.conversation_id), analysis)


# ---------------------------------------------------------------- product claims and expert review

@router.get("/claims")
def claims(user: User, s: Db, state: Literal["to_review", "decided", "contradicted", "all"] = "to_review", demo: bool = False, offset: Offset = 0, limit: Limit = 25) -> dict:
    """Statements waiting for an expert, or already decided."""
    if not user.can("claims.expert_review"):
        user.need("internal_reports.view")
    where = [m.Analysis.is_current, m.Conversation.is_demo == demo]
    where += {"to_review": [m.Claim.status.in_(("requires_expert_review", "not_verifiable")), m.Claim.expert_decision.is_(None)], "decided": [m.Claim.expert_decision.is_not(None)], "contradicted": [m.Claim.status == "contradicted"], "all": []}[state]
    base = select(m.Claim, m.Conversation).join(m.Analysis, m.Analysis.id == m.Claim.analysis_id).join(m.Conversation, m.Conversation.id == m.Claim.conversation_id).where(*where)
    total = s.scalar(select(func.count()).select_from(base.subquery()))
    rows = s.execute(base.order_by(m.Analysis.created_at.desc(), m.Claim.position).offset(offset).limit(limit)).unique().all()
    checks = {v.claim_id: v for v in s.scalars(select(m.Verification).where(m.Verification.claim_id.in_([c.id for c, _ in rows])))}
    return page([{**reports.claim_view(c, checks.get(c.id), _evidence(s, c.id)), "conversation": _conversation(v)} for c, v in rows], total, offset, limit)


class Decision(Body):
    decision: Literal["correct", "incorrect", "needs_more_information"]
    reason: Reason


@router.put("/claims/{claim_id}/decision")
def decide_claim(claim_id: uuid.UUID, body: Decision, user: User, s: Db) -> dict:
    """An expert's judgement. The automatic result is kept next to it, and the expert's answer is not turned into approved knowledge by itself."""
    user.need("claims.expert_review")
    row = s.get(m.Claim, claim_id)
    if row is None:
        raise not_found("This statement")
    analysis = s.get(m.Analysis, row.analysis_id)
    _feedback(s, user, analysis, "claim", row.id, {"status": row.status, "statement": row.statement, "earlier_decision": row.expert_decision}, {"decision": body.decision}, body.reason)
    row.expert_decision, row.expert_reason, row.decided_by, row.decided_at = body.decision, body.reason, user.id, now()
    c = s.get(m.Conversation, row.conversation_id)
    if body.decision == "incorrect":
        s.add(m.FollowUp(conversation_id=c.id, analysis_id=analysis.id, source="human", kind="correct_statement", title="Correct a statement with the customer", detail=f"An expert found this statement incorrect: “{row.statement[:240]}” Reason: {body.reason}", priority="high"))
        pipeline.notify(s, [c.created_by, *pipeline.holders(s, "analytics.view")], "expert_decision", "Expert found an incorrect statement", f"“{c.title}”: {body.reason}", c.id)
    log(s, user, "claim.decided", "conversation", c.id, ref=row.ref, decision=body.decision, automatic=row.status)
    s.flush()
    return reports.claim_view(row, s.scalar(select(m.Verification).where(m.Verification.claim_id == row.id)), _evidence(s, row.id))


def _evidence(s, owner_id: uuid.UUID) -> list[dict]:
    rows = s.execute(select(m.Evidence, m.Utterance).outerjoin(m.Utterance, m.Utterance.id == m.Evidence.utterance_id).where(m.Evidence.owner_id == owner_id).order_by(m.Utterance.seq))
    return [reports.quoted(e, u) for e, u in rows]


def _conversation(c: m.Conversation) -> dict:
    return {"id": str(c.id), "title": c.title, "type": c.type, "staff": reports.staff_name(c), "customer": c.customer_label}


# ---------------------------------------------------------------- risks and opportunities

@router.get("/findings")
def findings(
    user: User, s: Db, category: Literal["risk", "opportunity"] | None = None, status: Literal["open", "resolved", "dismissed", "escalated", "all"] = "open", severity: Literal["high", "medium", "low"] | None = None, kind: str | None = None,
    staff_id: uuid.UUID | None = None, demo: bool = False, offset: Offset = 0, limit: Limit = 25,
) -> dict:
    """Risks and possible opportunities in the current analyses, most serious first."""
    user.need("internal_reports.view")
    where = [m.Analysis.is_current, m.Conversation.is_demo == demo]
    if status != "all":
        where.append(m.Finding.status == status)
    for column, value in ((m.Finding.category, category), (m.Finding.severity, severity), (m.Finding.kind, kind), (m.Conversation.staff_id, staff_id)):
        if value:
            where.append(column == value)
    base = select(m.Finding, m.Conversation).join(m.Analysis, m.Analysis.id == m.Finding.analysis_id).join(m.Conversation, m.Conversation.id == m.Finding.conversation_id).where(*where)
    total = s.scalar(select(func.count()).select_from(base.subquery()))
    rows = s.execute(base.order_by(SEVERITY, m.Finding.created_at.desc()).offset(offset).limit(limit)).unique().all()
    counts = s.execute(select(m.Finding.severity, func.count()).join(m.Analysis, m.Analysis.id == m.Finding.analysis_id).join(m.Conversation, m.Conversation.id == m.Finding.conversation_id).where(m.Analysis.is_current, m.Conversation.is_demo == demo, m.Finding.status.in_(("open", "escalated")), m.Finding.category == "risk").group_by(m.Finding.severity)).all()
    return {**page([{**reports.finding_view(f, _evidence(s, f.id)), "conversation": _conversation(c)} for f, c in rows], total, offset, limit), "open_risks": {"high": 0, "medium": 0, "low": 0, **dict(counts)}}


class Resolution(Body):
    status: Literal["open", "resolved", "dismissed", "escalated"]
    reason: Reason


@router.patch("/findings/{finding_id}")
def resolve(finding_id: uuid.UUID, body: Resolution, user: User, s: Db) -> dict:
    """Closes, dismisses or escalates a flag. A reason is always recorded."""
    user.need("analysis.review")
    row = s.get(m.Finding, finding_id)
    if row is None:
        raise not_found("This flag")
    before = row.status
    row.status, row.resolution_reason = body.status, body.reason
    row.resolved_by, row.resolved_at = (None, None) if body.status == "open" else (user.id, now())
    analysis = s.get(m.Analysis, row.analysis_id)
    c = s.get(m.Conversation, row.conversation_id)
    if body.status == "dismissed":  # the reviewer says the AI was wrong here; that is worth learning from
        _feedback(s, user, analysis, "finding", row.id, {"kind": row.kind, "title": row.title, "status": before}, {"status": "dismissed"}, body.reason)
    if body.status == "escalated":
        pipeline.notify(s, [u for u in pipeline.holders(s, "analytics.view") if u != user.id], "escalated", f"Escalated: {row.title}", f"“{c.title}”: {body.reason}", c.id)
    log(s, user, "finding.updated", "conversation", c.id, kind=row.kind, before=before, after=body.status, reason=body.reason)
    s.flush()
    return reports.finding_view(row, _evidence(s, row.id))


# ---------------------------------------------------------------- follow-ups

@router.get("/follow-ups")
def follow_ups(user: User, s: Db, status: Literal["open", "in_progress", "active", "done", "dismissed", "all"] = "active", mine: bool = False, overdue: bool = False, conversation_id: uuid.UUID | None = None, demo: bool = False, offset: Offset = 0, limit: Limit = 25) -> dict:
    """Open tasks, most urgent first. People without access to all conversations see only their own."""
    where = [m.Conversation.is_demo == demo]
    if status == "active":
        where.append(m.FollowUp.status.in_(("open", "in_progress")))
    elif status != "all":
        where.append(m.FollowUp.status == status)
    if mine:
        where.append(or_(m.FollowUp.assigned_to == user.id, m.Conversation.staff_id == user.staff_id) if user.staff_id else m.FollowUp.assigned_to == user.id)
    if overdue:
        where.append(m.FollowUp.due_at < now())
    if conversation_id:
        where.append(m.FollowUp.conversation_id == conversation_id)
    base = select(m.FollowUp, m.Conversation).join(m.Conversation, m.Conversation.id == m.FollowUp.conversation_id).where(*where)
    total = s.scalar(select(func.count()).select_from(base.subquery()))
    rows = s.execute(base.order_by(m.FollowUp.status.in_(("done", "dismissed")), PRIORITY, m.FollowUp.due_at.asc().nulls_last(), m.FollowUp.created_at.desc()).offset(offset).limit(limit)).unique().all()
    names = reports.full_names(s, [f.assigned_to for f, _ in rows])
    return page([{**reports.follow_up_view(f, names, _evidence(s, f.id)), "conversation": _conversation(c)} for f, c in rows], total, offset, limit)


class NewFollowUp(Body):
    conversation_id: uuid.UUID
    title: Short
    detail: str = Field(default="", max_length=2000)
    priority: Literal["low", "medium", "high"] = "medium"
    due_at: datetime | None = None
    assigned_to: uuid.UUID | None = None


class FollowUpChange(Body):
    status: Literal["open", "in_progress", "done", "dismissed"] | None = None
    assigned_to: uuid.UUID | None = None
    unassign: bool = False
    due_at: datetime | None = None
    priority: Literal["low", "medium", "high"] | None = None
    note: str | None = Field(default=None, max_length=2000)


def _assignee(s, user_id: uuid.UUID) -> m.User:
    found = s.get(m.User, user_id)
    if found is None or not found.is_active:
        raise invalid("unknown_user", "This person does not have an active account.")
    return found


@router.post("/follow-ups", status_code=201)
def add_follow_up(body: NewFollowUp, user: User, s: Db) -> dict:
    """Adds a task to a conversation."""
    user.need("followups.manage")
    c = visible(s, body.conversation_id)
    person = _assignee(s, body.assigned_to) if body.assigned_to else None
    row = m.FollowUp(conversation_id=c.id, source="human", kind="custom", title=body.title, detail=body.detail, priority=body.priority, due_at=body.due_at, assigned_to=person.id if person else None)
    s.add(row)
    s.flush()
    if person and person.id != user.id:
        pipeline.notify(s, [person.id], "assigned", "Follow-up assigned to you", row.title, c.id)
    log(s, user, "follow_up.created", "conversation", c.id, title=row.title)
    return reports.follow_up_view(row, reports.full_names(s, [row.assigned_to]))


@router.patch("/follow-ups/{follow_up_id}")
def update_follow_up(follow_up_id: uuid.UUID, body: FollowUpChange, user: User, s: Db) -> dict:
    """Assigns, plans, finishes or dismisses a task. Dismissing needs a note."""
    user.need("followups.manage")
    row = s.get(m.FollowUp, follow_up_id)
    if row is None:
        raise not_found("This follow-up")
    if body.status == "dismissed" and not (body.note or row.note):
        raise invalid("note_required", "Say why this follow-up is not needed.")
    before = row.status
    if body.status:
        row.status = body.status
        closed = body.status in ("done", "dismissed")
        row.closed_by, row.closed_at = (user.id, now()) if closed else (None, None)
    if body.unassign:
        row.assigned_to = None
    elif body.assigned_to:
        person = _assignee(s, body.assigned_to)
        if row.assigned_to != person.id and person.id != user.id:
            pipeline.notify(s, [person.id], "assigned", "Follow-up assigned to you", row.title, row.conversation_id)
        row.assigned_to = person.id
    if body.due_at:
        row.due_at = body.due_at
    if body.priority:
        row.priority = body.priority
    if body.note is not None:
        row.note = body.note.strip() or None
    log(s, user, "follow_up.updated", "conversation", row.conversation_id, title=row.title, before=before, after=row.status)
    s.flush()
    return reports.follow_up_view(row, reports.full_names(s, [row.assigned_to]), _evidence(s, row.id))


# ---------------------------------------------------------------- learning from corrections

@router.get("/feedback")
def feedback(user: User, s: Db, status: Literal["pending", "approved", "rejected", "all"] = "pending", offset: Offset = 0, limit: Limit = 25) -> dict:
    """Corrections made by reviewers. Approved ones become test examples; none changes a model by itself."""
    user.need("analysis.review")
    where = [] if status == "all" else [m.ReviewerFeedback.dataset_status == status]
    base = select(m.ReviewerFeedback, m.Conversation.title, m.User.full_name).join(m.Conversation, m.Conversation.id == m.ReviewerFeedback.conversation_id).outerjoin(m.User, m.User.id == m.ReviewerFeedback.reviewer_id).where(*where)
    total = s.scalar(select(func.count()).select_from(base.subquery()))
    rows = s.execute(base.order_by(m.ReviewerFeedback.created_at.desc()).offset(offset).limit(limit)).all()
    return page([{"id": str(f.id), "conversation_id": str(f.conversation_id), "conversation": title, "target": f.target_type, "original": f.original, "corrected": f.corrected, "reason": f.reason, "reviewer": name, "own": f.reviewer_id == user.id, "status": f.dataset_status, "created_at": iso(f.created_at)} for f, title, name in rows], total, offset, limit)


class FeedbackDecision(Body):
    status: Literal["approved", "rejected"]


@router.put("/feedback/{feedback_id}")
def decide_feedback(feedback_id: uuid.UUID, body: FeedbackDecision, user: User, s: Db) -> dict:
    """Approves a correction for the test dataset. A second person must do this."""
    user.need("rubrics.manage")
    row = s.get(m.ReviewerFeedback, feedback_id)
    if row is None:
        raise not_found("This correction")
    if row.reviewer_id == user.id and body.status == "approved":
        raise conflict("second_person_needed", "Someone other than the reviewer has to approve a test example.")
    row.dataset_status, row.dataset_decided_by = body.status, user.id
    log(s, user, "feedback.decided", "feedback", row.id, status=body.status)
    return {"id": str(row.id), "status": row.dataset_status, "decided_by": ident(user.id)}
