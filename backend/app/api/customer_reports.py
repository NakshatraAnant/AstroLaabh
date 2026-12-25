"""Internal management reports and customer summaries. A customer summary can only be exported after a person approved it."""
from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from fastapi.responses import Response
from pydantic import Field
from sqlalchemy import func, select

from .. import models as m
from ..core.errors import AppError, conflict, invalid, not_found
from ..services import pdf, pipeline, reports
from .conversations import current, visible
from .deps import Db, Principal, User, log
from .schemas import Body, iso, page

router = APIRouter(tags=["reports"])


def _file(data: bytes, name: str) -> Response:
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "private, no-store"})


def _analysed(s, conversation_id: uuid.UUID) -> tuple[m.Conversation, m.Analysis]:
    c = visible(s, conversation_id)
    analysis = current(s, c.id)
    if analysis is None:
        raise conflict("not_analysed", "Analyse this conversation first.")
    return c, analysis


@router.get("/conversations/{conversation_id}/internal-report")
def internal_report(conversation_id: uuid.UUID, user: User, s: Db) -> dict:
    """The internal management report. Never part of anything a customer receives."""
    user.need("internal_reports.view")
    return reports.internal(s, *_analysed(s, conversation_id))


@router.get("/conversations/{conversation_id}/internal-report.pdf")
def internal_pdf(conversation_id: uuid.UUID, user: User, s: Db) -> Response:
    """The internal management report as a PDF."""
    user.need("internal_reports.view")
    c, analysis = _analysed(s, conversation_id)
    log(s, user, "internal_report.exported", "conversation", c.id, revision=analysis.revision)
    return _file(pdf.internal(reports.internal(s, c, analysis)), f"internal-report-{str(c.id)[:8]}.pdf")


# ---------------------------------------------------------------- customer summaries

class Detail(Body):
    label: str = Field(min_length=1, max_length=60)
    value: str = Field(min_length=1, max_length=200)
    refs: list[str] = Field(default_factory=list, max_length=20)


class Link(Body):
    name: str = Field(max_length=200)
    url: str = Field(max_length=500, pattern=r"^https://[^\s]+$")


class Item(Body):
    name: str = Field(min_length=1, max_length=200)
    reason: str | None = Field(default=None, max_length=1000)
    reason_refs: list[str] = Field(default_factory=list, max_length=20)
    instructions: list[Detail] = Field(default_factory=list, max_length=20)
    refs: list[str] = Field(default_factory=list, max_length=20)
    link: Link | None = None


class Point(Body):
    text: str = Field(min_length=1, max_length=1000)
    refs: list[str] = Field(default_factory=list, max_length=20)
    about: Literal["gemstones"] | None = None  # set on an open point that is the reason why no gemstone is listed


class Content(Body):
    customer_name: str = Field(default="", max_length=120)
    astrologer_name: str = Field(default="", max_length=120)
    overview: str = Field(default="", max_length=3000)
    observations: list[Point] = Field(default_factory=list, max_length=30)
    gemstones: list[Item] = Field(default_factory=list, max_length=15)
    mantras_rituals: list[Item] = Field(default_factory=list, max_length=20)
    other_remedies: list[Item] = Field(default_factory=list, max_length=20)
    next_steps: list[Point] = Field(default_factory=list, max_length=20)
    clarifications: list[Point] = Field(default_factory=list, max_length=20)
    note: str = Field(default="", max_length=2000)


class Edit(Body):
    content: Content
    lock_version: int  # the version the editor started from; protects against overwriting someone else's changes


def view(s, r: m.CustomerReport, user: Principal) -> dict:
    c = s.get(m.Conversation, r.conversation_id)
    steps = s.execute(select(m.ReportApproval, m.User.full_name).outerjoin(m.User, m.User.id == m.ReportApproval.actor_id).where(m.ReportApproval.report_id == r.id).order_by(m.ReportApproval.created_at)).all()
    changed = r.content != r.ai_content
    return {
        "id": str(r.id), "conversation_id": str(r.conversation_id), "conversation_title": c.title, "is_demo": c.is_demo, "revision": r.revision, "status": r.status, "content": r.content, "original": r.ai_content if changed else None, "edited": changed, "checks": r.checks, "lock_version": r.lock_version,
        "updated_at": iso(r.updated_at), "history": [{"action": a.action, "note": a.note, "by": name, "at": iso(a.created_at), "acknowledged": a.acknowledged} for a, name in steps], "can_edit": user.can("customer_reports.edit") and r.status in ("draft", "rejected"),
        "can_approve": user.can("customer_reports.approve") and r.status == "in_review", "text": reports.customer_text(r.content),
    }


def _latest(s, conversation_id: uuid.UUID) -> m.CustomerReport:
    c = visible(s, conversation_id)
    r = s.scalar(select(m.CustomerReport).where(m.CustomerReport.conversation_id == c.id).order_by(m.CustomerReport.revision.desc()).limit(1))
    if r is None:
        raise not_found("A customer summary for this conversation")
    return r


def _report(s, report_id: uuid.UUID) -> m.CustomerReport:
    r = s.scalar(select(m.CustomerReport).where(m.CustomerReport.id == report_id).with_for_update())
    if r is None:
        raise not_found("This customer summary")
    return r


@router.get("/customer-reports")
def listing(user: User, s: Db, status: Literal["draft", "in_review", "approved", "rejected", "all"] = "all", demo: bool = False, offset: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=100)] = 25) -> dict:
    """The latest summary of each consultation."""
    newest = select(m.CustomerReport.conversation_id, func.max(m.CustomerReport.revision).label("revision")).group_by(m.CustomerReport.conversation_id).subquery()
    base = select(m.CustomerReport, m.Conversation).join(newest, (newest.c.conversation_id == m.CustomerReport.conversation_id) & (newest.c.revision == m.CustomerReport.revision)).join(m.Conversation, m.Conversation.id == m.CustomerReport.conversation_id).where(m.Conversation.is_demo == demo)
    if status != "all":
        base = base.where(m.CustomerReport.status == status)
    total = s.scalar(select(func.count()).select_from(base.subquery()))
    rows = s.execute(base.order_by(m.CustomerReport.updated_at.desc()).offset(offset).limit(limit)).unique().all()
    return page([{"id": str(r.id), "conversation_id": str(c.id), "title": c.title, "customer": c.customer_label, "staff": reports.staff_name(c), "status": r.status, "revision": r.revision, "open_checks": sum(x["severity"] in ("block", "confirm") for x in r.checks), "updated_at": iso(r.updated_at)} for r, c in rows], total, offset, limit)


@router.get("/conversations/{conversation_id}/customer-report")
def latest(conversation_id: uuid.UUID, user: User, s: Db) -> dict:
    """The newest customer summary of a consultation, with its safety checks and history."""
    return view(s, _latest(s, conversation_id), user)


@router.put("/customer-reports/{report_id}")
def edit(report_id: uuid.UUID, body: Edit, user: User, s: Db) -> dict:
    """Saves changes to a draft and repeats the safety checks. The AI draft stays stored for comparison."""
    user.need("customer_reports.edit")
    r = _report(s, report_id)
    if r.status not in ("draft", "rejected"):
        raise conflict("not_editable", "Only a draft can be edited. Reopen it first.")
    if r.lock_version != body.lock_version:
        raise conflict("changed_meanwhile", "Someone else changed this summary. Reload it before editing.")
    r.content = body.content.model_dump(mode="json")
    r.status, r.lock_version, r.updated_by = "draft", r.lock_version + 1, user.id
    r.checks = pipeline.report_checks(s, r)
    log(s, user, "customer_report.edited", "customer_report", r.id, revision=r.revision)
    s.flush()
    return view(s, r, user)


def _step(s, user: Principal, r: m.CustomerReport, action: str, note: str | None = None, acknowledged: list | None = None) -> None:
    s.add(m.ReportApproval(report_id=r.id, action=action, note=note, content_sha256=pipeline.content_hash(r.content), acknowledged=acknowledged or [], actor_id=user.id))
    r.updated_by = user.id
    log(s, user, f"customer_report.{action}", "customer_report", r.id, revision=r.revision, content_sha256=pipeline.content_hash(r.content), acknowledged=len(acknowledged or []))


def _unblocked(r: m.CustomerReport) -> None:
    blocking = [c["message"] for c in r.checks if c["severity"] == "block"]
    if blocking:
        raise AppError(409, "must_be_fixed", "Fix these points first.", blocking)


@router.post("/customer-reports/{report_id}/submit")
def submit(report_id: uuid.UUID, user: User, s: Db) -> dict:
    """Hands a draft over for approval. Places that must be fixed block this."""
    user.need("customer_reports.edit")
    r = _report(s, report_id)
    if r.status not in ("draft", "rejected"):
        raise conflict("wrong_status", "This summary has already been submitted.")
    r.checks = pipeline.report_checks(s, r)
    _unblocked(r)
    r.status = "in_review"
    _step(s, user, r, "submitted")
    c = s.get(m.Conversation, r.conversation_id)
    pipeline.notify(s, [u for u in pipeline.holders(s, "customer_reports.approve") if u != user.id], "approval_needed", "Customer summary to approve", f"“{c.title}” is waiting for approval.", c.id)
    s.flush()
    return view(s, r, user)


class Approve(Body):
    acknowledged: list[str] = Field(default_factory=list, max_length=80)  # ids of the points the approver has checked
    note: str | None = Field(default=None, max_length=1000)


@router.post("/customer-reports/{report_id}/approve")
def approve(report_id: uuid.UUID, body: Approve, user: User, s: Db) -> dict:
    """Records who approved exactly which text. Open points must be acknowledged one by one."""
    user.need("customer_reports.approve")
    r = _report(s, report_id)
    if r.status != "in_review":
        raise conflict("wrong_status", "Only a submitted summary can be approved.")
    r.checks = pipeline.report_checks(s, r)
    _unblocked(r)
    second = s.get(m.SystemSetting, "approval_needs_second_person")
    if second and second.value and s.scalar(select(m.ReportApproval.actor_id).where(m.ReportApproval.report_id == r.id, m.ReportApproval.action == "submitted").order_by(m.ReportApproval.created_at.desc()).limit(1)) == user.id:
        raise conflict("second_person_needed", "Someone other than the person who submitted it has to approve this summary.")
    open_points = [c for c in r.checks if c["severity"] == "confirm" and c["id"] not in body.acknowledged]
    if open_points:
        raise AppError(409, "confirm_points", "Confirm that you have checked these points.", open_points)
    r.status = "approved"
    _step(s, user, r, "approved", body.note, [{"id": c["id"], "message": c["message"]} for c in r.checks if c["severity"] == "confirm"])
    s.flush()
    return view(s, r, user)


class Back(Body):
    note: str = Field(min_length=3, max_length=1000)


@router.post("/customer-reports/{report_id}/reject")
def reject(report_id: uuid.UUID, body: Back, user: User, s: Db) -> dict:
    """Sends a summary back with a reason."""
    user.need("customer_reports.approve")
    r = _report(s, report_id)
    if r.status != "in_review":
        raise conflict("wrong_status", "Only a submitted summary can be sent back.")
    r.status = "rejected"
    _step(s, user, r, "rejected", body.note)
    c = s.get(m.Conversation, r.conversation_id)
    pipeline.notify(s, [c.created_by], "report_rejected", "Customer summary sent back", f"“{c.title}”: {body.note}", c.id)
    s.flush()
    return view(s, r, user)


@router.post("/customer-reports/{report_id}/reopen")
def reopen(report_id: uuid.UUID, body: Back, user: User, s: Db) -> dict:
    """Starts a new revision. The approved one stays as it was."""
    user.need("customer_reports.edit")
    old = _report(s, report_id)
    if old.status not in ("approved", "in_review"):
        raise conflict("wrong_status", "This summary can already be edited.")
    if s.scalar(select(func.max(m.CustomerReport.revision)).where(m.CustomerReport.conversation_id == old.conversation_id)) != old.revision:
        raise conflict("newer_exists", "There is already a newer version of this summary.")
    if old.status == "in_review":
        old.status = "draft"
        _step(s, user, old, "reopened", body.note)
        return view(s, old, user)
    r = m.CustomerReport(conversation_id=old.conversation_id, analysis_id=old.analysis_id, revision=old.revision + 1, content=old.content, ai_content=old.ai_content, checks=old.checks, updated_by=user.id)
    s.add(r)
    s.flush()
    _step(s, user, r, "reopened", body.note)
    s.flush()
    return view(s, r, user)


def _approved(s, report_id: uuid.UUID) -> m.CustomerReport:
    r = s.get(m.CustomerReport, report_id)
    if r is None:
        raise not_found("This customer summary")
    if r.status != "approved":
        raise conflict("not_approved", "This summary is a draft. It can be shared after it has been approved.")
    return r


@router.get("/customer-reports/{report_id}/pdf")
def customer_pdf(report_id: uuid.UUID, user: User, s: Db) -> Response:
    """The approved summary as a PDF. Refused while it is not approved."""
    r = _approved(s, report_id)
    log(s, user, "customer_report.exported", "customer_report", r.id, format="pdf", revision=r.revision)
    return _file(pdf.customer(r.content, sample=s.get(m.Conversation, r.conversation_id).is_demo), f"astrolaabh-summary-{str(r.id)[:8]}.pdf")


@router.get("/customer-reports/{report_id}/text")
def customer_text(report_id: uuid.UUID, user: User, s: Db) -> dict:
    """The approved summary as text for WhatsApp or email. Refused while it is not approved."""
    r = _approved(s, report_id)
    log(s, user, "customer_report.exported", "customer_report", r.id, format="text", revision=r.revision)
    return {"text": reports.customer_text(r.content)}


class NewDraft(Body):
    pass


@router.post("/conversations/{conversation_id}/customer-report", status_code=201)
def restore_draft(conversation_id: uuid.UUID, body: NewDraft, user: User, s: Db) -> dict:
    """A fresh draft from the current analysis, for when edits went wrong."""
    user.need("customer_reports.edit")
    r = _latest(s, conversation_id)
    if r.status not in ("draft", "rejected"):
        raise invalid("wrong_status", "Reopen the summary before starting over.")
    r.content, r.lock_version, r.updated_by, r.status = r.ai_content, r.lock_version + 1, user.id, "draft"
    r.checks = pipeline.report_checks(s, r)
    log(s, user, "customer_report.restored", "customer_report", r.id, revision=r.revision)
    s.flush()
    return view(s, r, user)
