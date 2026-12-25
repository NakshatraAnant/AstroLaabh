"""Puts an analysis into the shapes people read: the report card, the internal management report and shareable text.

Nothing is written or judged here. Every line comes from stored results and keeps its message references.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..core.clock import india
from ..core.security import now
from ..domain import glossary as g
from ..domain import rubrics
from ..domain.wording import many

VERDICTS = {"yes": "Shown", "partly": "Partly shown", "no": "Not shown", "not_observable": "Not observable", "unverifiable": "Could not be checked"}
STATUS = {"assessed": "Assessed", "insufficient_context": "Insufficient context", "not_observable": "Not observable", "requires_verification": "Requires verification"}
CLAIMS = {"verified": "Verified against approved source", "supported": "Supported by available evidence", "contradicted": "Contradicted by available source", "requires_expert_review": "Requires expert review",
          "not_verifiable": "Not verifiable", "insufficient_context": "Insufficient context"}
TYPES = {"sales": "Sales", "support": "Support", "consultation": "Consultation"}
CHANNELS = {"whatsapp_screenshot": "WhatsApp screenshots", "whatsapp_export": "WhatsApp chat export", "recording": "Uploaded recording", "meet_recording": "Google Meet recording", "meet_transcript": "Google Meet transcript"}


def default_title(kind: str, channel: str, when: datetime | None = None) -> str:
    """For conversations that nobody gave a title."""
    return f"{TYPES[kind]} – {CHANNELS[channel]}, {india(when or now()).strftime('%d %b %Y')}"


def clock(ms: int | None) -> str | None:
    if ms is None:
        return None
    seconds = ms // 1000
    hours, rest = divmod(seconds, 3600)
    return f"{hours}:{rest // 60:02}:{rest % 60:02}" if hours else f"{rest // 60}:{rest % 60:02}"


def quoted(e: m.Evidence, u: m.Utterance | None) -> dict:
    """The message a result points to, as it was when it was judged. "changed_since" says that somebody corrected or removed it afterwards."""
    cut = bool(u and len(e.quote) == 400 and len(u.text) > 400)  # only the beginning of a very long message is kept
    return {"ref": e.ref, "quote": e.quote.rsplit(" ", 1)[0] + "…" if cut else e.quote, "role": u.role if u else None, "time": clock(u.start_ms) if u else None, "start_ms": u.start_ms if u else None, "sent_at": u.sent_at.isoformat() if u and u.sent_at else None,
            "changed_since": bool(u and (u.text[:400] != e.quote or "removed" in (u.flags or [])))}


def card(s: Session, conversation: m.Conversation, analysis: m.Analysis) -> dict:
    """Everything the app shows about one analysis."""
    rubric = s.get(m.RubricVersion, analysis.rubric_version_id)
    model = s.get(m.ModelVersion, analysis.model_version_id) if analysis.model_version_id else None
    rows = {u.ref: u for u in s.scalars(select(m.Utterance).where(m.Utterance.conversation_id == conversation.id))}
    evidence: dict[tuple[str, object], list[dict]] = defaultdict(list)
    for e in s.scalars(select(m.Evidence).where(m.Evidence.analysis_id == analysis.id)):
        evidence[(e.owner_type, e.owner_id)].append(quoted(e, rows.get(e.ref)))
    order = {r: i for i, r in enumerate(sorted(rows, key=lambda r: rows[r].seq))}
    for found in evidence.values():
        found.sort(key=lambda x: order.get(x["ref"], 0))
    why = {f.target_id: f.reason for f in s.scalars(select(m.ReviewerFeedback).where(m.ReviewerFeedback.analysis_id == analysis.id, m.ReviewerFeedback.target_type == "score").order_by(m.ReviewerFeedback.created_at))}  # the latest reason
    scores = [{
        "id": str(x.id), "key": x.parameter_key, "name": x.name, "weight": x.weight, "status": x.status, "status_label": STATUS[x.status], "score": x.score, "score_label": rubric.definition["scale"].get(str(x.score)) if x.score else None,
        "ai_score": x.ai_score, "corrected": x.score != x.ai_score, "correction_reason": why.get(x.id) if x.score != x.ai_score else None, "confidence": x.confidence, "explanation": x.explanation, "improvement": x.improvement, "behaviours": [{**c, "verdict_label": VERDICTS[c["verdict"]]} for c in x.criteria], "evidence": evidence[("score", x.id)],
    } for x in s.scalars(select(m.Score).where(m.Score.analysis_id == analysis.id).order_by(m.Score.position))]
    questions = [{"id": str(q.id), "ref": q.ref, "text": q.text, "topic": q.topic, "status": q.status, "answer_ref": q.answer_ref, "note": q.note, "time": clock(rows[q.ref].start_ms) if q.ref in rows else None}
                 for q in s.scalars(select(m.Question).where(m.Question.analysis_id == analysis.id).order_by(m.Question.position))]
    checks = {v.claim_id: v for v in s.scalars(select(m.Verification).join(m.Claim, m.Claim.id == m.Verification.claim_id).where(m.Claim.analysis_id == analysis.id))}
    claims = [claim_view(c, checks.get(c.id), evidence[("claim", c.id)]) for c in s.scalars(select(m.Claim).where(m.Claim.analysis_id == analysis.id).order_by(m.Claim.position))]
    findings = [finding_view(f, evidence[("finding", f.id)]) for f in s.scalars(select(m.Finding).where(m.Finding.analysis_id == analysis.id).order_by(m.Finding.category.desc(), m.Finding.created_at))]
    rank = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: (f["category"] != "risk", rank[f["severity"]]))
    open_work = s.scalars(select(m.FollowUp).where(m.FollowUp.conversation_id == conversation.id).order_by(m.FollowUp.created_at)).all()
    names = full_names(s, [f.assigned_to for f in open_work])
    follow_ups = [follow_up_view(f, names, evidence[("follow_up", f.id)]) for f in open_work]
    follow_ups.sort(key=lambda f: (f["status"] in ("done", "dismissed"), rank[f["priority"]]))
    behaviours = [(x, b) for x in scores for b in x["behaviours"]]
    return {
        "id": str(analysis.id), "conversation_id": str(conversation.id), "revision": analysis.revision, "is_current": analysis.is_current, "created_at": analysis.created_at.isoformat(), "overall_score": analysis.overall_score,
        "evidence_coverage": analysis.evidence_coverage, "confidence": analysis.confidence, "score_note": analysis.facts.get("score_note"), "needs_attention": analysis.needs_attention, "attention_reasons": analysis.attention_reasons,
        "facts": {k: v for k, v in analysis.facts.items() if k != "score_note"}, "limits": analysis.limits, "scores": scores, "questions": questions, "claims": claims, "findings": findings, "follow_ups": follow_ups,
        "strengths": [{"text": b["yes_text"] if "yes_text" in b else b["text"], "parameter": x["name"], "refs": b["refs"]} for x, b in behaviours if b["verdict"] == "yes" and (x["score"] or 0) >= 4][:6],
        "weaknesses": [{"text": b["why"], "parameter": x["name"], "refs": b["refs"], "improve": b.get("improve")} for x, b in behaviours if b["verdict"] in ("no", "partly") and x["status"] == "assessed"][:8],
        "produced_by": {"rubric": f"{rubric.name}, version {rubric.version}", "rubric_id": str(rubric.id), "model": (model.details.get("base_model") or model.model_key) if model else None, "prompt_version": analysis.prompt_version,
                        "knowledge": analysis.timings.get("knowledge", []), "seconds": analysis.timings.get("total_seconds")},
    }


def claim_view(c: m.Claim, v: m.Verification | None, evidence: list[dict]) -> dict:
    return {
        "id": str(c.id), "conversation_id": str(c.conversation_id), "ref": c.ref, "statement": c.statement, "subject": g.subject_label(c.subject) if c.subject else None, "topic": c.topic, "stated_value": c.stated_value, "status": c.status, "status_label": CLAIMS[c.status],
        "explanation": c.explanation, "expert_decision": c.expert_decision, "expert_reason": c.expert_reason, "decided_at": c.decided_at.isoformat() if c.decided_at else None, "evidence": evidence,
        "source": {"title": v.source_title, "excerpt": v.source_excerpt, "location": v.detail.get("location"), "is_sample": bool(v.detail.get("sample")), "version_id": str(v.knowledge_version_id) if v.knowledge_version_id else None, "method": v.method} if v and v.source_title else None,
    }


def finding_view(f: m.Finding, evidence: list[dict]) -> dict:
    return {"id": str(f.id), "conversation_id": str(f.conversation_id), "category": f.category, "kind": f.kind, "severity": f.severity, "title": f.title, "explanation": f.explanation, "status": f.status, "resolution_reason": f.resolution_reason,
            "resolved_at": f.resolved_at.isoformat() if f.resolved_at else None, "created_at": f.created_at.isoformat(), "evidence": evidence}


def full_names(s: Session, user_ids: list) -> dict:
    wanted = {i for i in user_ids if i}
    return dict(s.execute(select(m.User.id, m.User.full_name).where(m.User.id.in_(wanted))).all()) if wanted else {}


def follow_up_view(f: m.FollowUp, names: dict, evidence: list[dict] | None = None) -> dict:
    """names: who the people are that follow-ups are assigned to, from full_names()."""
    return {"id": str(f.id), "conversation_id": str(f.conversation_id), "source": f.source, "kind": f.kind, "title": f.title, "detail": f.detail, "priority": f.priority, "status": f.status, "due_at": f.due_at.isoformat() if f.due_at else None,
            "overdue": bool(f.due_at and f.due_at < now() and f.status in ("open", "in_progress")), "assigned_to": str(f.assigned_to) if f.assigned_to else None, "assigned_name": names.get(f.assigned_to), "note": f.note,
            "closed_at": f.closed_at.isoformat() if f.closed_at else None, "created_at": f.created_at.isoformat(), "evidence": evidence or []}


# ---------------------------------------------------------------- internal management report

def internal(s: Session, conversation: m.Conversation, analysis: m.Analysis) -> dict:
    """The management report. Sections that do not apply to a call type say "Not discussed" instead of disappearing."""
    data = card(s, conversation, analysis)
    facts, scores = data["facts"], {x["key"]: x for x in data["scores"]}
    times = {u.ref: clock(u.start_ms) for u in s.scalars(select(m.Utterance).where(m.Utterance.conversation_id == conversation.id))}

    def points(*keys: str) -> list[dict]:
        out = []
        for key in keys:
            value = facts.get(key)
            for item in value if isinstance(value, list) else [value] if value else []:
                out.append({"text": item["text"], "refs": item.get("refs", []), "times": [t for r in item.get("refs", []) if (t := times.get(r))], "basis": item.get("basis", "quoted")})
        return out

    remedies = facts.get("remedies") or []
    consultation = conversation.type == "consultation"
    open_questions = [q for q in data["questions"] if q["status"] in ("unanswered", "partly")]
    unclear = [q for q in data["questions"] if q["status"] == "unclear"]
    sections = [
        {"key": "discussion", "title": "Key discussion points", "items": points("concerns", "background", "observations") if consultation else points("requirement", "other_needs", "budget", "recommendations", "interest"), "empty": "No discussion points were found in the material."},
        {"key": "understanding", "title": "Was the customer understood?" if not consultation else "Did the astrologer understand and address the concerns?", "score": scores.get("requirement"), "items": points("objections") if not consultation else []},
        {"key": "remedies", "title": "Gemstones, rituals and remedies discussed", "remedies": remedies, "items": [], "empty": "Not discussed." if consultation else ("Products discussed: " + ", ".join(p["text"] for p in facts.get("products") or []) + "." if facts.get("products") else "Not discussed.")},
        {"key": "communication", "title": "Communication quality and clarity", "score": scores.get("communication"), "items": [], "note": "Judges how things were explained, not whether they are correct."},
        {"key": "reasoning", "title": "Were the reasons for recommendations explained?", "score": scores.get("recommendation"), "items": []},
        {"key": "knowledge", "title": "Accuracy of checkable statements", "score": scores.get("knowledge"), "claims": data["claims"], "items": [], "note": "Checked only against approved references. Statements without a reference are marked for review, not counted as wrong.", "empty": "No checkable statement was made."},
        {"key": "questions", "title": "Customer questions left open", "questions": open_questions, "items": [], "note": f"{many(len(unclear), 'question', 'questions')} could not be judged from this material." if unclear else None, "empty": "No open questions were found." if data["questions"] else "The customer asked no questions in this material."},
        {"key": "review", "title": "Needs clarification, follow-up or expert review", "findings": [f for f in data["findings"] if f["status"] != "dismissed"], "follow_ups": [f for f in data["follow_ups"] if f["status"] not in ("done", "dismissed")], "items": [], "empty": "Nothing needs follow-up."},
        {"key": "commitments", "title": "Commitments made by AstroLaabh", "items": points("commitments"), "empty": "No commitments were found."},
        *([{"key": "customer_commitments", "title": "Commitments made by the customer", "items": theirs}] if (theirs := points("customer_commitments")) else []),
        {"key": "coaching", "title": "Coaching suggestions", "items": [{"text": f"{x['name']}: {x['improvement']}", "refs": [], "times": [], "basis": "rubric"} for x in data["scores"] if x["improvement"]], "empty": "No improvement points for this conversation."},
    ]
    return {
        "title": conversation.title, "type": conversation.type, "type_label": TYPES[conversation.type], "channel_label": CHANNELS[conversation.channel], "staff": staff_name(conversation), "staff_confirmed": conversation.staff_attribution == "confirmed",
        "customer": conversation.customer_label, "occurred_at": conversation.occurred_at.isoformat() if conversation.occurred_at else None, "is_demo": conversation.is_demo, "summary": facts.get("summary") or "", "sentiment": facts.get("sentiment"), "sections": sections, "analysis": data,
    }


def staff_name(conversation: m.Conversation) -> str | None:
    return conversation.staff.display_name if conversation.staff else conversation.staff_label


# ---------------------------------------------------------------- customer summary as text

NOT_GIVEN = "Not discussed in this consultation."
NOT_CLEAR = "Not clear yet. Please see the points to confirm below."


def no_gemstones(content: dict) -> str:
    """What to say when no gemstone is listed. Something that was not understood must not read as if it had never been said."""
    return NOT_CLEAR if any(c.get("about") == "gemstones" for c in content.get("clarifications") or []) else NOT_GIVEN


def customer_text(content: dict) -> str:
    """Plain text for WhatsApp or email. Contains only the approved content."""
    name = content.get("customer_name")
    out = [f"Namaste{' ' + name if name else ''},", "", "Here is a summary of your consultation with " + (content.get("astrologer_name") or "our astrologer") + " at AstroLaabh.", ""]
    if content.get("overview"):
        out += ["*Overview*", content["overview"], ""]
    if content.get("observations"):
        out += ["*What the astrologer shared*", *[f"• {o['text']}" for o in content["observations"]], ""]
    out.append("*Gemstones recommended*")
    out += _items(content.get("gemstones") or [], wearing=True) or [no_gemstones(content)]
    out.append("")
    if content.get("mantras_rituals"):
        out += ["*Mantras and rituals*", *_items(content["mantras_rituals"]), ""]
    if content.get("other_remedies"):
        out += ["*Other remedies*", *_items(content["other_remedies"]), ""]
    if content.get("next_steps"):
        out += ["*Next steps*", *[f"• {x['text']}" for x in content["next_steps"]], ""]
    if content.get("clarifications"):
        out += ["*Please confirm with us*", *[f"• {x['text']}" for x in content["clarifications"]], ""]
    if content.get("note"):
        out += [content["note"], ""]
    out += ["Gemstones and remedies are part of traditional belief. Results differ from person to person and are not guaranteed. They do not replace medical, legal or financial advice.", "", "Team AstroLaabh"]
    return "\n".join(out)


def _items(items: list[dict], wearing: bool = False) -> list[str]:
    out = []
    for item in items:
        out.append(f"• {item['name']}")
        if item.get("reason"):
            out.append(f"   Reason given: {item['reason']}")
        elif wearing:
            out.append("   Reason: not explained in this consultation")
        details = [f"{d['label']}: {d['value']}" for d in item.get("instructions") or []]
        if details:
            out.append("   " + "; ".join(details))
        elif wearing:
            out.append("   Wearing instructions: not discussed in this consultation")
        if item.get("link"):
            out.append(f"   {item['link']['name']}: {item['link']['url']}")
    return out


def rubric_public(definition: dict) -> dict:
    return {**definition, "problems": rubrics.validate(definition)}
