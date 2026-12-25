"""People, accounts, rubrics, settings, processing history, notifications and the audit history."""
from __future__ import annotations

import copy
import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from pydantic import EmailStr, Field, SecretStr
from sqlalchemy import func, or_, select, update

from .. import models as m
from ..core import audit
from ..core.config import get_settings
from ..core.errors import conflict, invalid, not_found
from ..core.permissions import PERMISSIONS
from ..core.resources import memory_mb
from ..core.security import hash_password, now, password_problem
from ..domain import rubrics
from ..services import analytics, files, jobs, llm
from .deps import Db, User, log
from .schemas import Body, Reason, Short, ident, iso, page

router = APIRouter()
Offset, Limit = Annotated[int, Query(ge=0)], Annotated[int, Query(ge=1, le=100)]


# ---------------------------------------------------------------- accounts

def user_view(u: m.User, staff: m.Staff | None = None) -> dict:
    return {"id": str(u.id), "email": u.email, "name": u.full_name, "role": u.role_id, "staff_id": ident(u.staff_id), "staff_name": staff.display_name if staff else None, "is_active": u.is_active, "must_change_password": u.must_change_password,
            "locked": bool(u.locked_until and u.locked_until > now()), "last_login_at": iso(u.last_login_at), "created_at": iso(u.created_at)}


@router.get("/users", tags=["users"])
def users(user: User, s: Db) -> dict:
    """Accounts and the roles they can have."""
    user.need("users.manage")
    rows = s.execute(select(m.User, m.Staff).outerjoin(m.Staff, m.Staff.id == m.User.staff_id).order_by(m.User.full_name)).all()
    roles = {r.id: r for r in s.scalars(select(m.Role))}
    granted: dict[str, list[str]] = {}
    for role, permission in s.execute(select(m.RolePermission.role_id, m.RolePermission.permission_id)):
        granted.setdefault(role, []).append(permission)
    return {"items": [user_view(u, p) for u, p in rows], "roles": [{"id": r.id, "name": r.name, "description": r.description, "permissions": [PERMISSIONS[p] for p in sorted(granted.get(r.id, [])) if p in PERMISSIONS]} for r in roles.values()]}


@router.get("/people", tags=["users"])
def people(user: User, s: Db) -> dict:
    """Names only, for assigning follow-ups."""
    user.need("followups.manage")
    return {"items": [{"id": str(i), "name": n, "role": r} for i, n, r in s.execute(select(m.User.id, m.User.full_name, m.User.role_id).where(m.User.is_active).order_by(m.User.full_name))]}


class NewUser(Body):
    email: EmailStr
    name: Short
    role: Literal["admin", "manager", "reviewer", "expert", "employee", "astrologer"]
    password: SecretStr  # a first password; the person must replace it when signing in
    staff_id: uuid.UUID | None = None


class UserChange(Body):
    name: Short | None = None
    role: Literal["admin", "manager", "reviewer", "expert", "employee", "astrologer"] | None = None
    staff_id: uuid.UUID | None = None
    clear_staff: bool = False
    is_active: bool | None = None
    unlock: bool = False
    new_password: SecretStr | None = None


def _set_password(u: m.User, password: SecretStr) -> None:
    if problem := password_problem(password.get_secret_value()):
        raise invalid("weak_password", problem)
    u.password_hash, u.must_change_password = hash_password(password.get_secret_value()), True


@router.post("/users", status_code=201, tags=["users"])
def add_user(body: NewUser, user: User, s: Db) -> dict:
    """Creates an account. The first password is chosen by the administrator and must be changed at the first sign-in."""
    user.need("users.manage")
    if s.scalar(select(m.User.id).where(m.User.email == body.email.lower())):
        raise conflict("email_in_use", "An account with this email already exists.")
    if body.staff_id and s.get(m.Staff, body.staff_id) is None:
        raise not_found("This team member")
    u = m.User(email=body.email.lower(), full_name=body.name, role_id=body.role, staff_id=body.staff_id, password_hash="")
    _set_password(u, body.password)
    s.add(u)
    s.flush()
    log(s, user, "user.created", "user", u.id, role=body.role)
    return user_view(u)


@router.patch("/users/{user_id}", tags=["users"])
def change_user(user_id: uuid.UUID, body: UserChange, user: User, s: Db) -> dict:
    """Changes a name, role or team member, resets a password, or switches an account off. Switching off ends its sessions at once."""
    user.need("users.manage")
    u = s.scalar(select(m.User).where(m.User.id == user_id).with_for_update())
    if u is None:
        raise not_found("This account")
    if u.id == user.id and (body.is_active is False or (body.role and body.role != u.role_id)):
        raise conflict("own_account", "You cannot disable your own account or change your own role.")
    before = {"role": u.role_id, "active": u.is_active}
    if body.name:
        u.full_name = body.name
    if body.role:
        u.role_id = body.role
    if body.clear_staff:
        u.staff_id = None
    elif body.staff_id:
        if s.get(m.Staff, body.staff_id) is None:
            raise not_found("This team member")
        u.staff_id = body.staff_id
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.unlock:
        u.locked_until, u.failed_logins = None, 0
    if body.new_password:
        _set_password(u, body.new_password)
    if body.new_password or body.is_active is False or (body.role and body.role != before["role"]):  # old sessions end at once
        s.execute(update(m.RefreshToken).where(m.RefreshToken.user_id == u.id, m.RefreshToken.revoked_at.is_(None)).values(revoked_at=now()))
    log(s, user, "user.updated", "user", u.id, before=before, after={"role": u.role_id, "active": u.is_active}, password_reset=bool(body.new_password), unlocked=body.unlock)
    s.flush()
    return user_view(u, s.get(m.Staff, u.staff_id) if u.staff_id else None)


# ---------------------------------------------------------------- team members and astrologers

class NewStaff(Body):
    kind: Literal["employee", "astrologer"]
    name: Short
    team: str | None = Field(default=None, max_length=80)
    aliases: list[Short] = Field(default_factory=list, max_length=20)  # names used in WhatsApp or Google Meet


class StaffChange(Body):
    name: Short | None = None
    team: str | None = Field(default=None, max_length=80)
    aliases: list[Short] | None = Field(default=None, max_length=20)
    is_active: bool | None = None


def staff_view(p: m.Staff, details: bool) -> dict:
    return {"id": str(p.id), "kind": p.kind, "name": p.display_name, "team": p.team, "is_active": p.is_active, "is_demo": p.is_demo, **({"aliases": p.aliases} if details else {})}


@router.get("/staff", tags=["staff"])
def staff(user: User, s: Db, kind: Literal["employee", "astrologer"] | None = None, demo: bool = False) -> dict:
    """Used to say who handled a conversation. Everyone who uploads needs the names; aliases are for administrators."""
    where = [m.Staff.is_demo == demo] + ([m.Staff.kind == kind] if kind else [])
    manage = user.can("users.manage")
    if not manage:
        where.append(m.Staff.is_active)
    return {"items": [staff_view(p, manage) for p in s.scalars(select(m.Staff).where(*where).order_by(m.Staff.display_name))]}


@router.post("/staff", status_code=201, tags=["staff"])
def add_staff(body: NewStaff, user: User, s: Db) -> dict:
    """Adds a team member whose conversations can be analysed. This is not an account."""
    user.need("users.manage")
    p = m.Staff(kind=body.kind, display_name=body.name, team=(body.team or "").strip() or None, aliases=body.aliases)
    s.add(p)
    s.flush()
    log(s, user, "staff.created", "staff", p.id, kind=p.kind)
    return staff_view(p, True)


@router.patch("/staff/{staff_id}", tags=["staff"])
def change_staff(staff_id: uuid.UUID, body: StaffChange, user: User, s: Db) -> dict:
    """Changes a team member. Other names, such as the one used in WhatsApp, help to suggest who is who."""
    user.need("users.manage")
    p = s.get(m.Staff, staff_id)
    if p is None:
        raise not_found("This team member")
    if body.name:
        p.display_name = body.name
    if body.team is not None:
        p.team = body.team.strip() or None
    if body.aliases is not None:
        p.aliases = body.aliases
    if body.is_active is not None:
        p.is_active = body.is_active
    log(s, user, "staff.updated", "staff", p.id, fields=sorted(body.model_fields_set))
    s.flush()
    return staff_view(p, True)


# ---------------------------------------------------------------- rubrics

def rubric_view(r: m.RubricVersion, full: bool = False) -> dict:
    out = {"id": str(r.id), "key": r.rubric_key, "version": r.version, "name": r.name, "status": r.status, "change_note": r.change_note, "created_at": iso(r.created_at), "activated_at": iso(r.activated_at),
           "parameters": [{"key": p["key"], "name": p["name"], "weight": p["weight"]} for p in r.definition["parameters"]]}
    return {**out, "definition": r.definition} if full else out


@router.get("/rubrics", tags=["rubrics"])
def list_rubrics(user: User, s: Db) -> dict:
    """Every version of the scoring rules, with the weights."""
    user.need("internal_reports.view")
    return {"items": [rubric_view(r) for r in s.scalars(select(m.RubricVersion).order_by(m.RubricVersion.rubric_key, m.RubricVersion.version.desc()))]}


@router.get("/rubrics/{rubric_id}", tags=["rubrics"])
def rubric(rubric_id: uuid.UUID, user: User, s: Db) -> dict:
    """One version in full: what is observed, what strong and weak look like, and how many results were scored with it."""
    user.need("internal_reports.view")
    r = s.get(m.RubricVersion, rubric_id)
    if r is None:
        raise not_found("This rubric")
    used = s.scalar(select(func.count()).select_from(m.Analysis).where(m.Analysis.rubric_version_id == r.id))
    return {**rubric_view(r, True), "analyses": used}


class CriterionEdit(Body):
    key: str = Field(max_length=40)
    text: str | None = Field(default=None, min_length=5, max_length=300)
    yes: str | None = Field(default=None, min_length=5, max_length=300)
    no: str | None = Field(default=None, min_length=5, max_length=300)
    improve: str | None = Field(default=None, min_length=5, max_length=300)
    weight: float | None = Field(default=None, ge=0, le=5)


class ParameterEdit(Body):
    key: str = Field(max_length=40)
    weight: float | None = Field(default=None, ge=0, le=100)
    strong: str | None = Field(default=None, min_length=5, max_length=400)
    weak: str | None = Field(default=None, min_length=5, max_length=400)
    criteria: list[CriterionEdit] = Field(default_factory=list, max_length=20)


class NewRubric(Body):
    based_on: uuid.UUID
    change_note: Reason
    parameters: list[ParameterEdit] = Field(min_length=1, max_length=20)
    min_coverage_for_overall: float | None = Field(default=None, ge=0, le=100)


@router.post("/rubrics", status_code=201, tags=["rubrics"])
def new_rubric(body: NewRubric, user: User, s: Db) -> dict:
    """Creates a draft version from an existing one. Existing versions and earlier scores never change."""
    user.need("rubrics.manage")
    base = s.get(m.RubricVersion, body.based_on)
    if base is None:
        raise not_found("This rubric")
    definition = copy.deepcopy(base.definition)
    by_key = {p["key"]: p for p in definition["parameters"]}
    for edit in body.parameters:
        target = by_key.get(edit.key)
        if target is None:
            raise invalid("unknown_parameter", f"“{edit.key}” is not part of this rubric.")
        target.update({k: v for k, v in edit.model_dump(exclude={"key", "criteria"}).items() if v is not None})
        behaviours = {c["key"]: c for c in target["criteria"]}
        for c in edit.criteria:
            if c.key not in behaviours:
                raise invalid("unknown_behaviour", f"“{c.key}” is not part of {target['name']}.")
            behaviours[c.key].update({k: v for k, v in c.model_dump(exclude={"key"}).items() if v is not None})
    if body.min_coverage_for_overall is not None:
        definition["min_coverage_for_overall"] = body.min_coverage_for_overall
    if problems := rubrics.validate(definition):
        raise invalid("rubric_invalid", problems[0], problems)
    if definition == base.definition:
        raise conflict("no_change", "Nothing was changed.")
    number = s.scalar(select(func.max(m.RubricVersion.version)).where(m.RubricVersion.rubric_key == base.rubric_key)) + 1
    r = m.RubricVersion(rubric_key=base.rubric_key, version=number, name=base.name, definition=definition, status="draft", change_note=body.change_note, created_by=user.id)
    s.add(r)
    s.flush()
    log(s, user, "rubric.created", "rubric", r.id, key=r.rubric_key, version=number, note=body.change_note)
    return rubric_view(r, True)


@router.post("/rubrics/{rubric_id}/activate", tags=["rubrics"])
def activate(rubric_id: uuid.UUID, user: User, s: Db) -> dict:
    """New analyses use this version from now on. Analyses already made keep the version they were scored with."""
    user.need("rubrics.manage")
    r = s.scalar(select(m.RubricVersion).where(m.RubricVersion.id == rubric_id).with_for_update())
    if r is None:
        raise not_found("This rubric")
    if r.status == "active":
        raise conflict("already_active", "This version is already in use.")
    old = s.scalar(select(m.RubricVersion).where(m.RubricVersion.rubric_key == r.rubric_key, m.RubricVersion.status == "active").with_for_update())
    if old:
        old.status = "retired"
        s.flush()
    r.status, r.activated_at = "active", now()
    log(s, user, "rubric.activated", "rubric", r.id, key=r.rubric_key, version=r.version, replaces=old.version if old else None)
    s.flush()
    return rubric_view(r)


# ---------------------------------------------------------------- settings

SETTINGS: dict[str, dict] = {
    "retention_days": {"label": "Keep conversations for (days)", "help": "Applies to new uploads. After this time the conversation and its files are deleted.", "type": "integer", "min": 7, "max": 3650},
    "approval_needs_second_person": {"label": "Approval by a second person", "help": "The person who submits a customer summary cannot approve it.", "type": "boolean"},
    "risk_severity": {"label": "Risk severity", "help": "How serious each kind of flag is. Applies to new analyses.", "type": "severity"},
}
DEFAULT_SEVERITY = {
    "contradicted_claim": "high", "contradictory_instructions": "high", "customer_complaint": "high", "personal_payment": "high", "guaranteed_result": "high", "health_claim": "high", "financial_promise": "high", "unanswered_question": "medium", "no_reply_at_end": "medium", "customer_waiting": "medium", "fear_pressure": "medium", "no_side_effects": "medium",
    "reason_not_explained": "medium", "instruction_without_gemstone": "medium", "interest_without_next_step": "medium", "unresolved_objection": "medium", "unverified_claim": "low",
}


@router.get("/settings", tags=["settings"])
def read_settings(user: User, s: Db) -> dict:
    """Settings that can be changed while the server runs, with their allowed values."""
    user.need("settings.manage")
    saved = {r.key: r.value for r in s.scalars(select(m.SystemSetting))}
    default = {"retention_days": get_settings().default_retention_days, "approval_needs_second_person": False, "risk_severity": {}}
    items = [{"key": k, **d, "value": saved.get(k, default[k])} for k, d in SETTINGS.items()]
    kinds = [{"kind": k, "label": analytics.FINDING_LABELS.get(k, k.replace("_", " ").capitalize()), "default": v} for k, v in DEFAULT_SEVERITY.items()]
    return {"items": items, "risk_kinds": kinds}


class SettingValue(Body):
    value: Any


@router.put("/settings/{key}", tags=["settings"])
def write_setting(key: str, body: SettingValue, user: User, s: Db) -> dict:
    """Changes one setting. The old and new value are kept in the audit history."""
    user.need("settings.manage")
    rule = SETTINGS.get(key)
    if rule is None:
        raise not_found("This setting")
    value, kind = body.value, rule["type"]
    if kind == "integer" and not (isinstance(value, int) and not isinstance(value, bool) and rule["min"] <= value <= rule["max"]):
        raise invalid("bad_value", f"Enter a whole number from {rule['min']} to {rule['max']}.")
    if kind == "boolean" and not isinstance(value, bool):
        raise invalid("bad_value", "This setting is either on or off.")
    if kind == "severity" and not (isinstance(value, dict) and all(k in DEFAULT_SEVERITY and v in ("low", "medium", "high") for k, v in value.items())):
        raise invalid("bad_value", "Choose low, medium or high for each kind of flag.")
    row = s.get(m.SystemSetting, key)
    before = row.value if row else None
    if row:
        row.value, row.updated_by = value, user.id
    else:
        s.add(m.SystemSetting(key=key, value=value, updated_by=user.id))
    log(s, user, "setting.changed", "setting", key, before=before, after=value)
    s.flush()
    return read_settings(user, s)


# ---------------------------------------------------------------- processing history, notifications, audit

@router.get("/jobs", tags=["jobs"])
def job_list(user: User, s: Db, status: Literal["queued", "running", "succeeded", "failed", "cancelled"] | None = None, offset: Offset = 0, limit: Limit = 25) -> dict:
    """Processing history. People without access to all conversations see only their own jobs."""
    where = [] if user.can("conversations.view_all") else [or_(m.Job.created_by == user.id, m.Job.conversation_id.in_(select(m.Conversation.id)))]
    if status:
        where.append(m.Job.status == status)
    base = select(m.Job, m.Conversation.title).outerjoin(m.Conversation, m.Conversation.id == m.Job.conversation_id).where(*where)
    total = s.scalar(select(func.count()).select_from(base.subquery()))
    rows = s.execute(base.order_by(m.Job.created_at.desc()).offset(offset).limit(limit)).all()
    return page([{**jobs.view(j), "conversation": t} for j, t in rows], total, offset, limit)


def _job(s, user, job_id: uuid.UUID) -> m.Job:
    j = s.get(m.Job, job_id)
    if j is None or not (user.can("conversations.view_all") or j.created_by == user.id or (j.conversation_id and s.get(m.Conversation, j.conversation_id))):
        raise not_found("This job")
    return j


@router.get("/jobs/{job_id}", tags=["jobs"])
def job(job_id: uuid.UUID, user: User, s: Db) -> dict:
    """The progress of one job."""
    return jobs.view(_job(s, user, job_id))


@router.post("/jobs/{job_id}/cancel", tags=["jobs"])
def cancel(job_id: uuid.UUID, user: User, s: Db) -> dict:
    """A waiting job stops at once; a running one stops at its next checkpoint."""
    user.need("conversations.upload")
    j = _job(s, user, job_id)
    if j.status not in ("queued", "running"):
        raise conflict("already_finished", "This job has already finished.")
    was = j.status
    s.execute(update(m.Job).where(m.Job.id == j.id, m.Job.status.in_(("queued", "running"))).values(status="cancelled", stage="Cancelled", finished_at=now()))
    if j.conversation_id and (c := s.get(m.Conversation, j.conversation_id)):
        c.status = "failed" if c.status == "extracting" else "needs_review" if c.status == "analysing" else c.status
    log(s, user, "job.cancelled", "job", j.id, kind=j.kind, was=was)
    s.flush()
    s.refresh(j)
    return jobs.view(j)


@router.get("/notifications", tags=["notifications"])
def notifications(user: User, s: Db, unread: bool = False, offset: Offset = 0, limit: Limit = 25) -> dict:
    """Notices for the signed-in person."""
    where = [m.Notification.user_id == user.id] + ([m.Notification.read_at.is_(None)] if unread else [])
    total = s.scalar(select(func.count()).select_from(m.Notification).where(*where))
    rows = s.scalars(select(m.Notification).where(*where).order_by(m.Notification.created_at.desc()).offset(offset).limit(limit))
    waiting = s.scalar(select(func.count()).select_from(m.Notification).where(m.Notification.user_id == user.id, m.Notification.read_at.is_(None)))
    return {**page([{"id": str(n.id), "kind": n.kind, "title": n.title, "body": n.body, "conversation_id": ident(n.conversation_id), "read": n.read_at is not None, "created_at": iso(n.created_at)} for n in rows], total, offset, limit), "unread": waiting}


class MarkRead(Body):
    ids: list[uuid.UUID] = Field(default_factory=list, max_length=200)  # empty = all


@router.post("/notifications/read", tags=["notifications"])
def mark_read(body: MarkRead, user: User, s: Db) -> dict:
    """Marks some or all notices as read."""
    query = update(m.Notification).where(m.Notification.user_id == user.id, m.Notification.read_at.is_(None))
    changed = s.execute(query.where(m.Notification.id.in_(body.ids)).values(read_at=now()) if body.ids else query.values(read_at=now())).rowcount
    return {"marked": changed}


@router.get("/audit", tags=["audit"])
def audit_list(user: User, s: Db, action: str | None = None, actor: str | None = None, entity_id: str | None = None, since: datetime | None = None, until: datetime | None = None, offset: Offset = 0, limit: Limit = 50) -> dict:
    """Who did what and when, newest first."""
    user.need("audit.view")
    where = []
    if action:
        where.append(m.AuditLog.action.startswith(action, autoescape=True))
    if actor:
        where.append(m.AuditLog.actor.ilike(f"%{actor}%"))
    if entity_id:
        where.append(m.AuditLog.entity_id == entity_id)
    if since:
        where.append(m.AuditLog.at >= since)
    if until:
        where.append(m.AuditLog.at < until)
    total = s.scalar(select(func.count()).select_from(m.AuditLog).where(*where))
    rows = s.scalars(select(m.AuditLog).where(*where).order_by(m.AuditLog.id.desc()).offset(offset).limit(limit))
    return page([{"id": a.id, "at": iso(a.at), "actor": a.actor, "action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id, "ip": a.ip, "detail": a.detail} for a in rows], total, offset, limit)


@router.get("/audit/verify", tags=["audit"])
def audit_verify(user: User, s: Db) -> dict:
    """Recalculates the chain of hashes to show that no entry was changed or removed."""
    user.need("audit.view")
    return audit.verify(s)


# ---------------------------------------------------------------- system

@router.get("/system/limits", tags=["system"])
def limits(user: User) -> dict:
    """The formats and sizes this server really accepts. The app shows these instead of fixed text."""
    st = get_settings()
    shown = lambda xs: [x.strip(".").upper() for x in xs]  # noqa: E731
    return {
        "whatsapp": {"formats": shown(files.WHATSAPP_FORMATS), "max_images": st.max_images_per_upload, "max_image_mb": st.max_image_mb, "max_text_mb": st.max_text_mb, "max_pdf_mb": st.max_document_mb, "max_messages": st.max_messages},
        "recording": {"formats": shown(files.RECORDING_FORMATS), "max_mb": st.max_recording_mb, "max_minutes": st.max_recording_minutes}, "transcript": {"formats": shown(files.TRANSCRIPT_FORMATS), "max_mb": st.max_text_mb},
        "knowledge": {"formats": shown(files.KNOWLEDGE_FORMATS), "max_mb": st.max_document_mb}, "speech_models": _speech_models(),
    }


def _speech_models() -> list[dict]:
    from ..services import speech

    return [{"id": k, "label": speech.MODELS[k]["label"]} for k in speech.available()]


@router.get("/system/status", tags=["system"])
def status(user: User, s: Db) -> dict:
    """What is running and what is not set up, stated plainly."""
    user.need("evaluation.run")
    st = get_settings()
    from ..services import speech
    from ..services.ocr import engine
    from ..services.retrieval import embedder

    waiting = dict(s.execute(select(m.Job.status, func.count()).where(m.Job.status.in_(("queued", "running"))).group_by(m.Job.status)).all())
    beat = s.scalar(select(m.SystemSetting).where(m.SystemSetting.key == "worker_heartbeat"))
    seen = datetime.fromisoformat(beat.value["at"]) if beat else None
    alive = bool(seen and (now() - seen).total_seconds() < 90)
    failed = s.scalar(select(func.count()).select_from(m.Job).where(m.Job.status == "failed", m.Job.finished_at > func.now() - func.make_interval(0, 0, 0, 1)))
    free, total = memory_mb()
    return {
        "version": st.app_version, "environment": st.environment, "database": "ok", "worker": {"running": alive, "last_seen": iso(seen), "name": beat.value.get("name") if beat else None}, "queue": {"waiting": waiting.get("queued", 0), "running": waiting.get("running", 0), "failed_today": failed},
        "models": [
            {"name": "Language model", "id": llm.standard(), "ready": bool(st.llm_url) or llm.installed(llm.standard()), "where": "separate server" if st.llm_url else "this server"},
            {"name": "Speech recognition", "id": speech.standard(), "ready": bool(_speech_models()), "where": "this server"},
            {"name": "Screenshot reading", "id": "PP-OCR", "ready": engine.available, "where": "this server"},
            {"name": "Reference search", "id": "multilingual-e5-small", "ready": embedder.available, "where": "this server"},
        ],
        "optional": [
            {"name": "Virus scanning (ClamAV)", "configured": bool(st.clamav_host), "note": None if st.clamav_host else "Not set up. Uploads are checked for type and size, but not for viruses."},
            {"name": "Google Meet import", "configured": bool(st.google_client_id), "note": None if st.google_client_id else "Needs a Google Cloud project and a Workspace account with recording. Uploading a recording or transcript works without it."},
        ],
        "memory_mb": {"free": free, "total": total},
    }

