"""Google Meet consultations: connection status, import of finished meetings and the list of all Meet sessions."""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from pydantic import Field
from sqlalchemy import func, select

from .. import models as m
from ..core.db import session_scope
from ..core.errors import AppError, conflict, invalid
from ..core.ratelimit import limiter
from ..core.security import now
from ..services import google_meet, jobs, reports
from .conversations import _retention, _staff, summary
from .deps import Db, User, log
from .schemas import Body, Kind, Title, iso, page

router = APIRouter(prefix="/meet", tags=["google meet"])


def http() -> httpx.Client:
    with google_meet.client() as c:
        yield c


Http = Annotated[httpx.Client, Depends(http)]


@router.get("/status")
def status(user: User, s: Db) -> dict:
    """Says plainly what works here. Live capture inside a running meeting is not part of this product yet."""
    row = s.get(m.Integration, google_meet.KEY)
    ready = google_meet.configured()
    return {
        "configured": ready, "connected": bool(ready and row and row.status == "connected"), "connected_at": (row.detail or {}).get("connected_at") if row else None, "can_connect": user.can("settings.manage"),
        "routes": [
            {"key": "upload", "title": "Upload a Meet recording or transcript", "available": True, "note": "Works now with any Google account."},
            {"key": "import", "title": "Import finished meetings from Google", "available": ready, "note": "Ready to use once connected." if ready else "Needs a Google Cloud project and a Workspace plan that includes recording or transcripts."},
            {"key": "live", "title": "Capture a running meeting", "available": False, "note": "Not available. Google is closing its live interface, the Meet Media API, on 15 January 2027. Use the recording or transcript instead."},
        ],
    }


@router.post("/connect")
def connect(user: User, s: Db) -> dict:
    """Starts the sign-in with Google for the company account. Returns the address to open."""
    user.need("settings.manage")
    url = google_meet.begin(s, user.id)
    log(s, user, "meet.connect_started", "integration", google_meet.KEY)
    return {"url": url}


@router.get("/callback", include_in_schema=False)
def callback(client: Http, state: str = "", code: str = "", error: str = "") -> HTMLResponse:
    """Google sends the browser here after sign-in. The state value proves which user started it."""
    from ..core import audit

    limiter.check("meet_callback", "all", 30)
    message = "Google Meet is connected. You can return to the AstroLaabh app."
    try:
        if error or not state or not code:
            raise AppError(400, "declined", "Google sign-in was cancelled. Nothing was connected.")
        with session_scope() as s:
            by = google_meet.finish(s, state, code, client)
            audit.record(s, "meet.connected", actor_id=uuid.UUID(by), entity_type="integration", entity_id=google_meet.KEY)
    except AppError as exc:
        message = exc.message
    from html import escape
    return HTMLResponse(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>AstroLaabh</title><body style="font:18px/1.5 system-ui;margin:15vh auto;max-width:26rem;padding:0 1.5rem;color:#12262B"><p>{escape(message)}</p></body></html>')


@router.post("/disconnect")
def disconnect(user: User, s: Db, client: Http) -> dict:
    """Forgets the Google sign-in and withdraws it at Google."""
    user.need("settings.manage")
    google_meet.disconnect(s, client)
    log(s, user, "meet.disconnected", "integration", google_meet.KEY)
    s.flush()
    return status(user, s)


@router.get("/conferences")
def conferences(user: User, s: Db, client: Http, days: Annotated[int, Query(ge=1, le=30)] = 14) -> dict:
    """Finished meetings of the connected account, and whether each was already imported. Only for people who may see all conversations."""
    user.need("conversations.upload")
    if not user.can("conversations.view_all"):
        raise invalid("ask_reviewer", "Meetings are imported by a reviewer or manager, because the connected account can see everyone's meetings. You can upload your own recording.")
    found = google_meet.Meet(s, client).meetings(days)
    done = dict(s.execute(select(m.MeetSession.conference_record, m.MeetSession.conversation_id).where(m.MeetSession.conference_record.in_([x["conference_record"] for x in found]))).all())
    return {"items": [{**x, "imported": x["conference_record"] in done, "conversation_id": str(done[x["conference_record"]]) if done.get(x["conference_record"]) else None} for x in found]}


class Import(Body):
    conference_record: str = Field(pattern=r"^conferenceRecords/[A-Za-z0-9_-]{1,100}$")
    use: Literal["recording", "transcript"]
    type: Kind = "consultation"
    title: Title | None = None  # without one: the kind and the day of the meeting
    staff_id: uuid.UUID | None = None
    customer_label: str | None = Field(default=None, max_length=120)
    speakers: int | None = Field(default=None, ge=1, le=6)
    consent_confirmed: bool = False
    consent_note: str | None = Field(default=None, max_length=300)


@router.post("/import", status_code=202)
def start_import(body: Import, user: User, s: Db) -> dict:
    """Brings the recording or transcript of a finished meeting into the platform. Needs confirmed consent, and the right to see all conversations."""
    user.need("conversations.upload")
    if not user.can("conversations.view_all"):
        raise invalid("ask_reviewer", "Meetings are imported by a reviewer or manager.")
    if not body.consent_confirmed:
        raise invalid("consent_required", "Confirm that everyone in this meeting agreed to it being recorded and analysed.")
    if not google_meet.configured():
        raise conflict("not_configured", "Google Meet import is not set up on this server.")
    if s.scalar(select(m.MeetSession.id).where(m.MeetSession.conference_record == body.conference_record, m.MeetSession.conversation_id.is_not(None))):
        raise conflict("already_imported", "This meeting was already imported.")
    staff = _staff(s, body.staff_id, demo=False) if body.staff_id else None
    channel = "meet_recording" if body.use == "recording" else "meet_transcript"
    c = m.Conversation(channel=channel, type=body.type, title=body.title or reports.default_title(body.type, channel), staff=staff, staff_attribution="confirmed" if staff else "unknown", staff_label=staff.display_name if staff else None, customer_label=body.customer_label,
                       consent_confirmed=True, consent_note=body.consent_note, created_by=user.id, retain_until=now() + timedelta(days=_retention(s)), options={"speakers": body.speakers})
    s.add(c)
    s.flush()
    s.execute(m.MeetSession.__table__.delete().where(m.MeetSession.conference_record == body.conference_record))
    s.add(m.MeetSession(title=c.title, conference_record=body.conference_record, route="workspace_api", conversation_id=c.id, status="importing", created_by=user.id))
    job = jobs.enqueue(s, "meet_import", conversation_id=c.id, user_id=user.id, payload={"conference_record": body.conference_record, "use": body.use, "named": body.title is not None}, key=f"meet:{c.id}")
    log(s, user, "meet.import_requested", "conversation", c.id, use=body.use)
    s.flush()
    return {"conversation": summary(s, c, user), "job": jobs.view(job)}


@router.get("/sessions")
def sessions(user: User, s: Db, offset: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=100)] = 25, demo: bool = False) -> dict:
    """Every Meet consultation in the platform, however it arrived."""
    labels = {"workspace_api": "Imported from Google", "uploaded_recording": "Uploaded recording", "uploaded_transcript": "Uploaded transcript", "desktop_capture": "Captured on a computer"}
    base = select(m.MeetSession, m.Conversation).join(m.Conversation, m.Conversation.id == m.MeetSession.conversation_id).where(m.Conversation.is_demo == demo)
    total = s.scalar(select(func.count()).select_from(base.subquery()))
    rows = s.execute(base.order_by(m.MeetSession.created_at.desc()).offset(offset).limit(limit)).unique().all()
    return page([{"id": str(x.id), "route": x.route, "route_label": labels.get(x.route, x.route), "created_at": iso(x.created_at), "conversation": summary(s, c, user)} for x, c in rows], total, offset, limit)

