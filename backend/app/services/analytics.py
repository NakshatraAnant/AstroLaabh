"""Management figures. Every number is counted from stored results at the moment of asking; nothing is estimated.

People are listed by name, not ranked, and averages from too few conversations are marked as such.
"""
from __future__ import annotations

import csv
import io
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy import Select, and_, case, func, literal_column, select, true
from sqlalchemy.orm import Session

from .. import models as m
from ..core.clock import ZONE, india
from ..core.security import now

ENOUGH = 3  # below this many scored conversations, an average says little about a person
TOPIC_LABELS = {
    "price": "Price and offers", "authenticity": "Authenticity and certificates", "delivery": "Delivery and order status", "returns": "Returns and refunds", "wearing": "How to wear", "suitability": "Which stone suits me",
    "benefit": "Effects and results", "availability": "Availability", "consultation": "Consultation", "other": "Other questions",
}


@dataclass(frozen=True)
class Filter:
    since: datetime | None = None
    until: datetime | None = None
    team: str | None = None
    staff_id: uuid.UUID | None = None
    type: str | None = None
    source: str | None = None  # whatsapp | calls | meet
    risk: str | None = None  # only conversations with an open risk of this severity
    demo: bool = False


WHEN = func.coalesce(m.Conversation.occurred_at, m.Conversation.created_at)
WHATSAPP, CALLS, MEET = ("whatsapp_screenshot", "whatsapp_export"), ("recording", "meet_recording", "meet_transcript"), ("meet_recording", "meet_transcript")


def _where(f: Filter) -> list:
    out = [m.Conversation.is_demo == f.demo]
    if f.since:
        out.append(WHEN >= f.since)
    if f.until:
        out.append(WHEN < f.until)
    if f.team:
        out.append(m.Conversation.staff_id.in_(select(m.Staff.id).where(m.Staff.team == f.team)))
    if f.staff_id:
        out.append(m.Conversation.staff_id == f.staff_id)
    if f.type:
        out.append(m.Conversation.type == f.type)
    if f.source:
        out.append(m.Conversation.channel.in_({"whatsapp": WHATSAPP, "calls": CALLS, "meet": MEET}[f.source]))
    if f.risk:
        out.append(m.Conversation.id.in_(select(m.Finding.conversation_id).join(m.Analysis, m.Analysis.id == m.Finding.analysis_id).where(m.Analysis.is_current, m.Finding.category == "risk", m.Finding.severity == f.risk, m.Finding.status.in_(("open", "escalated")))))
    return out


def _current(f: Filter) -> Select:
    """Ids of the current analyses that match."""
    return select(m.Analysis.id).join(m.Conversation, m.Conversation.id == m.Analysis.conversation_id).where(m.Analysis.is_current, *_where(f))


def outside_period(s: Session, f: Filter) -> dict | None:
    """When the chosen period holds no analysed conversation but other days do: how many there are, and the newest day.
    An empty page can then say so, instead of seeming to say that nothing was found."""
    if not (f.since or f.until):
        return None
    inside = and_(*([WHEN >= f.since] if f.since else []), *([WHEN < f.until] if f.until else []))
    within, count, newest = s.execute(select(func.count().filter(inside), func.count(), func.max(WHEN)).select_from(m.Analysis).join(m.Conversation, m.Conversation.id == m.Analysis.conversation_id).where(m.Analysis.is_current, *_where(replace(f, since=None, until=None)))).one()
    return {"conversations": count, "newest": newest.isoformat()} if count and not within else None


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def _too_few(f: Filter, scored: int) -> bool:
    """No average is given for one person from only a few conversations. For everybody together the number behind it is shown."""
    return f.staff_id is not None and scored < ENOUGH


def dashboard(s: Session, f: Filter) -> dict:
    ids = _current(f)
    all_days = replace(f, since=None, until=None)  # what is still open needs somebody, however old it is
    every = _current(all_days)
    rows = s.execute(select(m.Conversation.channel, m.Conversation.type, m.Analysis.overall_score, m.Analysis.evidence_coverage, m.Analysis.needs_attention).join(m.Analysis, and_(m.Analysis.conversation_id == m.Conversation.id, m.Analysis.is_current)).where(*_where(f))).all()
    states = dict(s.execute(select(m.Conversation.status, func.count()).where(*_where(all_days)).group_by(m.Conversation.status)).all())

    def average(keep) -> dict:
        group = [r for r in rows if keep(r)]
        scores = [r.overall_score for r in group if r.overall_score is not None]
        return {"average": None if _too_few(f, len(scores)) else _mean(scores), "coverage": _mean([r.evidence_coverage for r in group if r.overall_score is not None]), "scored": len(scores), "analysed": len(group), "enough_data": len(scores) >= ENOUGH}

    look = s.scalar(select(func.count()).select_from(m.Analysis).where(m.Analysis.id.in_(every), m.Analysis.needs_attention))
    at_risk = dict(s.execute(select(m.Finding.severity, func.count(func.distinct(m.Finding.conversation_id))).where(m.Finding.analysis_id.in_(every), m.Finding.category == "risk", m.Finding.status.in_(("open", "escalated"))).group_by(m.Finding.severity)).all())
    flags, escalated = s.execute(select(func.count().filter(m.Finding.severity == "high", m.Finding.status == "open"), func.count().filter(m.Finding.status == "escalated")).where(m.Finding.analysis_id.in_(every), m.Finding.category == "risk")).one()
    questions = dict(s.execute(select(m.Question.status, func.count()).where(m.Question.analysis_id.in_(ids)).group_by(m.Question.status)).all())
    active = and_(m.FollowUp.conversation_id.in_(select(m.Conversation.id).where(*_where(all_days))), m.FollowUp.status.in_(("open", "in_progress")))
    pending, overdue = s.execute(select(func.count(), func.count().filter(m.FollowUp.due_at < now())).where(active)).one()
    review = s.scalar(select(func.count()).select_from(m.Claim).where(m.Claim.analysis_id.in_(every), m.Claim.status.in_(("requires_expert_review", "not_verifiable")), m.Claim.expert_decision.is_(None)))
    wrong = s.scalar(select(func.count()).select_from(m.Claim).where(m.Claim.analysis_id.in_(every), m.Claim.status == "contradicted"))
    waiting = s.scalar(select(func.count(func.distinct(m.CustomerReport.conversation_id))).join(m.Conversation, m.Conversation.id == m.CustomerReport.conversation_id).where(m.CustomerReport.status == "in_review", *_where(all_days)))
    return {
        "generated_at": now().isoformat(), "demo": f.demo,
        "totals": {"analysed": len(rows), "whatsapp": sum(r.channel in WHATSAPP for r in rows), "calls": sum(r.channel in CALLS and r.type != "consultation" for r in rows), "consultations": sum(r.type == "consultation" for r in rows),
                   "to_check": states.get("needs_review", 0), "processing": states.get("extracting", 0) + states.get("analysing", 0), "failed": states.get("failed", 0)},
        "quality": {"conversations": average(lambda r: r.type != "consultation"), "consultations": average(lambda r: r.type == "consultation"), "coverage": _mean([r.evidence_coverage for r in rows])},
        # open work of all days; only the two numbers about questions belong to the period
        "attention": {"conversations": look, "high_risk": at_risk.get("high", 0), "medium_risk": at_risk.get("medium", 0), "high_risk_flags": flags, "escalated_flags": escalated, "unanswered_questions": questions.get("unanswered", 0), "partly_answered": questions.get("partly", 0), "pending_follow_ups": pending, "overdue_follow_ups": overdue,
                      "statements_to_review": review, "contradicted_statements": wrong, "reports_to_approve": waiting},
        "trend": trend(s, f), "gaps": gaps(s, f)[:5], "parameters": parameters(s, f), "topics": topics(s, f)[:6], "outside_period": outside_period(s, f),
    }


def trend(s: Session, f: Filter) -> list[dict]:
    """Average score per week, with the number of conversations behind it."""
    week = func.date_trunc("week", WHEN, ZONE).label("week")
    rows = s.execute(select(week, func.count(), func.avg(m.Analysis.overall_score).filter(m.Conversation.type != "consultation"), func.avg(m.Analysis.overall_score).filter(m.Conversation.type == "consultation"), func.count(m.Analysis.overall_score)).join(m.Analysis, and_(m.Analysis.conversation_id == m.Conversation.id, m.Analysis.is_current)).where(*_where(f)).group_by(week).order_by(week)).all()
    if _too_few(f, sum(r[4] for r in rows)):
        return []
    return [{"week": india(w).date().isoformat(), "conversations": n, "conversation_score": round(a, 1) if a is not None else None, "consultation_score": round(c, 1) if c is not None else None} for w, n, a, c, _ in rows][-26:]


def parameters(s: Session, f: Filter) -> list[dict]:
    """Average per scoring parameter. Parameters that could not be observed are left out of the average, not counted as zero."""
    rows = s.execute(select(m.Score.parameter_key, func.max(m.Score.name), func.count(m.Score.score), func.count(), func.avg(m.Score.score), func.count().filter(m.Score.score <= 2)).where(m.Score.analysis_id.in_(_current(f))).group_by(m.Score.parameter_key)).all()
    return sorted(({"key": k, "name": name, "scored": n, "not_observable": total - n, "average": round(float(a), 2) if a is not None and not _too_few(f, n) else None, "low": low} for k, name, n, total, a, low in rows), key=lambda x: (x["average"] is None, x["average"] or 0))


def _behaviours(s: Session, f: Filter):
    item = func.jsonb_array_elements(m.Score.criteria).table_valued("value", name="c").render_derived()
    get = lambda name: item.c.value.op("->>")(literal_column(f"'{name}'"))  # noqa: E731  (fixed names, so GROUP BY sees the same expression)
    return s.execute(select(get("key"), func.max(get("text")), func.max(get("improve")), m.Score.name, get("verdict"), func.count(), func.array_agg(m.Analysis.conversation_id))
                     .select_from(m.Score).join(m.Analysis, m.Analysis.id == m.Score.analysis_id).join(item, true()).where(m.Score.analysis_id.in_(_current(f)), m.Score.status == "assessed").group_by(get("key"), m.Score.name, get("verdict"))).all()


def gaps(s: Session, f: Filter) -> list[dict]:
    """Expected behaviours most often missing, as a share of the conversations where they could be observed and the material
    was good enough for a score. A share of one or two conversations says little, so those come last."""
    seen: dict[tuple[str, str], dict] = {}
    for key, text, improve, parameter, verdict, count, ids in _behaviours(s, f):
        if verdict not in ("yes", "partly", "no"):
            continue
        g = seen.setdefault((parameter, key), {"key": key, "behaviour": text, "parameter": parameter, "improve": None, "observed": 0, "missing": 0, "partly": 0, "conversation_ids": []})
        g["observed"] += count
        g["improve"] = g["improve"] or improve
        if verdict != "yes":
            g["missing" if verdict == "no" else "partly"] += count
            g["conversation_ids"] += [str(i) for i in ids]
    out = [{**g, "conversation_ids": g["conversation_ids"][:20], "share": round(100 * (g["missing"] + g["partly"]) / g["observed"])} for g in seen.values() if g["missing"] + g["partly"]]
    return sorted(out, key=lambda g: (g["observed"] < ENOUGH, -g["share"], -g["observed"]))


def topics(s: Session, f: Filter) -> list[dict]:
    """What customers ask about and how often they get no full answer."""
    rows = s.execute(select(m.Question.topic, func.count(), func.count().filter(m.Question.status == "unanswered"), func.count().filter(m.Question.status == "partly"), func.count().filter(m.Question.status == "unclear")).where(m.Question.analysis_id.in_(_current(f))).group_by(m.Question.topic).order_by(func.count().desc())).all()
    return [{"topic": t, "label": TOPIC_LABELS.get(t, t.replace("_", " ").capitalize()), "asked": n, "unanswered": u, "partly": p, "unclear": x} for t, n, u, p, x in rows]


# ---------------------------------------------------------------- people

def staff_list(s: Session, f: Filter, kind: str | None) -> list[dict]:
    wrong = select(m.Finding.conversation_id).where(m.Finding.category == "risk", m.Finding.severity == "high", m.Finding.status.in_(("open", "escalated")), m.Finding.analysis_id.in_(_current(f)))
    rows = s.execute(select(m.Staff, func.count(m.Analysis.id), func.count(m.Analysis.overall_score), func.avg(m.Analysis.overall_score), func.avg(m.Analysis.evidence_coverage), func.count(case((m.Conversation.id.in_(wrong), 1))))
                     .outerjoin(m.Conversation, and_(m.Conversation.staff_id == m.Staff.id, *_where(f))).outerjoin(m.Analysis, and_(m.Analysis.conversation_id == m.Conversation.id, m.Analysis.is_current)).where(m.Staff.is_active, m.Staff.is_demo == f.demo, *([m.Staff.kind == kind] if kind else []), *([m.Staff.team == f.team] if f.team else []))
                     .group_by(m.Staff.id).order_by(m.Staff.display_name)).all()
    return [{"id": str(p.id), "name": p.display_name, "kind": p.kind, "team": p.team, "conversations": n, "scored": k, "average": round(a, 1) if a is not None and k >= ENOUGH else None, "coverage": round(c, 1) if c is not None else None, "with_high_risk": h, "enough_data": k >= ENOUGH,
             "note": None if k >= ENOUGH else f"{k} of {ENOUGH} scored conversations needed for a reliable average"} for p, n, k, a, c, h in rows]


def person(s: Session, f: Filter, staff: m.Staff) -> dict:
    own = Filter(**{**f.__dict__, "staff_id": staff.id, "team": None})
    summary = next((x for x in staff_list(s, own, None) if x["id"] == str(staff.id)), None)
    found = gaps(s, own)
    recurring = [g for g in found if len(set(g["conversation_ids"])) >= 2]
    strong = [{"behaviour": text, "parameter": parameter, "times": count} for key, text, _, parameter, verdict, count, _ in _behaviours(s, own) if verdict == "yes" and count >= 2 and not any(g["key"] == key and g["parameter"] == parameter for g in found)]
    questions = topics(s, own)
    unanswered = sum(q["unanswered"] for q in questions)
    asked = sum(q["asked"] for q in questions)
    return {
        "staff": {"id": str(staff.id), "name": staff.display_name, "kind": staff.kind, "team": staff.team, "is_demo": staff.is_demo}, "summary": summary, "parameters": parameters(s, own), "trend": trend(s, own), "recurring_gaps": recurring[:6], "single_gaps": [g for g in found if g not in recurring][:6],
        "coaching": [{"title": g["parameter"], "advice": g["improve"], "because": f"{g['behaviour']} Missing or partial in {g['missing'] + g['partly']} of {g['observed']} conversations where it could be seen.", "conversation_ids": g["conversation_ids"]} for g in recurring if g["improve"]][:4],
        "strengths": sorted(strong, key=lambda x: -x["times"])[:5], "questions": {"asked": asked, "unanswered": unanswered}, "risks": _counts(s, own, "risk"), "note": None if summary and summary["enough_data"] else "Based on few conversations. Read the individual reports before drawing conclusions.",
        "outside_period": outside_period(s, own),
    }


def _counts(s: Session, f: Filter, category: str) -> list[dict]:
    rows = s.execute(select(m.Finding.kind, func.max(m.Finding.title), m.Finding.severity, func.count(), func.count().filter(m.Finding.status.in_(("open", "escalated")))).where(m.Finding.analysis_id.in_(_current(f)), m.Finding.category == category, m.Finding.status != "dismissed").group_by(m.Finding.kind, m.Finding.severity).order_by(func.count().desc())).all()
    return [{"kind": k, "title": FINDING_LABELS.get(k, t), "severity": v, "count": n, "open": o} for k, t, v, n, o in rows]


FINDING_LABELS = {
    "contradicted_claim": "Statement does not match approved reference", "unverified_claim": "Statements without an approved reference", "contradictory_instructions": "Conflicting instructions", "unanswered_question": "Customer question not answered", "customer_complaint": "Customer complaint",
    "no_reply_at_end": "Last customer message has no reply", "interest_without_next_step": "Buying interest without a clear next step", "unresolved_objection": "Objection not resolved", "budget_not_used": "Budget given, no suggestion made", "repeated_interest": "Repeated interest in a product",
    "reason_not_explained": "Remedy recommended without a reason", "instruction_without_gemstone": "Wearing instructions without a clear gemstone", "instruction_in_text": "Text tries to instruct the AI", "customer_waiting": "Customer is waiting for a reply", "guaranteed_result": "Guaranteed result", "health_claim": "Health promise", "financial_promise": "Financial promise",
    "fear_pressure": "Fear or urgency used to push a decision", "no_side_effects": "Claims there are no risks", "personal_payment": "Payment to a personal account",
}


# ---------------------------------------------------------------- customers and opportunities

def customers(s: Session, f: Filter) -> dict:
    ids = _current(f)
    moods: Counter = Counter()
    objections: list[dict] = []
    for conversation_id, title, facts in s.execute(select(m.Conversation.id, m.Conversation.title, m.Analysis.facts).join(m.Analysis, m.Analysis.conversation_id == m.Conversation.id).where(m.Analysis.id.in_(ids)).order_by(WHEN.desc()).limit(500)):
        mood = facts.get("sentiment")
        moods[(mood or {}).get("label") or "unclear"] += 1
        objections += [{"text": o["text"], "conversation_id": str(conversation_id), "title": title} for o in facts.get("objections") or []]
    examples: dict[str, list[dict]] = defaultdict(list)
    for q, title in s.execute(select(m.Question, m.Conversation.title).join(m.Analysis, m.Analysis.id == m.Question.analysis_id).join(m.Conversation, m.Conversation.id == m.Analysis.conversation_id).where(m.Question.analysis_id.in_(ids), m.Question.status.in_(("unanswered", "partly"))).order_by(m.Analysis.created_at.desc()).limit(300)):
        if len(examples[q.topic]) < 3:
            examples[q.topic].append({"text": q.text, "ref": q.ref, "status": q.status, "title": title, "analysis_id": str(q.analysis_id)})
    by_analysis = dict(s.execute(select(m.Analysis.id, m.Analysis.conversation_id).where(m.Analysis.id.in_(ids))).all())
    for items in examples.values():
        for e in items:
            e["conversation_id"] = str(by_analysis[uuid.UUID(e.pop("analysis_id"))])
    return {"topics": [{**t, "examples": examples.get(t["topic"], [])} for t in topics(s, f)], "sentiment": dict(moods), "concerns": objections[:20], "concern_count": len(objections), "complaints": [c for c in _counts(s, f, "risk") if c["kind"].startswith("customer_")]}


def opportunities(s: Session, f: Filter) -> dict:
    return {"kinds": _counts(s, f, "opportunity"), "note": "These are possible sales opportunities found in conversations. No revenue is shown, because no order or payment data is connected."}


def export_csv(s: Session, f: Filter) -> str:
    """One row per analysed conversation, for a spreadsheet."""
    rows = s.execute(select(m.Conversation, m.Analysis).join(m.Analysis, and_(m.Analysis.conversation_id == m.Conversation.id, m.Analysis.is_current)).where(*_where(f)).order_by(WHEN.desc()).limit(10_000)).unique().all()
    ids = [a.id for _, a in rows]
    scores: dict = defaultdict(dict)
    for x in s.scalars(select(m.Score).where(m.Score.analysis_id.in_(ids))):
        scores[x.analysis_id][x.name] = x.score if x.score is not None else x.status.replace("_", " ")
    names = sorted({n for found in scores.values() for n in found})
    high = dict(s.execute(select(m.Finding.analysis_id, func.count()).where(m.Finding.analysis_id.in_(ids), m.Finding.category == "risk", m.Finding.severity == "high", m.Finding.status != "dismissed").group_by(m.Finding.analysis_id)).all())
    unanswered = dict(s.execute(select(m.Question.analysis_id, func.count()).where(m.Question.analysis_id.in_(ids), m.Question.status == "unanswered").group_by(m.Question.analysis_id)).all())
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Date", "Title", "Type", "Channel", "Team member", "Team", "Overall score", "Evidence coverage %", "Needs attention", "High risks", "Unanswered questions", *names, "Sample data"])
    for c, a in rows:
        writer.writerow([_cell(x) for x in [india(c.occurred_at or c.created_at).date().isoformat(), c.title, c.type, c.channel, c.staff.display_name if c.staff else "Not identified", c.staff.team if c.staff else "", a.overall_score, a.evidence_coverage, "yes" if a.needs_attention else "no", high.get(a.id, 0), unanswered.get(a.id, 0),
                                                *[scores[a.id].get(n, "") for n in names], "yes" if c.is_demo else "no"]])
    return "\ufeff" + out.getvalue()


def _cell(value):
    """Stops a spreadsheet from running text that looks like a formula."""
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r") else ("" if value is None else value)
