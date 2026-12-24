"""The processing queue, kept in PostgreSQL so nothing is lost when a process stops."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..core.security import now

LABELS = {
    "extract_whatsapp": "Reading the chat", "transcribe": "Transcribing the recording", "import_transcript": "Reading the transcript", "analyse": "Analysing the conversation",
    "ingest_knowledge": "Reading the knowledge document", "evaluation_run": "Running quality tests", "retention": "Removing expired conversations", "meet_import": "Fetching from Google Meet",
}


def enqueue(s: Session, kind: str, *, conversation_id: uuid.UUID | None = None, payload: dict | None = None, user_id: uuid.UUID | None = None, key: str | None = None, attempts: int = 3) -> m.Job:
    """Adds a job. With the same key, a job that is waiting, running or done is returned instead of a second one."""
    if key:
        existing = s.scalar(select(m.Job).where(m.Job.idempotency_key == key))
        if existing and existing.status in ("queued", "running", "succeeded"):
            return existing
        if existing:  # a failed or cancelled job may be tried again
            existing.idempotency_key = None
            s.flush()
    job = m.Job(kind=kind, conversation_id=conversation_id, payload=payload or {}, created_by=user_id, idempotency_key=key, max_attempts=attempts, stage="Waiting to start", run_after=now())
    s.add(job)
    s.flush()
    return job


def active(s: Session, conversation_id: uuid.UUID) -> m.Job | None:
    return s.scalar(select(m.Job).where(m.Job.conversation_id == conversation_id, m.Job.status.in_(("queued", "running"))).order_by(m.Job.created_at.desc()).limit(1))


def view(job: m.Job | None) -> dict | None:
    if job is None:
        return None
    return {
        "id": str(job.id), "kind": job.kind, "label": LABELS.get(job.kind, job.kind), "status": job.status, "stage": job.stage, "progress": job.progress, "attempts": job.attempts, "max_attempts": job.max_attempts,
        "conversation_id": str(job.conversation_id) if job.conversation_id else None, "error": {"code": job.error_code, "message": job.error_message} if job.error_code else None,
        "created_at": job.created_at.isoformat() if job.created_at else None, "started_at": job.started_at.isoformat() if job.started_at else None, "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }
