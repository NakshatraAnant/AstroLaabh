"""Uploading, checking, correcting and analysing conversations."""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import Field, model_validator
from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session

from .. import models as m
from ..core import storage
from ..core.config import get_settings
from ..core.errors import AppError, conflict, invalid, not_found
from ..core.ratelimit import limiter
from ..core.security import now
from ..domain import rubrics
from ..domain.wording import many
from ..services import files, jobs, pipeline, reports
from . import uploads
from .deps import Db, Principal, User, log
from .schemas import Body, Kind, Reason, Short, ident, iso, page

router = APIRouter(tags=["conversations"])
SCREENSHOT, EXPORT, RECORDING, MEET_RECORDING, MEET_TRANSCRIPT = m.CHANNELS


# ---------------------------------------------------------------- creating

class NewConversation(Body):
    source: Literal["whatsapp", "recording", "transcript"]
    type: Kind
    upload_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    pasted_text: str | None = Field(default=None, max_length=400_000)
    title: str | None = Field(default=None, max_length=200)
    staff_id: uuid.UUID | None = None
    customer_label: str | None = Field(default=None, max_length=120)
    occurred_at: datetime | None = None
    phone_owner: Literal["team", "customer", "unknown"] = "unknown"  # who owns the phone the screenshots come from
    speakers: int | None = Field(default=None, ge=1, le=6)
    speech_model: Literal["hinglish-apex", "hinglish-swift", "whisper-small"] | None = None
    google_meet: bool = False
    consent_confirmed: bool = False
    consent_note: str | None = Field(default=None, max_length=300)
    allow_duplicate: bool = False
    is_demo: bool = False  # sample data: shown and counted separately from real conversations

    @model_validator(mode="after")
    def _one_source(self):
        if bool(self.upload_ids) == bool((self.pasted_text or "").strip()):
            raise ValueError("Send either finished uploads or pasted text.")
        if self.pasted_text and self.source == "recording":
            raise ValueError("A recording must be uploaded as a file.")
        return self


@router.post("/conversations", status_code=201)
def create(body: NewConversation, user: User, s: Db) -> dict:
    """Starts processing and returns at once. Follow the job to see progress."""
    user.need("conversations.upload")
    settings = get_settings()
    limiter.check("conversations", str(user.id), settings.rate_upload)
    if body.upload_ids and (done := uploads.used(s, user, body.upload_ids)) and (existing := s.get(m.Conversation, done)):
        return {"conversation": summary(s, existing, user), "job": jobs.view(jobs.active(s, existing.id))}
    if body.source != "whatsapp" and not body.consent_confirmed:
        raise invalid("consent_required", "Confirm that everyone in this recording agreed to it being recorded and analysed.")
    staff = _staff(s, body.staff_id, body.is_demo) if body.staff_id else (s.get(m.Staff, user.staff_id) if user.staff_id else None)
    if staff and staff.is_demo != body.is_demo:
        staff = None  # someone who works with sample data only is not the person in a real conversation, and the other way round
    stored: list[tuple] = []
    if body.pasted_text:
        data = body.pasted_text.encode()
        stored.append((files.FileType("text", "text/plain", ".txt"), "Pasted text.txt", storage.save_bytes(data), "not_scanned"))
    for upload_id in body.upload_ids:
        stored.append(uploads.finish(s, user, upload_id, *_accepts(body.source)))
    try:
        channel, kinds = _channel(body, stored)
        if not body.allow_duplicate and (twin := s.scalar(select(m.Conversation).join(m.Media).where(m.Media.sha256.in_([x[2].sha256 for x in stored]), m.Conversation.is_demo == body.is_demo).limit(1))):
            raise AppError(409, "duplicate_upload", f"This file was already uploaded as “{twin.title}”.", {"conversation_id": str(twin.id), "title": twin.title})
        name = stored[0][1]
        conversation = m.Conversation(
            channel=channel, type=body.type, title=(body.title or "").strip()[:200] or _title(body, name, channel), staff=staff, staff_attribution="confirmed" if body.staff_id else "suggested" if staff else "unknown", staff_label=staff.display_name if staff else None,
            customer_label=(body.customer_label or "").strip() or None, occurred_at=body.occurred_at, consent_confirmed=body.consent_confirmed, consent_note=body.consent_note, created_by=user.id, retain_until=now() + timedelta(days=_retention(s)),
            is_demo=body.is_demo, options={"phone_owner": body.phone_owner, "speakers": body.speakers, "speech_model": body.speech_model},
        )
        s.add(conversation)
        s.flush()
        for n, ((found, file_name, saved, note), kind) in enumerate(zip(stored, kinds, strict=True)):
            s.add(m.Media(conversation_id=conversation.id, kind=kind, original_name=file_name, mime=found.mime, size=saved.size, sha256=saved.sha256, storage_key=saved.key, position=n, meta={"virus_scan": note}))
        uploads.link(s, body.upload_ids, conversation.id)
        if channel.startswith("meet"):
            s.add(m.MeetSession(title=conversation.title, route="uploaded_recording" if channel == MEET_RECORDING else "uploaded_transcript", conversation_id=conversation.id, status="imported", created_by=user.id))
        job = jobs.enqueue(s, {"whatsapp": "extract_whatsapp", "recording": "transcribe", "transcript": "import_transcript"}[body.source], conversation_id=conversation.id, user_id=user.id, key=f"read:{conversation.id}")
        log(s, user, "conversation.uploaded", "conversation", conversation.id, channel=channel, type=body.type, files=len(stored), consent=body.consent_confirmed, sample=body.is_demo)
        s.flush()
        return {"conversation": summary(s, conversation, user), "job": jobs.view(job)}
    except BaseException:
        for x in stored:  # the transaction is rolled back, so these files would never be used
            storage.delete(x[2].key)
        s.info.pop("erase", None)
        raise


def _accepts(source: str) -> tuple[dict[str, int], list[str]]:
    settings = get_settings()
    if source == "whatsapp":
        return {"image": settings.max_image_mb, "pdf": settings.max_document_mb, "text": settings.max_text_mb}, files.WHATSAPP_FORMATS
    if source == "recording":
        return {"audio": settings.max_recording_mb, "video": settings.max_recording_mb}, files.RECORDING_FORMATS
    return {"text": settings.max_text_mb, "document": settings.max_document_mb}, files.TRANSCRIPT_FORMATS


def _channel(body: NewConversation, stored: list[tuple]) -> tuple[str, list[str]]:
    kinds = [x[0].kind for x in stored]
    if body.source == "recording":
        if len(stored) != 1:
            raise invalid("one_recording", "Upload one recording at a time.")
        return (MEET_RECORDING if body.google_meet else RECORDING), kinds
    if body.source == "transcript":
        if len(stored) != 1:
            raise invalid("one_transcript", "Upload one transcript at a time.")
        return (MEET_TRANSCRIPT if body.google_meet else RECORDING), ["transcript"]
    if "text" in kinds:
        if len(stored) != 1:
            raise invalid("one_export", "Upload one chat export at a time, separately from screenshots.")
        return EXPORT, kinds
    if len(stored) > get_settings().max_images_per_upload:
        raise invalid("too_many_images", f"Upload at most {get_settings().max_images_per_upload} screenshots at a time.")
    return SCREENSHOT, kinds


def _title(body: NewConversation, name: str, channel: str) -> str:
    if m_ := re.match(r"whatsapp chat (?:with|-) (.+?)\.(?:txt|zip)$", name, re.IGNORECASE):
        from ..services.extraction import mask_phone
        return f"Chat with {mask_phone(m_.group(1))}"[:200]
    return f"{reports.TYPES[body.type]} – {reports.CHANNELS[channel]}, {(body.occurred_at or now()).astimezone().strftime('%d %b %Y')}"


def _staff(s: Session, staff_id: uuid.UUID, demo: bool) -> m.Staff:
    found = s.get(m.Staff, staff_id)
    if found is None or not found.is_active or found.is_demo != demo:
        raise invalid("unknown_staff", "This team member does not exist or is no longer active.")
    return found


def _retention(s: Session) -> int:
    row = s.get(m.SystemSetting, "retention_days")
    return int(row.value) if row else get_settings().default_retention_days


# ---------------------------------------------------------------- listing and reading

def visible(s: Session, conversation_id: uuid.UUID) -> m.Conversation:
    """Row-level security decides whether the caller may see it."""
    found = s.get(m.Conversation, conversation_id)
    if found is None:
        raise not_found("This conversation")
    return found


def current(s: Session, conversation_id: uuid.UUID) -> m.Analysis | None:
    return s.scalar(select(m.Analysis).where(m.Analysis.conversation_id == conversation_id, m.Analysis.is_current))


def summary(s: Session, c: m.Conversation, user: Principal, analysis: m.Analysis | None = None, risks: int | None = None) -> dict:
    scores = user.can("internal_reports.view")
    analysis = analysis or current(s, c.id)
    return {
        "id": str(c.id), "title": c.title, "channel": c.channel, "channel_label": reports.CHANNELS[c.channel], "type": c.type, "type_label": reports.TYPES[c.type], "status": c.status, "is_demo": c.is_demo,
        "staff": {"id": ident(c.staff_id), "name": reports.staff_name(c), "kind": c.staff.kind if c.staff else None, "attribution": c.staff_attribution}, "customer": c.customer_label, "occurred_at": iso(c.occurred_at), "created_at": iso(c.created_at),
        "score": analysis.overall_score if analysis and scores else None, "coverage": analysis.evidence_coverage if analysis and scores else None, "needs_attention": bool(analysis and scores and analysis.needs_attention),
        "attention_reasons": analysis.attention_reasons if analysis and scores else [], "open_high_risks": risks if scores else None, "changed_since_analysis": bool((c.options or {}).get("changed_since_analysis")), "job": jobs.view(jobs.active(s, c.id)),
    }


@router.get("/conversations")
def listing(
    user: User, s: Db, source: Literal["whatsapp", "calls", "meet"] | None = None, type: Kind | None = None, status: Literal["extracting", "needs_review", "analysing", "analysed", "failed"] | None = None, staff_id: uuid.UUID | None = None, team: str | None = None,
    attention: bool | None = None, risk: Literal["high", "medium", "low"] | None = None, q: Annotated[str | None, Query(max_length=100)] = None, since: datetime | None = None, until: datetime | None = None, demo: bool = False,
    offset: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> dict:
    """Conversations the caller may see, newest first. Scores are included only with the right to see internal reports."""
    when = func.coalesce(m.Conversation.occurred_at, m.Conversation.created_at)
    where = [m.Conversation.is_demo == demo]
    if source:
        where.append(m.Conversation.channel.in_({"whatsapp": (SCREENSHOT, EXPORT), "calls": (RECORDING, MEET_RECORDING, MEET_TRANSCRIPT), "meet": (MEET_RECORDING, MEET_TRANSCRIPT)}[source]))
    if type:
        where.append(m.Conversation.type == type)
    if status:
        where.append(m.Conversation.status == status)
    if staff_id:
        where.append(m.Conversation.staff_id == staff_id)
    if team:
        where.append(m.Conversation.staff_id.in_(select(m.Staff.id).where(m.Staff.team == team)))
    if since:
        where.append(when >= since)
    if until:
        where.append(when < until)
    if attention is not None and user.can("internal_reports.view"):
        where.append(m.Analysis.needs_attention.is_(True) if attention else or_(m.Analysis.id.is_(None), m.Analysis.needs_attention.is_(False)))
    if risk and user.can("internal_reports.view"):
        where.append(exists().where(m.Finding.analysis_id == m.Analysis.id, m.Finding.severity == risk, m.Finding.status == "open", m.Finding.category == "risk"))
    if q and q.strip():
        like = f"%{re.sub(r'([%_\\\\])', r'\\\\\1', q.strip())}%"
        where.append(or_(m.Conversation.title.ilike(like), m.Conversation.customer_label.ilike(like), m.Conversation.staff_label.ilike(like), exists().where(m.Utterance.conversation_id == m.Conversation.id, m.Utterance.text.ilike(like))))
    base = select(m.Conversation, m.Analysis).outerjoin(m.Analysis, and_(m.Analysis.conversation_id == m.Conversation.id, m.Analysis.is_current)).where(*where)
    total = s.scalar(select(func.count()).select_from(base.order_by(None).subquery()))
    rows = s.execute(base.order_by(when.desc(), m.Conversation.id).offset(offset).limit(limit)).unique().all()
    found = [a.id for _, a in rows if a]
    risks = dict(s.execute(select(m.Finding.analysis_id, func.count()).where(m.Finding.analysis_id.in_(found), m.Finding.severity == "high", m.Finding.status == "open", m.Finding.category == "risk").group_by(m.Finding.analysis_id)).all())
    return page([summary(s, c, user, a, risks.get(a.id, 0) if a else 0) for c, a in rows], total, offset, limit)


@router.get("/conversations/{conversation_id}")
def detail(conversation_id: uuid.UUID, user: User, s: Db) -> dict:
    """One conversation: its files, processing state, input quality, consent and reports."""
    c = visible(s, conversation_id)
    media = s.scalars(select(m.Media).where(m.Media.conversation_id == c.id).order_by(m.Media.position))
    transcript = s.scalar(select(m.Transcript).where(m.Transcript.conversation_id == c.id).order_by(m.Transcript.created_at.desc()).limit(1))
    last = s.scalar(select(m.Job).where(m.Job.conversation_id == c.id).order_by(m.Job.created_at.desc()).limit(1))
    report = s.scalar(select(m.CustomerReport).where(m.CustomerReport.conversation_id == c.id).order_by(m.CustomerReport.revision.desc()).limit(1))
    return {
        **summary(s, c, user), "last_job": jobs.view(last), "quality": {**(c.input_quality or {}), "notes": _notes(c)}, "consent": {"confirmed": c.consent_confirmed, "note": c.consent_note}, "retain_until": iso(c.retain_until),
        "media": [{"id": str(x.id), "kind": x.kind, "name": x.original_name, "mime": x.mime, "size": x.size, "duration_ms": x.duration_ms, "position": x.position} for x in media],
        "transcript": {"source": transcript.source, "language": transcript.language, "duration_ms": transcript.duration_ms, "speech_model": transcript.asr_model, "speaker_method": transcript.diarization, "timings": transcript.timings} if transcript else None,
        "customer_report": {"id": str(report.id), "status": report.status, "revision": report.revision} if report else None, "rubric": rubrics.rubric_key(c.channel, c.type),
    }


def _notes(c: m.Conversation) -> list[dict]:
    """What the reader noticed about the file. The request to confirm the speakers ends when somebody has done it."""
    done = (c.options or {}).get("speakers_confirmed")
    return [n for n in (c.input_quality or {}).get("notes", []) if not (done and n.get("code") == "confirm_speakers")]


@router.get("/conversations/{conversation_id}/messages")
def messages(conversation_id: uuid.UUID, user: User, s: Db) -> dict:
    """The messages or transcript passages, with uncertain places marked and suggestions for who is who."""
    c = visible(s, conversation_id)
    rows = pipeline.utterances(s, c.id)
    images = {x.id: x.position for x in s.scalars(select(m.Media).where(m.Media.conversation_id == c.id))}
    return {"items": [_message(u, images) for u in rows], "suggestions": (c.input_quality or {}).get("speaker_suggestions", {}), "notes": _notes(c), "unplaced_text": (c.input_quality or {}).get("unplaced_text", [])}


def _message(u: m.Utterance, images: dict) -> dict:
    return {"id": str(u.id), "ref": u.ref, "role": u.role, "speaker": u.speaker, "speaker_confidence": u.speaker_confidence, "text": u.text, "original_text": u.original_text if u.original_text != u.text else None, "confidence": u.confidence, "sent_at": iso(u.sent_at), "time_text": u.time_text,
            "start_ms": u.start_ms, "end_ms": u.end_ms, "flags": u.flags, "weak_words": (u.meta or {}).get("weak_words", []), "image": images.get(u.media_id), "edited": u.edited_at is not None}


@router.get("/media/{media_id}")
def media_content(media_id: uuid.UUID, request: Request, user: User, s: Db) -> Response:
    """The original file. Supports ranges, so a recording can be played from any point."""
    row = s.get(m.Media, media_id)
    if row is None:
        raise not_found("This file")
    start, end, status = 0, row.size - 1, 200
    if m_ := re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("range", "")):
        first, last = m_.groups()
        if first:
            start, end = int(first), min(int(last), row.size - 1) if last else row.size - 1
        elif last:
            start = max(0, row.size - int(last))
        if start > end or start >= row.size:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{row.size}"})
        status = 206
    log(s, user, "media.opened", "conversation", row.conversation_id, file=str(row.id)) if start == 0 else None
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(end - start + 1), "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff", "Content-Disposition": "attachment"}
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{row.size}"
    return StreamingResponse(storage.read_range(row.storage_key, row.size, start, end), status_code=status, media_type=row.mime, headers=headers)


# ---------------------------------------------------------------- correcting

class Change(Body):
    id: uuid.UUID
    text: str | None = Field(default=None, min_length=1, max_length=8000)
    role: Literal["team", "customer", "system", "unknown"] | None = None
    checked: bool = False  # "I compared this with the original and it is right"


class NewMessage(Body):
    after_id: uuid.UUID | None = None  # none = at the start
    role: Literal["team", "customer", "system", "unknown"]
    text: str = Field(min_length=1, max_length=8000)


class Corrections(Body):
    change: list[Change] = Field(default_factory=list, max_length=1500)
    add: list[NewMessage] = Field(default_factory=list, max_length=50)
    remove: list[uuid.UUID] = Field(default_factory=list, max_length=500)
    restore: list[uuid.UUID] = Field(default_factory=list, max_length=500)
    order: list[uuid.UUID] | None = Field(default=None, max_length=1500)  # every message id, in the right order


UNSURE_TEXT = {"unclear", "unclear_text", "low_confidence", "check_numbers", "no_text"}
UNSURE_SPEAKER = {"speaker_unknown", "speaker_uncertain"}


@router.patch("/conversations/{conversation_id}/messages")
def correct(conversation_id: uuid.UUID, body: Corrections, user: User, s: Db) -> dict:
    """Corrections made while checking an extraction. The extracted original stays stored next to each change."""
    user.need("conversations.edit")
    c = editable(s, conversation_id)
    rows = {u.id: u for u in pipeline.utterances(s, c.id)}

    def pick(message_id: uuid.UUID) -> m.Utterance:
        if message_id not in rows:
            raise not_found("This message")
        return rows[message_id]

    for change in body.change:
        u, flags = pick(change.id), set()
        if change.text is not None and change.text.strip() != u.text:
            u.text, u.confidence = change.text.strip(), 1.0
            flags |= UNSURE_TEXT
        if change.role is not None:
            u.role, u.speaker_confidence = change.role, 1.0
            flags |= UNSURE_SPEAKER
        if change.checked:
            u.confidence = max(u.confidence or 0, 0.95)
            flags |= UNSURE_TEXT
        u.flags = [f for f in u.flags if f not in flags]
        _edited(u, user)
    for message_id in body.remove:
        u = pick(message_id)
        u.flags = list(dict.fromkeys([*u.flags, "removed"]))
        _edited(u, user)
    for message_id in body.restore:
        u = pick(message_id)
        u.flags = [f for f in u.flags if f != "removed"]
        _edited(u, user)
    top = max((int(u.ref[1:]) for u in rows.values()), default=0)
    ordered = sorted(rows.values(), key=lambda u: u.seq)
    for n, new in enumerate(body.add, 1):
        at = 0 if new.after_id is None else ordered.index(pick(new.after_id)) + 1
        u = m.Utterance(id=uuid.uuid4(), conversation_id=c.id, seq=0, ref=f"M{top + n}", role=new.role, speaker=None, speaker_confidence=1.0, text=new.text.strip(), original_text="", confidence=1.0, flags=["added_by_reviewer"], meta={})
        _edited(u, user)
        s.add(u)
        rows[u.id] = u
        ordered.insert(at, u)
    if body.order is not None:
        if set(body.order) != {u.id for u in ordered if u.id in set(body.order)} or len(set(body.order)) != len(body.order) or len(body.order) != len(ordered) - len(body.add):
            raise invalid("incomplete_order", "The new order must list every message once.")
        place = {x: i for i, x in enumerate(body.order)}
        if not body.add:
            ordered.sort(key=lambda u: place[u.id])
            for u in ordered:
                u.flags = [f for f in u.flags if f not in ("order_uncertain", "out_of_order")]
    for n, u in enumerate(ordered, 1):
        u.seq = n * 10
    _changed(s, c, user, "messages.corrected", changed=len(body.change), added=len(body.add), removed=len(body.remove), restored=len(body.restore), reordered=body.order is not None)
    return messages(conversation_id, user, s)


class Assignment(Body):
    speaker: str = Field(max_length=120)
    role: Literal["team", "customer", "unknown"]
    name: str | None = Field(default=None, max_length=120)


class Speakers(Body):
    assignments: list[Assignment] = Field(default_factory=list, max_length=40)
    phone_owner: Literal["team", "customer"] | None = None  # screenshots: who is on the right
    staff_id: uuid.UUID | None = None
    customer_label: str | None = Field(default=None, max_length=120)


@router.put("/conversations/{conversation_id}/speakers")
def set_speakers(conversation_id: uuid.UUID, body: Speakers, user: User, s: Db) -> dict:
    """A person confirms who is who. Analysis relies on this, never on the automatic suggestion alone."""
    user.need("conversations.edit")
    c = editable(s, conversation_id)
    rows = pipeline.utterances(s, c.id)
    chosen = {a.speaker: a for a in body.assignments}
    for u in rows:
        if u.role == "system":
            continue
        if body.phone_owner and (side := (u.meta or {}).get("side")):
            u.role = body.phone_owner if side == "right" else ("customer" if body.phone_owner == "team" else "team")
        elif u.speaker in chosen:
            u.role = chosen[u.speaker].role
            if chosen[u.speaker].name:
                u.meta = {**(u.meta or {}), "speaker_as_detected": (u.meta or {}).get("speaker_as_detected", u.speaker)}
                u.speaker = chosen[u.speaker].name.strip()
        else:
            continue
        if u.role != "unknown":
            u.speaker_confidence = 1.0 if "speaker_uncertain" not in u.flags else max(u.speaker_confidence or 0, 0.7)
            u.flags = [f for f in u.flags if f != "speaker_unknown"]
    if body.phone_owner:
        c.options = {**(c.options or {}), "phone_owner": body.phone_owner}
    if body.staff_id:
        staff = _staff(s, body.staff_id, c.is_demo)
        c.staff, c.staff_label, c.staff_attribution = staff, staff.display_name, "confirmed"
    if body.customer_label:
        c.customer_label = body.customer_label.strip()
    c.options = {**(c.options or {}), "speakers_confirmed": True}
    _changed(s, c, user, "speakers.confirmed", staff=ident(c.staff_id))
    return messages(conversation_id, user, s)


class Details(Body):
    title: Short | None = None
    type: Kind | None = None
    staff_id: uuid.UUID | None = None
    clear_staff: bool = False
    customer_label: str | None = Field(default=None, max_length=120)
    occurred_at: datetime | None = None


@router.patch("/conversations/{conversation_id}")
def update_details(conversation_id: uuid.UUID, body: Details, user: User, s: Db) -> dict:
    """Changes the title, type, customer, date or team member."""
    user.need("conversations.edit")
    c = editable(s, conversation_id)
    if body.title:
        c.title = body.title
    if body.type and body.type != c.type:
        c.type = body.type
        c.options = {**(c.options or {}), "changed_since_analysis": bool(current(s, c.id))}
    if body.clear_staff:
        c.staff, c.staff_label, c.staff_attribution = None, None, "unknown"
    elif body.staff_id:
        staff = _staff(s, body.staff_id, c.is_demo)
        c.staff, c.staff_label, c.staff_attribution = staff, staff.display_name, "confirmed"
    if body.customer_label is not None:
        c.customer_label = body.customer_label.strip() or None
    if body.occurred_at:
        c.occurred_at = body.occurred_at
    log(s, user, "conversation.updated", "conversation", c.id, fields=sorted(body.model_fields_set))
    s.flush()
    return detail(conversation_id, user, s)


def editable(s: Session, conversation_id: uuid.UUID) -> m.Conversation:
    c = visible(s, conversation_id)
    if jobs.active(s, c.id):
        raise conflict("busy", "This conversation is being processed. Wait until it has finished.")
    return c


def _edited(u: m.Utterance, user: Principal) -> None:
    u.edited_by, u.edited_at = user.id, now()


def _changed(s: Session, c: m.Conversation, user: Principal, action: str, **facts) -> None:
    if current(s, c.id):
        c.options = {**(c.options or {}), "changed_since_analysis": True}
    log(s, user, action, "conversation", c.id, **facts)
    s.flush()


# ---------------------------------------------------------------- processing

class Start(Body):
    accept_unknown_speakers: bool = False


@router.post("/conversations/{conversation_id}/analyse", status_code=202)
def analyse(conversation_id: uuid.UUID, body: Start, user: User, s: Db) -> dict:
    """Queues the analysis. Refuses to guess: speakers must be confirmed, or accepted as unknown."""
    if not user.can("conversations.analyse"):
        user.need("conversations.upload")  # people may analyse what they uploaded themselves
    c = editable(s, conversation_id)
    if c.status not in ("needs_review", "analysed"):
        raise conflict("not_ready", "This conversation has not been read yet.")
    rows = [u for u in pipeline.utterances(s, c.id) if "removed" not in u.flags and u.role != "system"]
    known = [u for u in rows if u.role in ("team", "customer")]
    if not known:
        raise conflict("speakers_unconfirmed", "Say who is from AstroLaabh before starting the analysis.")
    unknown = len(rows) - len(known)
    if unknown and not body.accept_unknown_speakers:
        raise AppError(409, "speakers_unconfirmed", f"The speaker of {many(unknown, 'message', 'messages')} is unknown. Say who it was, or continue without using this as evidence.", {"unknown": unknown})
    job = jobs.enqueue(s, "analyse", conversation_id=c.id, user_id=user.id, payload={"user_id": str(user.id)})
    c.status = "analysing"
    c.options = {**(c.options or {}), "changed_since_analysis": False}
    log(s, user, "analysis.requested", "conversation", c.id, unknown_speakers=unknown)
    return {"job": jobs.view(job)}


@router.post("/conversations/{conversation_id}/retry", status_code=202)
def retry(conversation_id: uuid.UUID, user: User, s: Db) -> dict:
    """Repeats the last step after a failure."""
    user.need("conversations.upload")
    c = editable(s, conversation_id)
    last = s.scalar(select(m.Job).where(m.Job.conversation_id == c.id).order_by(m.Job.created_at.desc()).limit(1))
    if last is None or last.status not in ("failed", "cancelled"):
        raise conflict("nothing_to_retry", "The last step did not fail.")
    job = jobs.enqueue(s, last.kind, conversation_id=c.id, user_id=user.id, payload=last.payload)
    c.status = "analysing" if last.kind == "analyse" else "extracting"
    log(s, user, "job.retried", "conversation", c.id, kind=last.kind)
    return {"job": jobs.view(job)}


class Delete(Body):
    reason: Reason


@router.post("/conversations/{conversation_id}/delete", status_code=204)
def remove(conversation_id: uuid.UUID, body: Delete, user: User, s: Db) -> None:
    """Permanently deletes the conversation, its files, transcript, scores and reports. The audit entry stays."""
    user.need("conversations.delete")
    c = editable(s, conversation_id)
    count = pipeline.delete_conversation(s, c)
    log(s, user, "conversation.deleted", "conversation", conversation_id, reason=body.reason, files=count, channel=c.channel)
