"""Connects the processing services with the database. Each function is one step the worker carries out.

Slow work happens between two short transactions, so no database lock is held while a model runs.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from collections import Counter
from collections.abc import Callable
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .. import models as m
from ..core import audit, storage
from ..core.config import get_settings
from ..core.db import session_scope
from ..core.security import now
from ..domain import rubrics, scoring
from . import consultation, llm, prompts, speakers, verification
from .extraction import Extraction, ExtractionError, divide_long
from .prompts import Line

log = logging.getLogger("astro.pipeline")
Progress = Callable[[int, str], None]


# ---------------------------------------------------------------- notifications

def notify(s: Session, users, kind: str, title: str, body: str, conversation_id=None) -> None:
    for user_id in dict.fromkeys(u for u in users if u):
        s.add(m.Notification(user_id=user_id, kind=kind, title=title[:200], body=body, conversation_id=conversation_id))


def holders(s: Session, permission: str) -> list[uuid.UUID]:
    """Active users whose role includes a permission."""
    return list(s.scalars(select(m.User.id).join(m.RolePermission, m.RolePermission.role_id == m.User.role_id).where(m.RolePermission.permission_id == permission, m.User.is_active)))


# ---------------------------------------------------------------- reading the material

def known_staff(s: Session, demo: bool = False) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in s.scalars(select(m.Staff).where(m.Staff.is_active, m.Staff.is_demo == demo)):
        for name in (p.display_name, *(p.aliases or [])):
            if name and len(name) >= 3:
                out[name.lower()] = str(p.id)
    return out


def save_extraction(s: Session, conversation: m.Conversation, found: Extraction, media: list[m.Media]) -> None:
    """Replaces the extracted messages. The uploaded file itself is never changed."""
    divide_long(found, get_settings().max_messages)
    s.execute(delete(m.Utterance).where(m.Utterance.conversation_id == conversation.id))
    guesses = speakers.suggest(found.items, known_staff(s, conversation.is_demo))
    placed = any(i.role in ("team", "customer") for i in found.items)
    for n, i in enumerate(found.items, 1):
        guess = guesses.get(i.speaker or "")
        role, sure, flags = i.role, i.speaker_confidence, list(i.flags)
        if role == "unknown" and guess and guess["role"] != "unknown" and not placed:
            role, sure = guess["role"], round(min(sure if sure is not None else 1.0, guess["confidence"]), 2)
        s.add(m.Utterance(
            conversation_id=conversation.id, media_id=media[i.media_index].id if i.media_index is not None and i.media_index < len(media) else (media[0].id if len(media) == 1 else None), seq=n * 10, ref=f"M{n}", role=role,
            speaker=(i.speaker or "")[:120] or None, speaker_confidence=sure, text=i.text, original_text=i.text, confidence=i.confidence, sent_at=i.sent_at, time_text=(i.time_text or "")[:40] or None, start_ms=i.start_ms, end_ms=i.end_ms, flags=flags, meta=i.meta,
        ))
    conversation.input_quality = {**found.quality, "speaker_suggestions": guesses}
    conversation.options = {k: v for k, v in (conversation.options or {}).items() if k != "speakers_confirmed"}  # these messages are new, so nobody has confirmed them yet
    conversation.status = "needs_review"
    if not conversation.occurred_at:
        conversation.occurred_at = next((i.sent_at for i in found.items if i.sent_at), None)
    team = next((n for n, x in guesses.items() if x["role"] == "team" and not speakers.placeholder(n)), None)
    if team and conversation.staff_attribution != "confirmed":
        conversation.staff_label = conversation.staff_label or team[:120]
        if guesses[team].get("staff_id") and not conversation.staff_id:
            conversation.staff_id, conversation.staff_attribution = uuid.UUID(guesses[team]["staff_id"]), "suggested"
    if not conversation.customer_label:
        customer = next((n for n, x in guesses.items() if x["role"] == "customer"), None) or found.quality.get("chat_title")
        conversation.customer_label = customer[:120] if customer and not speakers.placeholder(customer) else None


def extract_whatsapp(conversation_id: uuid.UUID, progress: Progress) -> dict:
    from . import whatsapp_export
    from . import whatsapp_screenshot as shots
    from .ocr import decode_image, engine

    settings = get_settings()
    with session_scope() as s:
        conversation = s.get(m.Conversation, conversation_id)
        media = list(s.scalars(select(m.Media).where(m.Media.conversation_id == conversation_id).order_by(m.Media.position)))
        owner = (conversation.options or {}).get("phone_owner", "unknown")
    if len(media) == 1 and media[0].kind == "text":
        progress(20, "Reading the exported chat")
        data = storage.read_all(media[0].storage_key, media[0].size)
        attached: list[str] = []
        if data[:4] == b"PK\x03\x04":
            data, attached = whatsapp_export.text_from_zip(data)
        found = whatsapp_export.parse(data, settings.max_messages)
        if attached:
            found.quality["attachments_in_zip"] = attached[:50]
    else:
        pages = []
        images = [(n, image) for n, x in enumerate(media) for image in _images(x)]
        if len(images) > settings.max_images_per_upload:
            raise ExtractionError("too_many_images", f"This upload has {len(images)} pages; the limit is {settings.max_images_per_upload}.")
        for i, (n, data) in enumerate(images):
            progress(5 + 85 * i // len(images), f"Reading screenshot {i + 1} of {len(images)}")
            image = decode_image(data) if isinstance(data, bytes) else data
            pages.append(shots.read_page(image, engine.read(image), n))
        found = shots.combine(pages, owner)
    progress(95, "Saving messages")
    with session_scope() as s:
        conversation = s.get(m.Conversation, conversation_id)
        save_extraction(s, conversation, found, media)
        notify(s, [conversation.created_by], "review_needed", "Chat ready to check", f"“{conversation.title}” was read. Check the messages and who sent them, then start the analysis.", conversation_id)
        audit.record(s, "conversation.extracted", entity_type="conversation", entity_id=conversation_id, messages=len(found.items), source=found.quality.get("source"))
    return {"messages": len(found.items)}


def _images(media: m.Media):
    """The pictures in one uploaded file. PDF pages are turned into pictures so they go through the same reader."""
    data = storage.read_all(media.storage_key, media.size)
    if media.kind != "pdf":
        yield data
        return
    import pypdfium2 as pdfium

    from .ocr import page_scale

    try:
        pdf = pdfium.PdfDocument(data)
    except Exception as exc:
        raise ExtractionError("bad_pdf", "This PDF could not be opened. It may be damaged or password-protected.") from exc
    try:
        for number in range(min(len(pdf), get_settings().max_images_per_upload + 1)):
            page = pdf[number]
            wanted = min(4.0, 1100 / max(1.0, page.get_width()))  # about as wide as a phone's screenshot
            yield page.render(scale=page_scale(page, wanted, 12_000)).to_numpy()[:, :, :3].copy()
    finally:
        pdf.close()


def transcribe(conversation_id: uuid.UUID, progress: Progress) -> dict:
    from . import audio, isolated

    settings = get_settings()
    with session_scope() as s:
        conversation = s.get(m.Conversation, conversation_id)
        options = conversation.options or {}
        media = s.scalar(select(m.Media).where(m.Media.conversation_id == conversation_id, m.Media.kind.in_(("audio", "video"))).order_by(m.Media.position))
    if media is None:
        raise ExtractionError("no_recording", "The recording is no longer available.")
    progress(2, "Opening the recording")
    with storage.decrypted_file(media.storage_key, media.size, Path(media.original_name).suffix) as source:
        recording = audio.open_recording(source, max_seconds=settings.max_recording_minutes * 60, temp_dir=settings.temp_dir, progress=lambda share: progress(2 + int(3 * share), "Extracting the audio"))
    with recording:
        found, details = isolated.run("app.services.speech:transcribe", recording, model=options.get("speech_model"), speakers=options.get("speakers"), progress=progress)
    with session_scope() as s:
        conversation = s.get(m.Conversation, conversation_id)
        stored = s.get(m.Media, media.id)
        stored.duration_ms = details["duration_ms"]
        save_extraction(s, conversation, found, [stored])
        s.execute(delete(m.Transcript).where(m.Transcript.conversation_id == conversation_id))
        s.add(m.Transcript(conversation_id=conversation_id, source="speech_recognition", language=details["language"], duration_ms=details["duration_ms"], asr_model=details["asr_label"][:80], diarization=details["diarization"][:80],
                           audio_quality=recording.quality, timings={**details["timings"], "real_time_factor": details["real_time_factor"]}))
        notify(s, [conversation.created_by], "review_needed", "Transcript ready to check", f"“{conversation.title}” was transcribed. Check unclear passages and speakers, then start the analysis.", conversation_id)
        audit.record(s, "conversation.transcribed", entity_type="conversation", entity_id=conversation_id, passages=len(found.items), model=details["asr_model"], seconds=details["duration_ms"] // 1000)
    return {"messages": len(found.items), **details["timings"]}


def import_transcript(conversation_id: uuid.UUID, progress: Progress) -> dict:
    from . import transcript_files

    with session_scope() as s:
        media = s.scalar(select(m.Media).where(m.Media.conversation_id == conversation_id, m.Media.kind == "transcript").order_by(m.Media.position))
    progress(20, "Reading the transcript")
    found = transcript_files.parse(storage.read_all(media.storage_key, media.size), Path(media.original_name).suffix.lower(), get_settings().max_messages)
    with session_scope() as s:
        conversation = s.get(m.Conversation, conversation_id)
        save_extraction(s, conversation, found, [s.get(m.Media, media.id)])
        ends = [i.end_ms or i.start_ms for i in found.items if i.end_ms or i.start_ms]
        s.execute(delete(m.Transcript).where(m.Transcript.conversation_id == conversation_id))
        s.add(m.Transcript(conversation_id=conversation_id, source="provided", duration_ms=max(ends) if ends else None))
        notify(s, [conversation.created_by], "review_needed", "Transcript ready to check", f"“{conversation.title}” was read. Confirm the speakers, then start the analysis.", conversation_id)
        audit.record(s, "conversation.transcript_imported", entity_type="conversation", entity_id=conversation_id, passages=len(found.items))
    return {"messages": len(found.items)}


# ---------------------------------------------------------------- analysis

def lines_from(rows: list[m.Utterance]) -> list[Line]:
    return [Line(u.ref, u.role, u.text, u.confidence, u.speaker_confidence, u.sent_at, u.start_ms, u.end_ms, list(u.flags or [])) for u in rows if "removed" not in (u.flags or [])]


def utterances(s: Session, conversation_id: uuid.UUID) -> list[m.Utterance]:
    return list(s.scalars(select(m.Utterance).where(m.Utterance.conversation_id == conversation_id).order_by(m.Utterance.seq)))


@lru_cache
def _manifest() -> dict[str, dict]:
    path = get_settings().models_dir / "manifest.json"
    return {x["id"]: x for x in json.loads(path.read_text(encoding="utf-8"))["models"]} if path.is_file() else {}


def model_version(s: Session) -> m.ModelVersion:
    settings = get_settings()
    name = llm.standard()
    entry = _manifest().get(name, {})
    fingerprint = (entry.get("files") or [{}])[0].get("sha256", "unknown")[:32]
    row = s.scalar(select(m.ModelVersion).where(m.ModelVersion.model_key == name, m.ModelVersion.fingerprint == fingerprint))
    if row is None:
        row = m.ModelVersion(kind="language", model_key=name, fingerprint=fingerprint, details={"file": llm.file_of(name), "license": entry.get("license"), "base_model": entry.get("base_model"), "server": bool(settings.llm_url)})
        s.add(row)
        s.flush()
    return row


def analyse(conversation_id: uuid.UUID, progress: Progress, user_id: uuid.UUID | None = None) -> dict:
    from .analysis import analyse as run

    with session_scope() as s:
        conversation = s.get(m.Conversation, conversation_id)
        lines = lines_from(utterances(s, conversation_id))
        key = rubrics.rubric_key(conversation.channel, conversation.type)
        rubric = s.scalar(select(m.RubricVersion).where(m.RubricVersion.rubric_key == key, m.RubricVersion.status == "active"))
        if rubric is None:
            raise ExtractionError("no_rubric", "No active scoring rubric was found for this kind of conversation.")
        base = verification.load(s)
        kind, quality = conversation.type, dict(conversation.input_quality or {})
    draft = run(lines, kind, rubric.definition, base, quality=quality, progress=progress, use_model=get_settings().language_model)
    progress(97, "Saving the report")
    with session_scope() as s:
        conversation = s.get(m.Conversation, conversation_id)
        result = save_analysis(s, conversation, draft, rubric, base, user_id)
        return {"analysis_id": str(result.id), "score": result.overall_score}


def save_analysis(s: Session, conversation: m.Conversation, draft, rubric: m.RubricVersion, base, user_id: uuid.UUID | None) -> m.Analysis:
    rows = {u.ref: u for u in utterances(s, conversation.id)}
    before = s.scalar(select(m.Analysis).where(m.Analysis.conversation_id == conversation.id, m.Analysis.is_current))
    if before:
        before.is_current = False
        s.flush()
    revision = (s.scalar(select(func.max(m.Analysis.revision)).where(m.Analysis.conversation_id == conversation.id)) or 0) + 1
    analysis = m.Analysis(
        conversation_id=conversation.id, revision=revision, rubric_version_id=rubric.id, model_version_id=None if draft.rules_only else model_version(s).id, prompt_version=prompts.PROMPT_VERSION, overall_score=draft.overall.score, evidence_coverage=draft.overall.coverage,
        confidence=draft.confidence, needs_attention=bool(draft.attention), attention_reasons=draft.attention, facts={**draft.facts, "score_note": draft.overall.note}, limits=draft.limits, timings={**draft.timings, "knowledge": base.versions}, created_by=user_id,
    )
    s.add(analysis)
    s.flush()

    def cite(owner: str, owner_id: uuid.UUID, refs) -> None:
        for ref in list(dict.fromkeys(refs))[:8]:
            if u := rows.get(ref):
                s.add(m.Evidence(analysis_id=analysis.id, owner_type=owner, owner_id=owner_id, utterance_id=u.id, ref=ref, quote=u.text[:400]))

    for n, p in enumerate(draft.parameters):
        score = m.Score(id=uuid.uuid4(), analysis_id=analysis.id, position=n, parameter_key=p.key, name=p.name, weight=p.weight, status=p.status, score=p.score, ai_score=p.score, confidence=p.confidence, explanation=p.explanation, improvement=p.improvement,
                        criteria=[{"key": c.key, "text": c.text, "verdict": c.verdict, "refs": c.refs, "why": c.why, "source": c.source, "weight": c.weight, "confidence": c.confidence, "improve": c.improve if c.verdict in ("no", "partly") else None} for c in p.criteria])
        s.add(score)
        cite("score", score.id, [r for c in p.criteria for r in c.refs])
    for n, q in enumerate(draft.questions):
        s.add(m.Question(analysis_id=analysis.id, position=n, ref=q.ref, text=q.text, topic=q.topic[:32], status=q.status, answer_ref=q.answer_ref, note=q.note))
    decided = _decisions(s, before)
    for n, c in enumerate(draft.claims):
        claim = m.Claim(id=uuid.uuid4(), analysis_id=analysis.id, conversation_id=conversation.id, position=n, ref=c.draft.ref, statement=c.draft.statement[:600], subject=c.draft.subject, topic=(c.draft.attribute or c.draft.topic)[:32], stated_value=(c.draft.stated or "")[:200] or None,
                        status=c.status, explanation=c.explanation)
        if kept := decided.get(("claim", claim.ref, claim.topic, claim.statement)):
            claim.expert_decision, claim.expert_reason, claim.decided_by, claim.decided_at = kept.expert_decision, kept.expert_reason, kept.decided_by, kept.decided_at
        s.add(claim)
        s.flush()
        source = c.source
        s.add(m.Verification(claim_id=claim.id, method=c.method, outcome=c.status, knowledge_version_id=source.version_id if source else None, source_title=source.title[:200] if source else None, source_excerpt=source.source_text if source else None,
                             detail={"confidence": c.confidence, "location": source.location if source else None, "sample": source.is_sample if source else None}))
        cite("claim", claim.id, [c.draft.ref, *c.draft.also])
    findings = []
    for f in draft.findings:
        row = m.Finding(id=uuid.uuid4(), analysis_id=analysis.id, conversation_id=conversation.id, category=f.category, kind=f.kind, severity=severity(s, f.kind, f.severity), title=f.title[:200], explanation=f.explanation)
        if kept := decided.get(("finding", f.kind, f.refs[0] if f.refs else None)):
            row.status, row.resolution_reason, row.resolved_by, row.resolved_at = kept.status, kept.resolution_reason, kept.resolved_by, kept.resolved_at
        s.add(row)
        findings.append(row)
        cite("finding", row.id, f.refs)
    _replace_follow_ups(s, conversation, analysis, draft, cite)
    if draft.customer_report is not None:
        new_customer_report(s, conversation, analysis, draft.customer_report, [])
    conversation.status = "analysed"
    s.flush()
    _announce(s, conversation, analysis, findings)
    audit.record(s, "conversation.analysed", entity_type="conversation", entity_id=conversation.id, revision=revision, score=draft.overall.score, coverage=draft.overall.coverage, rubric=f"{rubric.rubric_key} v{rubric.version}", prompts=prompts.PROMPT_VERSION)
    return analysis


def _decisions(s: Session, before: m.Analysis | None) -> dict[tuple, object]:
    """What people already decided about the previous run, so running the analysis again does not undo their work."""
    if before is None:
        return {}
    out: dict[tuple, object] = {("claim", c.ref, c.topic, c.statement): c for c in s.scalars(select(m.Claim).where(m.Claim.analysis_id == before.id, m.Claim.expert_decision.is_not(None)))}
    first = dict(s.execute(select(m.Evidence.owner_id, func.min(m.Evidence.ref)).where(m.Evidence.analysis_id == before.id, m.Evidence.owner_type == "finding").group_by(m.Evidence.owner_id)).all())
    for f in s.scalars(select(m.Finding).where(m.Finding.analysis_id == before.id, m.Finding.status != "open")):
        out[("finding", f.kind, first.get(f.id))] = f
    return out


def severity(s: Session, kind: str, default: str) -> str:
    """Severities can be changed in settings; the built-in value applies otherwise."""
    row = s.get(m.SystemSetting, "risk_severity")
    chosen = (row.value or {}).get(kind) if row else None
    return chosen if chosen in ("low", "medium", "high") else default


def _replace_follow_ups(s: Session, conversation: m.Conversation, analysis: m.Analysis, draft, cite) -> None:
    """New suggestions replace untouched old ones. Actions someone started, finished or wrote themselves stay."""
    s.execute(delete(m.FollowUp).where(m.FollowUp.conversation_id == conversation.id, m.FollowUp.source == "ai", m.FollowUp.status == "open", m.FollowUp.assigned_to.is_(None), m.FollowUp.note.is_(None)))
    kept = {(f.kind, f.title) for f in s.scalars(select(m.FollowUp).where(m.FollowUp.conversation_id == conversation.id))}
    for f in draft.follow_ups:
        if (f.kind, f.title[:200]) in kept:
            continue
        row = m.FollowUp(id=uuid.uuid4(), conversation_id=conversation.id, analysis_id=analysis.id, kind=f.kind, title=f.title[:200], detail=f.detail, priority=f.priority, due_at=now() + timedelta(hours=f.due_hours) if f.due_hours else None)
        s.add(row)
        cite("follow_up", row.id, f.refs)


def new_customer_report(s: Session, conversation: m.Conversation, analysis: m.Analysis, content: dict, checks: list) -> m.CustomerReport:
    revision = (s.scalar(select(func.max(m.CustomerReport.revision)).where(m.CustomerReport.conversation_id == conversation.id)) or 0) + 1
    content = {**content, "customer_name": speakers.real_name(conversation.customer_label) or "", "astrologer_name": conversation.staff.display_name if conversation.staff else speakers.real_name(conversation.staff_label) or "", "note": ""}
    report = m.CustomerReport(conversation_id=conversation.id, analysis_id=analysis.id, revision=revision, content=content, ai_content=content, checks=checks)
    s.add(report)
    s.flush()
    report.checks = report_checks(s, report)
    return report


def report_checks(s: Session, report: m.CustomerReport) -> list[dict]:
    lines = lines_from(utterances(s, report.conversation_id))
    claims = [{"status": c.status, "subject": c.subject, "ref": c.ref, "explanation": c.explanation} for c in s.scalars(select(m.Claim).where(m.Claim.analysis_id == report.analysis_id))] if report.analysis_id else []
    analysis = s.get(m.Analysis, report.analysis_id) if report.analysis_id else None
    found = consultation.review_checks(report.content, lines, claims, analysis.facts.get("remedies") if analysis else None,
                                       recognised=s.scalar(select(m.Transcript.source).where(m.Transcript.conversation_id == report.conversation_id)) == "speech_recognition")
    return [{"id": hashlib.sha256(f"{c['code']}|{c['place']}|{c['message']}".encode()).hexdigest()[:12], **c} for c in found]


def content_hash(content: dict) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _announce(s: Session, conversation: m.Conversation, analysis: m.Analysis, findings: list[m.Finding]) -> None:
    score = "No overall score." if analysis.overall_score is None else f"Score {analysis.overall_score:g} out of 100."
    viewers = [u for u in [conversation.created_by] if u]
    notify(s, viewers, "analysis_ready", "Analysis ready", f"“{conversation.title}”. {score}" if _may_see_scores(s, conversation.created_by) else f"“{conversation.title}” has been analysed.", conversation.id)
    urgent = [f for f in findings if f.severity == "high" and f.status == "open" and f.category == "risk"]
    if urgent:
        names = Counter(f.title for f in urgent)
        notify(s, [u for u in holders(s, "analysis.review") if u not in viewers], "high_risk", "Conversation needs attention", f"“{conversation.title}”: " + "; ".join(names), conversation.id)
    if s.scalar(select(func.count()).select_from(m.Claim).where(m.Claim.analysis_id == analysis.id, m.Claim.status == "requires_expert_review", m.Claim.expert_decision.is_(None))):
        notify(s, [u for u in holders(s, "claims.expert_review") if u not in viewers], "expert_review", "Statements need expert review", f"“{conversation.title}” has statements no approved reference covers.", conversation.id)


def _may_see_scores(s: Session, user_id: uuid.UUID | None) -> bool:
    user = s.get(m.User, user_id) if user_id else None
    return bool(user and s.get(m.RolePermission, (user.role_id, "internal_reports.view")))


def rescore(s: Session, analysis: m.Analysis) -> None:
    """Recalculates the overall score from the stored parameter scores, using the rubric version of that analysis."""
    rubric = s.get(m.RubricVersion, analysis.rubric_version_id).definition
    rows = list(s.scalars(select(m.Score).where(m.Score.analysis_id == analysis.id).order_by(m.Score.position)))
    overall = scoring.score_overall([scoring.ParameterResult(r.parameter_key, r.name, r.weight, r.status, r.score, None, 0.0, r.confidence, r.explanation, r.improvement, []) for r in rows], rubric, analysis.facts.get("readable_share", 1.0))
    analysis.overall_score, analysis.evidence_coverage = overall.score, overall.coverage
    analysis.facts = {**analysis.facts, "score_note": overall.note}
    reasons = [r for r in analysis.attention_reasons if r != "Low quality score"] + (["Low quality score"] if overall.score is not None and overall.score < 60 else [])
    analysis.attention_reasons, analysis.needs_attention = reasons, bool(reasons)


# ---------------------------------------------------------------- knowledge

def ingest_knowledge(version_id: uuid.UUID, progress: Progress) -> dict:
    from . import ingest
    from .ocr import engine
    from .retrieval import embedder

    with session_scope() as s:
        version = s.get(m.KnowledgeVersion, version_id)
        key, size, suffix = version.storage_key, version.size, Path(version.file_name).suffix.lower()
    progress(10, "Reading the document")
    found = ingest.ingest(storage.read_all(key, size), suffix, ocr=engine.text)
    engine.release()
    progress(50, "Preparing search")
    vectors: list = [None] * len(found.passages)
    if embedder.available and found.passages:
        for start in range(0, len(found.passages), 16):
            part = found.passages[start:start + 16]
            vectors[start:start + 16] = [v.tobytes() for v in embedder.encode([p.text for p in part], "passage")]
            progress(50 + 45 * start // len(found.passages), "Preparing search")
    embedder.release()
    with session_scope() as s:
        version = s.get(m.KnowledgeVersion, version_id)
        for table in (m.KnowledgeChunk, m.Product, m.ApprovedFact):
            s.execute(delete(table).where(table.version_id == version_id))
        s.add_all(m.KnowledgeChunk(version_id=version_id, seq=n, heading=(p.heading or "")[:300] or None, location=(p.location or "")[:80] or None, text=p.text, embedding=v) for n, (p, v) in enumerate(zip(found.passages, vectors, strict=True)))
        s.add_all(m.Product(version_id=version_id, sku=p.sku[:60], name=p.name[:200], gemstone=p.gemstone, price_inr=p.price_inr, price_unit=(p.price_unit or "")[:24] or None, availability=(p.availability or "")[:40] or None, url=(p.url or "")[:500] or None, attributes=p.attributes) for p in found.products)
        s.add_all(m.ApprovedFact(version_id=version_id, subject=f.subject, attribute=f.attribute, values=f.values, source_text=f.source_text, location=(f.location or "")[:80] or None) for f in found.facts)
        version.issues, version.status = found.issues, "in_review"
        version.stats = {"passages": len(found.passages), "products": len(found.products), "facts": len(found.facts), "errors": sum(i["severity"] == "error" for i in found.issues), "warnings": sum(i["severity"] == "warning" for i in found.issues)}
        notify(s, [u for u in holders(s, "knowledge.approve")], "knowledge_review", "Knowledge document to review", f"“{version.document.title}” (version {version.version}) is ready for review. It is not used until approved.")
        audit.record(s, "knowledge.extracted", entity_type="knowledge_version", entity_id=version_id, **version.stats)
        return version.stats


# ---------------------------------------------------------------- upkeep

def delete_conversation(s: Session, conversation: m.Conversation) -> int:
    """Removes the rows and returns how many files belonged to them. Files are erased after the transaction succeeds."""
    files = list(s.scalars(select(m.Media).where(m.Media.conversation_id == conversation.id)))
    keys = [f.storage_key for f in files]
    s.execute(update(m.MeetSession).where(m.MeetSession.conversation_id == conversation.id).values(conversation_id=None, status="deleted"))
    s.delete(conversation)
    s.info.setdefault("erase", []).extend(keys)
    return len(keys)


def erase_files(s: Session) -> None:
    for key in s.info.pop("erase", []):
        try:
            storage.delete(key)
        except (OSError, storage.StorageError):
            log.exception("a stored file could not be deleted")


def apply_retention() -> dict:
    """Deletes conversations whose retention date has passed, old sessions and old read notifications."""
    with session_scope() as s:
        expired = list(s.scalars(select(m.Conversation).where(m.Conversation.retain_until < now()).limit(200)))
        for c in expired:
            audit.record(s, "conversation.expired", entity_type="conversation", entity_id=c.id, channel=c.channel)
            delete_conversation(s, c)
        s.execute(delete(m.RefreshToken).where(m.RefreshToken.expires_at < now() - timedelta(days=30)))
        s.execute(delete(m.Notification).where(m.Notification.read_at < now() - timedelta(days=60)))
        s.flush()
        s.commit()
        erase_files(s)
    return {"deleted": len(expired)}


# ---------------------------------------------------------------- Google Meet

def import_meet(conversation_id: uuid.UUID, payload: dict, progress: Progress) -> dict:
    """Fetches a finished meeting, then continues like an uploaded recording or transcript."""
    from . import files, google_meet, reports

    settings, record = get_settings(), payload["conference_record"]
    with google_meet.client() as client:
        progress(3, "Connecting to Google")
        with session_scope() as s:
            meet = google_meet.Meet(s, client)
        began = meet.started(record)
        with session_scope() as s:
            c = s.get(m.Conversation, conversation_id)
            c.occurred_at = began  # figures count the day of the meeting, not the day of the import
            if not payload.get("named", True):
                c.title = reports.default_title(c.type, c.channel, began)
                s.execute(update(m.MeetSession).where(m.MeetSession.conversation_id == conversation_id).values(title=c.title))
        if payload["use"] == "transcript":
            found = meet.transcript(record, settings.max_messages)
            with session_scope() as s:
                c = s.get(m.Conversation, conversation_id)
                save_extraction(s, c, found, [])
                s.add(m.Transcript(conversation_id=conversation_id, source="provided", duration_ms=max(i.end_ms for i in found.items)))
                _meet_done(s, conversation_id)
                notify(s, [c.created_by], "review_needed", "Transcript ready to check", f"“{c.title}” was imported from Google Meet. Confirm the speakers, then start the analysis.", conversation_id)
                audit.record(s, "meet.imported", entity_type="conversation", entity_id=conversation_id, use="transcript", passages=len(found.items))
            return {"messages": len(found.items)}
        name, size, content = meet.recording(record)
        limit = settings.max_recording_mb * 1024 * 1024
        if size > limit:
            raise ExtractionError("file_too_large", f"This recording is larger than {settings.max_recording_mb} MB.")

        def watched():
            done = 0
            for chunk in content:
                done += len(chunk)
                progress(5 + int(15 * done / max(size, done)), "Downloading the recording")
                yield chunk

        saved = storage.save(watched(), limit)
    kind = files.sniff(b"".join(storage.read_range(saved.key, saved.size, 0, min(8191, saved.size - 1))), name)
    if kind is None or kind.kind not in ("audio", "video"):
        storage.delete(saved.key)
        raise ExtractionError("unsupported_file", "Google returned a file that is not a recording.")
    with session_scope() as s:
        s.add(m.Media(conversation_id=conversation_id, kind=kind.kind, original_name=files.clean_name(name), mime=kind.mime, size=saved.size, sha256=saved.sha256, storage_key=saved.key, position=0))
        _meet_done(s, conversation_id)
        audit.record(s, "meet.imported", entity_type="conversation", entity_id=conversation_id, use="recording", size=saved.size)
    return transcribe(conversation_id, lambda percent, stage: progress(20 + percent * 8 // 10, stage))


def _meet_done(s: Session, conversation_id: uuid.UUID) -> None:
    s.execute(update(m.MeetSession).where(m.MeetSession.conversation_id == conversation_id).values(status="imported"))
