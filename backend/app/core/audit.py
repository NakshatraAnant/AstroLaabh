"""Audit history. Each entry contains the hash of the one before it, so changes and gaps can be detected."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..models import AuditLog
from .security import now

_LOCK = 7_406_521  # one writer at a time keeps the chain in order
GENESIS = "0" * 64


def _digest(previous: str, at: str, actor: str, action: str, entity_type: str | None, entity_id: str | None, detail: dict) -> str:
    body = json.dumps([previous, at, actor, action, entity_type, entity_id, detail], sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(body.encode()).hexdigest()


def record(session: Session, action: str, *, actor: str = "system", actor_id=None, entity_type: str | None = None, entity_id: Any = None, ip: str | None = None, **detail) -> None:
    """Adds an entry in the caller's transaction: if the change is rolled back, so is its audit entry.

    Never put conversation text, passwords or tokens in detail.
    """
    session.flush()
    session.execute(text("select pg_advisory_xact_lock(:k)"), {"k": _LOCK})
    previous = session.scalar(select(AuditLog.hash).order_by(AuditLog.id.desc()).limit(1)) or GENESIS
    at, detail = now(), json.loads(json.dumps(detail, default=str))
    entity = None if entity_id is None else str(entity_id)
    session.add(AuditLog(at=at, actor_id=actor_id, actor=actor, action=action, entity_type=entity_type, entity_id=entity, ip=ip, detail=detail, previous_hash=previous,
                         hash=_digest(previous, at.isoformat(), actor, action, entity_type, entity, detail)))
    session.flush()


def verify(session: Session) -> dict:
    """Recalculates every hash. Reports the first entry that does not fit."""
    from datetime import timezone

    previous, checked = GENESIS, 0
    for row in session.scalars(select(AuditLog).order_by(AuditLog.id).execution_options(yield_per=500)):
        expected = _digest(previous, row.at.astimezone(timezone.utc).isoformat(), row.actor, row.action, row.entity_type, row.entity_id, row.detail)
        if row.previous_hash != previous or row.hash != expected:
            return {"intact": False, "entries_checked": checked, "first_problem_id": row.id, "message": f"Entry {row.id} was changed, or an entry before it is missing."}
        previous, checked = row.hash, checked + 1
    return {"intact": True, "entries_checked": checked, "first_problem_id": None, "message": f"All {checked} entries are intact."}
