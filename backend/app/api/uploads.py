"""Files are sent first, in parts. A conversation or knowledge document is then created from the finished uploads."""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Request
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..core import storage
from ..core.config import get_settings
from ..core.errors import AppError, conflict, invalid, not_found
from ..core.ratelimit import limiter
from ..core.security import now
from ..services import files
from .deps import Db, Principal, User
from .schemas import Body

router = APIRouter(prefix="/uploads", tags=["uploads"])
PART = 4 * 1024 * 1024


class NewUpload(Body):
    file_name: str = Field(min_length=1, max_length=300)
    size: int = Field(gt=0)


def _view(u: m.Upload) -> dict:
    return {"id": str(u.id), "file_name": u.file_name, "size": u.size, "received": u.received, "part_size": PART, "complete": u.received == u.size}


@router.post("", status_code=201)
def start(body: NewUpload, user: User, s: Db) -> dict:
    """Announces a file. It is then sent in parts, so a lost connection does not mean starting again."""
    settings = get_settings()
    if not (user.can("conversations.upload") or user.can("knowledge.upload")):
        user.need("conversations.upload")
    limiter.check("upload", str(user.id), settings.rate_upload * 2)
    if body.size > settings.max_recording_mb * 1024 * 1024:
        raise AppError(413, "file_too_large", f"Files can be up to {settings.max_recording_mb} MB.")
    for old in s.scalars(select(m.Upload).where(m.Upload.user_id == user.id, m.Upload.created_at < now() - timedelta(days=1))):
        s.info.setdefault("erase", []).extend(p["key"] for p in old.parts)  # unfinished uploads are not kept
        s.delete(old)
    row = m.Upload(user_id=user.id, file_name=files.clean_name(body.file_name), size=body.size, parts=[])
    s.add(row)
    s.flush()
    return _view(row)


@router.get("/{upload_id}")
def progress(upload_id: uuid.UUID, user: User, s: Db) -> dict:
    """How much has arrived, so an interrupted upload can continue from there."""
    return _view(_own(s, user, upload_id))


@router.put("/{upload_id}")
async def send_part(upload_id: uuid.UUID, request: Request, user: User, offset: Annotated[int, Query(ge=0)]) -> dict:
    """Body: the raw bytes that follow `offset`. Sending a part again is harmless."""
    from starlette.concurrency import run_in_threadpool

    declared = int(request.headers.get("content-length") or 0)
    if declared > PART:
        raise AppError(413, "part_too_large", f"Send parts of at most {PART // 1024 // 1024} MB.")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > PART:
            raise AppError(413, "part_too_large", f"Send parts of at most {PART // 1024 // 1024} MB.")
    return await run_in_threadpool(_store, user, upload_id, offset, bytes(data))


def _store(user: Principal, upload_id: uuid.UUID, offset: int, data: bytes) -> dict:
    from ..core.db import session_scope

    with session_scope(user.scope) as s:
        row = _own(s, user, upload_id, lock=True)
        if offset + len(data) <= row.received:
            return _view(row)  # already here
        if offset != row.received:
            raise conflict("wrong_offset", f"Continue from byte {row.received}.")
        if not data or row.received + len(data) > row.size:
            raise invalid("wrong_size", "This part does not fit the announced file size.")
        saved = storage.save_bytes(data)
        row.parts = [*row.parts, {"key": saved.key, "size": saved.size}]
        row.received += len(data)
        return _view(row)


def _own(s: Session, user: Principal, upload_id: uuid.UUID, lock: bool = False) -> m.Upload:
    query = select(m.Upload).where(m.Upload.id == upload_id, m.Upload.user_id == user.id)
    row = s.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise not_found("This upload")
    return row


def _parts(row: m.Upload) -> Iterator[bytes]:
    for p in row.parts:
        yield from storage.read_range(p["key"], p["size"])


def finish(s: Session, user: Principal, upload_id: uuid.UUID, limits: dict[str, int], formats: list[str]) -> tuple[files.FileType, str, storage.Stored, str]:
    """Checks a finished upload and stores it as one file. limits: megabytes allowed per kind of file."""
    row = _own(s, user, upload_id, lock=True)
    if row.received != row.size:
        raise conflict("upload_incomplete", f"“{row.file_name}” has not finished uploading.")
    head = b"".join(storage.read_range(row.parts[0]["key"], row.parts[0]["size"], 0, min(8191, row.parts[0]["size"] - 1)))
    found = files.sniff(head, row.file_name)
    if found is None or found.kind not in limits or found.suffix not in formats:
        raise invalid("unsupported_file", f"“{row.file_name}” is not a supported file. Accepted here: {', '.join(f.strip('.').upper() for f in formats)}.")
    if row.size > limits[found.kind] * 1024 * 1024:
        raise AppError(413, "file_too_large", f"“{row.file_name}” is too large. The limit for this kind of file is {limits[found.kind]} MB.")
    try:
        clean, note = files.scan(_parts(row))
    except OSError as exc:
        raise AppError(503, "scanner_unavailable", "The virus scanner is not reachable, so the file was not accepted. Try again later.") from exc
    if not clean:
        raise invalid("malware_found", f"“{row.file_name}” was rejected by the virus scanner.")
    saved = storage.save(_parts(row), row.size + 1)
    s.info.setdefault("erase", []).extend(p["key"] for p in row.parts)
    row.parts = []
    return found, row.file_name, saved, note


def used(s: Session, user: Principal, upload_ids: list[uuid.UUID]) -> uuid.UUID | None:
    """The conversation already made from these uploads, when a phone repeats a request whose answer it never received."""
    return s.scalar(select(m.Upload.conversation_id).where(m.Upload.user_id == user.id, m.Upload.id.in_(upload_ids), m.Upload.conversation_id.is_not(None)).limit(1))


def link(s: Session, upload_ids: list[uuid.UUID], conversation_id: uuid.UUID) -> None:
    for row in s.scalars(select(m.Upload).where(m.Upload.id.in_(upload_ids))):
        row.conversation_id = conversation_id

