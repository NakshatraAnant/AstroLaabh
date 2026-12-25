"""Approved product knowledge: upload, extract, review, approve, search. Nothing counts as a reference before approval."""
from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import Field
from sqlalchemy import func, or_, select

from .. import models as m
from ..core.config import get_settings
from ..core.errors import AppError, conflict, not_found
from ..core.ratelimit import limiter
from ..core.security import now
from ..domain import glossary as g
from ..services import files, jobs, pipeline, verification
from . import uploads
from .deps import Db, User, log
from .schemas import Body, Reason, Title, iso, page

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

CATEGORIES = {
    "catalogue": "Gemstone catalogue and prices", "specifications": "Specifications and attributes", "claims": "Approved product claims", "wearing": "Wearing instructions", "remedies": "Rituals and remedies", "restrictions": "Product restrictions", "faq": "Frequently asked questions",
    "expert": "Expert-approved references", "policy": "Policies", "guidelines": "Internal evaluation guidelines", "training": "Training material",
}
Category = Literal["catalogue", "specifications", "claims", "wearing", "remedies", "restrictions", "faq", "expert", "policy", "guidelines", "training"]


def version_view(v: m.KnowledgeVersion) -> dict:
    return {"id": str(v.id), "document_id": str(v.document_id), "version": v.version, "status": v.status, "file_name": v.file_name, "size": v.size, "stats": v.stats, "review_note": v.review_note, "reviewed_at": iso(v.reviewed_at), "created_at": iso(v.created_at)}


@router.get("/documents")
def documents(user: User, s: Db, category: Category | None = None, archived: bool = False) -> dict:
    """Reference documents with their approved and newest version."""
    user.need("knowledge.view")
    where = [m.KnowledgeDocument.archived_at.is_not(None) if archived else m.KnowledgeDocument.archived_at.is_(None)]
    if category:
        where.append(m.KnowledgeDocument.category == category)
    versions: dict[uuid.UUID, list[m.KnowledgeVersion]] = {}
    for v in s.scalars(select(m.KnowledgeVersion).order_by(m.KnowledgeVersion.version.desc())):
        versions.setdefault(v.document_id, []).append(v)
    items = []
    for d in s.scalars(select(m.KnowledgeDocument).where(*where).order_by(m.KnowledgeDocument.title)):
        own = versions.get(d.id, [])
        live = next((v for v in own if v.status == "approved"), None)
        if not live and not (user.can("knowledge.upload") or user.can("knowledge.approve")):
            continue  # unapproved material is visible only to people who prepare or approve it
        items.append({"id": str(d.id), "title": d.title, "category": d.category, "category_label": CATEGORIES.get(d.category, d.category), "is_sample": d.is_sample, "approved": version_view(live) if live else None, "latest": version_view(own[0]) if own else None, "versions": len(own)})
    return {"items": items, "categories": [{"key": k, "label": v} for k, v in CATEGORIES.items()], "waiting_for_review": sum(v.status == "in_review" for own in versions.values() for v in own)}


class NewDocument(Body):
    upload_id: uuid.UUID
    title: Title
    category: Category
    document_id: uuid.UUID | None = None  # set to add a new version of an existing document
    is_sample: bool = False


@router.post("/documents", status_code=201)
def add_document(body: NewDocument, user: User, s: Db) -> dict:
    """Adds a document, or a new version of one, and starts reading it. Nothing becomes a reference before a person approves it."""
    user.need("knowledge.upload")
    settings = get_settings()
    limiter.check("knowledge", str(user.id), settings.rate_upload)
    limit = settings.max_document_mb
    found, name, saved, note = uploads.finish(s, user, body.upload_id, {"text": limit, "document": limit, "pdf": limit}, files.KNOWLEDGE_FORMATS)
    if body.document_id:
        document = s.get(m.KnowledgeDocument, body.document_id)
        if document is None or document.archived_at:
            raise not_found("This document")
        if s.scalar(select(m.KnowledgeVersion.id).where(m.KnowledgeVersion.document_id == document.id, m.KnowledgeVersion.status.in_(("extracting", "in_review"))).limit(1)):
            raise conflict("review_pending", "Another version of this document is still waiting for review.")
    else:
        document = m.KnowledgeDocument(title=body.title, category=body.category, is_sample=body.is_sample, created_by=user.id)
        s.add(document)
        s.flush()
    number = (s.scalar(select(func.max(m.KnowledgeVersion.version)).where(m.KnowledgeVersion.document_id == document.id)) or 0) + 1
    version = m.KnowledgeVersion(document_id=document.id, version=number, status="extracting", file_name=name, mime=found.mime, size=saved.size, sha256=saved.sha256, storage_key=saved.key, created_by=user.id)
    s.add(version)
    s.flush()
    job = jobs.enqueue(s, "ingest_knowledge", payload={"version_id": str(version.id)}, user_id=user.id, key=f"knowledge:{version.id}")
    log(s, user, "knowledge.uploaded", "knowledge_version", version.id, title=document.title, version=number, virus_scan=note)
    return {"version": version_view(version), "job": jobs.view(job)}


def _version(s, user, version_id: uuid.UUID) -> m.KnowledgeVersion:
    v = s.get(m.KnowledgeVersion, version_id)
    if v is None or (v.status != "approved" and not (user.can("knowledge.upload") or user.can("knowledge.approve"))):
        raise not_found("This document")
    return v


@router.get("/versions/{version_id}")
def version(version_id: uuid.UUID, user: User, s: Db) -> dict:
    """Everything that was extracted, so the reviewer sees exactly what would become a reference."""
    user.need("knowledge.view")
    v = _version(s, user, version_id)
    products = s.scalars(select(m.Product).where(m.Product.version_id == v.id).order_by(m.Product.name).limit(500))
    facts = s.scalars(select(m.ApprovedFact).where(m.ApprovedFact.version_id == v.id).order_by(m.ApprovedFact.subject, m.ApprovedFact.attribute).limit(1000))
    passages = s.scalars(select(m.KnowledgeChunk).where(m.KnowledgeChunk.version_id == v.id).order_by(m.KnowledgeChunk.seq).limit(500))
    history = s.scalars(select(m.KnowledgeVersion).where(m.KnowledgeVersion.document_id == v.document_id).order_by(m.KnowledgeVersion.version.desc()))
    job = s.scalar(select(m.Job).where(m.Job.idempotency_key == f"knowledge:{v.id}"))
    return {
        **version_view(v), "title": v.document.title, "category": v.document.category, "category_label": CATEGORIES.get(v.document.category, v.document.category), "is_sample": v.document.is_sample, "issues": v.issues, "job": jobs.view(job), "can_approve": user.can("knowledge.approve") and v.status == "in_review",
        "products": [{"sku": p.sku, "name": p.name, "gemstone": g.label("gemstone", p.gemstone) if p.gemstone else None, "price_inr": p.price_inr, "price_unit": p.price_unit, "availability": p.availability, "url": p.url, "attributes": p.attributes} for p in products],
        "facts": [{"subject": g.subject_label(f.subject), "attribute": f.attribute.replace("_", " "), "values": [verification.show(f.attribute, x) for x in f.values], "source_text": f.source_text, "location": f.location} for f in facts],
        "passages": [{"heading": c.heading, "location": c.location, "text": c.text} for c in passages], "history": [version_view(x) for x in history],
    }


class Review(Body):
    note: str = Field(default="", max_length=1000)
    accept_warnings: bool = False


@router.post("/versions/{version_id}/approve")
def approve(version_id: uuid.UUID, body: Review, user: User, s: Db) -> dict:
    """Makes this version the reference for new analyses. Earlier analyses keep the version they used."""
    user.need("knowledge.approve")
    v = s.scalar(select(m.KnowledgeVersion).where(m.KnowledgeVersion.id == version_id).with_for_update(of=m.KnowledgeVersion))
    if v is None:
        raise not_found("This document")
    if v.status != "in_review":
        raise conflict("wrong_status", "Only a document waiting for review can be approved.")
    errors = [i for i in v.issues if i["severity"] == "error"]
    if errors:
        raise AppError(409, "has_errors", "Fix these problems in the file and upload it again.", errors)
    warnings = [i for i in v.issues if i["severity"] == "warning"]
    if warnings and not body.accept_warnings:
        raise AppError(409, "has_warnings", "Check these points, then approve again.", warnings)
    for old in s.scalars(select(m.KnowledgeVersion).where(m.KnowledgeVersion.document_id == v.document_id, m.KnowledgeVersion.status == "approved")):
        old.status = "superseded"
    s.flush()
    v.status, v.review_note, v.reviewed_by, v.reviewed_at = "approved", body.note or None, user.id, now()
    log(s, user, "knowledge.approved", "knowledge_version", v.id, title=v.document.title, version=v.version, warnings_accepted=len(warnings))
    s.flush()
    return version(version_id, user, s)


class Rejection(Body):
    note: Reason


@router.post("/versions/{version_id}/reject")
def reject(version_id: uuid.UUID, body: Rejection, user: User, s: Db) -> dict:
    """Declines a version with a reason."""
    user.need("knowledge.approve")
    v = _version(s, user, version_id)
    if v.status != "in_review":
        raise conflict("wrong_status", "Only a document waiting for review can be rejected.")
    v.status, v.review_note, v.reviewed_by, v.reviewed_at = "rejected", body.note, user.id, now()
    pipeline.notify(s, [v.created_by], "knowledge_rejected", "Knowledge document rejected", f"“{v.document.title}”: {body.note}")
    log(s, user, "knowledge.rejected", "knowledge_version", v.id, title=v.document.title, reason=body.note)
    s.flush()
    return version(version_id, user, s)


@router.post("/documents/{document_id}/archive")
def archive(document_id: uuid.UUID, body: Rejection, user: User, s: Db) -> dict:
    """Stops using a document. Its history stays available for older analyses."""
    user.need("knowledge.approve")
    d = s.get(m.KnowledgeDocument, document_id)
    if d is None or d.archived_at:
        raise not_found("This document")
    d.archived_at = now()
    log(s, user, "knowledge.archived", "knowledge_document", d.id, title=d.title, reason=body.note)
    return {"id": str(d.id), "archived_at": iso(d.archived_at)}


@router.get("/search")
def search(user: User, s: Db, q: Annotated[str, Query(min_length=2, max_length=200)], category: Category | None = None, limit: Annotated[int, Query(ge=1, le=30)] = 10) -> dict:
    """Searches approved documents only, with the exact place each answer comes from."""
    user.need("knowledge.view")
    base = verification.load(s)
    hits = base.index.search(q, limit, category, dense=False)
    return {"query": q, "items": [{"title": h.entry.title, "category": h.entry.category, "heading": h.entry.heading, "location": h.entry.location, "text": h.entry.text, "is_sample": h.entry.is_sample, "version_id": str(h.entry.version_id), "score": h.score} for h in hits], "searched_documents": len(base.versions)}


@router.get("/products")
def products(user: User, s: Db, q: Annotated[str | None, Query(max_length=100)] = None, offset: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=100)] = 50) -> dict:
    """The approved catalogue."""
    user.need("knowledge.view")
    base = select(m.Product, m.KnowledgeDocument).join(m.KnowledgeVersion, m.KnowledgeVersion.id == m.Product.version_id).join(m.KnowledgeDocument, m.KnowledgeDocument.id == m.KnowledgeVersion.document_id).where(m.KnowledgeVersion.status == "approved", m.KnowledgeDocument.archived_at.is_(None))
    if q and q.strip():
        stones = g.keys("gemstone", q)
        base = base.where(or_(m.Product.name.ilike(f"%{q.strip()}%"), m.Product.sku.ilike(f"%{q.strip()}%"), m.Product.gemstone.in_(stones)))
    total = s.scalar(select(func.count()).select_from(base.subquery()))
    rows = s.execute(base.order_by(m.Product.name).offset(offset).limit(limit)).unique().all()
    return page([{"sku": p.sku, "name": p.name, "gemstone": g.label("gemstone", p.gemstone) if p.gemstone else None, "price_inr": p.price_inr, "price_unit": p.price_unit, "availability": p.availability, "url": p.url, "attributes": p.attributes, "source": d.title, "is_sample": d.is_sample} for p, d in rows], total, offset, limit)

