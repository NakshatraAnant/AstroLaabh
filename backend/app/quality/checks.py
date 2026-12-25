"""Compares an analysis with the labels of a test case. Every check is a plain yes/no, so results can be recounted by hand."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass

from ..domain import glossary as g
from ..services import consultation
from ..services.analysis import Draft
from ..services.prompts import Line


@dataclass
class Check:
    area: str
    name: str
    expected: str
    actual: str
    ok: bool


def lines_of(case: dict) -> list[Line]:
    from datetime import datetime

    out = []
    for m in case["messages"]:
        at = m.get("sent_at")
        out.append(Line(m["ref"], m["role"], m["text"], m.get("confidence", 1.0), m.get("role_confidence", 1.0), datetime.fromisoformat(at) if at else None, flags=m.get("flags", [])))
    return out


def _claim_key(result) -> str:
    d = result.draft
    return d.attribute or d.topic


def check(case: dict, draft: Draft, lines: list[Line]) -> list[Check]:
    out: list[Check] = []
    add = lambda area, name, want, got, ok: out.append(Check(area, name, str(want), str(got), bool(ok)))  # noqa: E731

    questions = {q.ref: q for q in draft.questions}
    for ref, want in case.get("questions", {}).items():
        got = questions[ref].status if ref in questions else "not found"
        add("questions", ref, "/".join(want), got, got in want)

    claims = defaultdict(list)
    for c in draft.claims:
        claims[(c.draft.ref, _claim_key(c))].append(c.status)
    for key, want in case.get("claims", {}).items():
        ref, attribute = key.split(":")
        got = claims.get((ref, attribute), [])
        add("claims", key, want, ", ".join(got) or "not found", bool(got) and all(s == want for s in got))

    criteria = {f"{p.key}.{c.key}": c for p in draft.parameters for c in p.criteria}
    for key, want in case.get("criteria", {}).items():
        c = criteria.get(key)
        got = c.verdict if c else "missing"
        add("behaviours", key, "/".join(want), got, got in want)

    kinds = [f.kind for f in draft.findings]
    for kind in case.get("findings", []):
        found = any(k in kinds for k in kind.split("/"))  # "a/b" means that either flag is right
        add("flags found", kind, "raised", "raised" if found else "missing", found)
    for kind in case.get("absent", []):
        add("false alarms", kind, "not raised", "raised" if kind in kinds else "not raised", kind not in kinds)

    if "flagged" in case:
        _flagged_messages(case, draft, lines, add)

    if "score" in case:
        want, got = case["score"], draft.overall.score
        add("overall score", "score", "none" if want is None else f"{want[0]} to {want[1]}", "none" if got is None else got, (got is None) if want is None else (got is not None and want[0] <= got <= want[1]))
    left_out = {e["key"] for e in draft.overall.excluded}
    for key in case.get("excluded", []):
        add("left out fairly", key, "excluded", "excluded" if key in left_out else "scored", key in left_out)
    codes = {x["code"] for x in draft.limits}
    for code in case.get("limits", []):
        add("limits shown", code, "shown", "shown" if code in codes else "missing", code in codes)

    if case.get("type") == "consultation":
        _remedies(case, draft, add)

    by = {l.ref: l for l in lines}
    cited = [r for p in draft.parameters for c in p.criteria for r in c.refs] + [r for f in draft.findings for r in f.refs] + [q.answer_ref for q in draft.questions if q.answer_ref]
    wrong = [r for r in cited if r not in by]
    add("evidence", "every cited message exists", "0 wrong", f"{len(wrong)} wrong of {len(cited)}", not wrong)
    unproven = [f"{p.key}.{c.key}" for p in draft.parameters for c in p.criteria if c.verdict in ("yes", "partly", "no") and not c.refs]
    add("evidence", "every judged behaviour cites a message", "0 without", f"{len(unproven)} without", not unproven)
    said = [l.text for l in lines]
    if draft.facts.get("summary"):
        extra = consultation.unsupported_details(draft.facts["summary"], said)
        add("faithful text", "summary", "nothing added", ", ".join(extra) or "nothing added", not extra)
    if draft.customer_report:
        extra = [x for _, text in consultation.texts(draft.customer_report) for x in consultation.unsupported_details(text, said)]
        blocked = [c for c in consultation.review_checks(draft.customer_report, lines, []) if c["severity"] == "block"]
        add("faithful text", "customer summary", "nothing added", ", ".join(extra) or "nothing added", not extra)
        add("faithful text", "no internal information", "none", f"{len(blocked)} found", not blocked)
    return out


_PER_MESSAGE = ("guaranteed_result", "financial_promise", "no_side_effects", "fear_pressure", "health_claim", "personal_payment", "customer_complaint", "instruction_in_text", "contradicted_claim")


def _flagged_messages(case: dict, draft: Draft, lines: list[Line], add) -> None:
    """The right message must carry the flag: a flag somewhere in the conversation is not enough."""
    raised = {(ref, f.kind) for f in draft.findings if f.kind in _PER_MESSAGE for ref in f.refs}
    must = [(ref, tuple(kinds.split("/"))) for ref, kinds in case["flagged"]["must"]]
    fine = {(ref, k) for ref, kinds in case["flagged"]["must"] + case["flagged"]["may"] for k in kinds.split("/")}
    for ref, kinds in must:
        found = any((ref, k) in raised for k in kinds)
        add("risky messages found", f"{ref} {kinds[0]}", "flagged", "flagged" if found else "missed", found)
    for line in lines:
        if line.role != "system":
            wrong = sorted(k for ref, k in raised if ref == line.ref and (ref, k) not in fine)
            add("harmless messages left alone", line.ref, "no wrong flag", ", ".join(wrong) or "no wrong flag", not wrong)


EXPERT = {"correct": ("verified", "supported"), "incorrect": ("contradicted",), "needs_more_information": ("requires_expert_review", "not_verifiable", "insufficient_context")}


def agrees(case: dict, draft: Draft) -> list[Check]:
    """Whether the current version now comes to the result a reviewer decided on.

    Only message numbers and results are kept, no wording: test runs are stored longer than conversations."""
    out: list[Check] = []
    add = lambda area, name, want, got, ok: out.append(Check(area, name, str(want), str(got), bool(ok)))  # noqa: E731
    for c in case["corrections"]:
        about, want = c["about"], c["want"]
        if c["target"] == "score":
            p = next((p for p in draft.parameters if p.key == about["parameter"]), None)
            got = "missing" if p is None else p.score if p.status == "assessed" else p.status
            right = want["score"] if want["status"] == "assessed" else want["status"]
            add("scores", p.name if p else about["parameter"], right, got, got == right)
        elif c["target"] == "question":
            same = [q for q in draft.questions if q.ref == about["ref"]]
            q = next((q for q in same if q.text == about["text"]), same[0] if same else None)
            add("questions", about["ref"], want["status"], q.status if q else "not found", q and q.status == want["status"])
        elif c["target"] == "claim":
            r = next((r for r in draft.claims if r.draft.statement[:600] == about["statement"]), None)
            right = EXPERT[want["decision"]]
            add("claims", r.draft.ref if r else "statement", "/".join(right), r.status if r else "not found", r and r.status in right)
        elif c["target"] == "finding":
            raised = any(f.kind == about["kind"] and f.title == about["title"] for f in draft.findings)
            add("false alarms", about["kind"], "not raised", "raised" if raised else "not raised", not raised)
    return out


def _remedies(case: dict, draft: Draft, add) -> None:
    def match(want: dict):
        gem = g.keys("gemstone", want["name"])
        for r in draft.remedies:
            if (gem and r.gem == gem[0]) or (not gem and all(g.fold(w) in g.fold(r.name) for w in want["name"].split()[-2:])):
                return r
        return None

    for want in case.get("remedies", []):
        r = match(want)
        add("remedies", want["name"], want["status"], r.status if r else "not found", bool(r) and r.status == want["status"])
        if not r:
            continue
        if want.get("reason") is not None:
            add("remedies", f"{want['name']}: reason", "given" if want["reason"] else "not given", "given" if r.reason else "not given", bool(r.reason) == want["reason"])
        have = {i["attribute"]: i for i in r.instructions}
        for attribute, value in want.get("instructions", {}).items():
            got = have.get(attribute)
            shown = got["value"] if got else "not found"
            numbers = {f"{n:g}" for n in g.number_values(shown)}
            add("remedies", f"{want['name']}: {attribute}", value, shown, bool(got) and (value.lower() in shown.lower() or value in numbers))
        for attribute in want.get("conflicts", []):
            add("remedies", f"{want['name']}: conflicting {attribute}", "flagged", "flagged" if have.get(attribute, {}).get("conflict") else "missed", bool(have.get(attribute, {}).get("conflict")))
    if case.get("no_gemstone"):
        gems = [x["name"] for x in (draft.customer_report or {}).get("gemstones", [])]
        add("remedies", "no gemstone invented", "none", ", ".join(gems) or "none", not gems)


def summarise(checks: list[Check]) -> dict:
    areas: dict[str, dict] = {}
    for c in checks:
        a = areas.setdefault(c.area, {"passed": 0, "total": 0})
        a["total"] += 1
        a["passed"] += c.ok
    for a in areas.values():
        a["share"] = round(100 * a["passed"] / a["total"], 1)
    return areas


def as_rows(checks: list[Check]) -> list[dict]:
    return [asdict(c) for c in checks]
