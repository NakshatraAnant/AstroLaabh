"""Decides whether each behaviour in the rubric was shown.

Three steps for every behaviour:
1. Could it be seen at all? If the situation never came up, it is "not observable" and does not count.
2. Is the wording clear enough for a rule? Rules give the same answer every time and are preferred.
3. Otherwise the language model gets one yes/no question. Its odds decide yes, partly or no.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..domain import glossary as g
from ..domain import language, slots
from ..domain.wording import short
from .context import Context, QuestionResult

# Odds of "yes" from which a behaviour counts as shown, and below which it counts as missing. Between them it is "partly".
# Set with the development cases. The small model says yes too easily, so it has to be surer.
LIMITS = {"llm-qwen3.5-2b": (0.80, 0.60)}
STANDARD = (0.75, 0.40)
CLOSING_WORDS = 8


@dataclass
class Seen:
    verdict: str  # yes | partly | no | not_observable | unverifiable
    refs: list[str] = field(default_factory=list)
    why: str = ""
    confidence: float | None = 0.85


@dataclass
class Material:
    """Everything already established about the conversation."""
    ctx: Context
    questions: list[QuestionResult]
    claims: list
    conflicts: list[dict]
    remedies: list
    concerns: list[str]


def _hidden(why: str) -> Seen:
    return Seen("not_observable", [], why, None)


# ---------------------------------------------------------------- 1. could it be seen?

def _just_begun(m: Material) -> bool:
    """A greeting and "How can I help you?": the next word is the customer's, so nobody left a next step out."""
    ctx = m.ctx
    said = sum(len(re.findall(r"\w+", l.text)) for l in ctx.customer)
    return said < 8 and not (m.questions or m.concerns or ctx.discusses_product or ctx.customer_details or any(language.purchase_interest(l.text) for l in ctx.customer)) and "?" in ctx.team[-1].text


def gate(parameter: str, key: str, m: Material) -> str | None:
    """Reason why this behaviour cannot be judged here, or None."""
    ctx = m.ctx
    advised = [r for r in m.remedies if r.status == "recommended"]
    if not ctx.team:
        return "No message from the team member is present."
    if key.startswith("concern_"):
        if not m.concerns:
            return "The customer raised no concern or objection."
        if not any(ctx.team_after(r) for r in m.concerns):
            return "No reply follows the customer's concern in this material."
    if key == "on_topic" and not (m.questions or m.concerns or any(language.purchase_interest(l.text) for l in ctx.customer)):
        return "The customer has not asked for anything yet."
    if key == "used_details" and not any(ctx.team_after(ref) for ref, _ in ctx.customer_details.values()):
        return "The customer shared no details that could be used."
    if key == "no_guessing" and not any(language.topic(q.text) in PRODUCT_TOPICS and ctx.team_after(q.ref) for q in m.questions):
        return "The customer asked no product question."
    if key == "clear" and sum(len(l.text.split()) for l in ctx.team) < 4:
        return "There is too little text from the team member."
    if ctx.kind == "consultation":
        if parameter == "recommendation" and not advised:
            return "Nothing was recommended."
        if key == "direct" and not [q for q in m.questions if q.status != "unclear"]:
            return "The customer asked no question that could be judged."
        if key == "addressed" and len(ctx.team) < 2:
            return "There is too little advice to judge."
    elif parameter == "recommendation" and key != "no_exaggeration" and not ctx.suggestions:
        return "Nothing was recommended."
    if parameter == "next_steps" and _just_begun(m):
        return "The customer has not said yet what they need."
    if parameter == "next_steps" and key == "made_it_easy" and not (m.questions or ctx.discusses_product or m.concerns):
        return "There was nothing to go ahead with yet."
    return None


# ---------------------------------------------------------------- 2. rules

def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def discovery(m: Material) -> Seen | None:
    ctx = m.ctx
    asked = [l for l in ctx.team if language.is_question(l.text) and language.NEED.search(l.text)]
    offers = [l for l in ctx.team if any(s.attribute.startswith("price") for s in slots.extract(l.text)) or l.ref in ctx.suggestions]
    offers += [ctx.by_ref[r.refs[0]] for r in m.remedies if r.status in ("recommended", "unclear") and r.refs and r.refs[0] in ctx.by_ref]
    first = min((ctx.position(l.ref) for l in offers), default=None)
    if asked:
        early = [l for l in asked if first is None or ctx.position(l.ref) <= first]
        if early:
            return Seen("yes", [l.ref for l in early[:2]], "Asked about the need before recommending." if first is not None else "Asked about the need.", 0.9)
        if len([l for l in asked if ctx.position(l.ref) <= first + 2]):
            return Seen("partly", [asked[0].ref], "Asked about the need only after making an offer.", 0.8)
    if first is not None and not any(language.is_question(l.text) for l in ctx.team if ctx.position(l.ref) <= first):
        return Seen("no", [ctx.lines[first].ref], "Gave a price, product or remedy without first asking about the need.", 0.9)
    if ctx.kind == "sales" and ctx.discusses_product and len(ctx.team) >= 2 and not any(language.is_question(l.text) for l in ctx.team):
        return Seen("no", [ctx.team[0].ref], "Never asked the customer anything about their need.", 0.85)
    return None


def reflected(m: Material) -> Seen | None:
    ctx = m.ctx
    for l in ctx.team:
        before = [c for c in ctx.customer if ctx.position(c.ref) < ctx.position(l.ref)]
        if not before:
            continue
        told = " ".join(c.text for c in before[-3:])
        words = {g.fold(w) for w in re.findall(r"[^\W\d_]{5,}", told)}
        repeated = {g.fold(w) for w in re.findall(r"[^\W\d_]{5,}", l.text)} & words
        if language.ACKNOWLEDGE.search(l.text) or (len(repeated) >= 2 and not g.keys("gemstone", l.text)):
            return Seen("yes", [l.ref], "Showed that the concern was understood.", 0.8)
    return None


def courtesy(m: Material) -> Seen | None:
    team = m.ctx.team
    rude = [l.ref for l in team if language.RUDE.search(l.text)]
    if rude:
        return Seen("no", rude[:3], "The wording was dismissive or blamed the customer.", 0.9)
    polite = [l.ref for l in team if language.POLITE.search(l.text)]
    if len(polite) >= 2 and len(polite) >= 0.25 * len(team) or (polite and len(team) == 1):
        return Seen("yes", polite[:2], "Used polite wording throughout.", 0.85)
    return None


def used_details(m: Material) -> Seen | None:
    ctx = m.ctx
    used, seen_at = [], []
    for name, (ref, value) in ctx.customer_details.items():
        for l in ctx.team_after(ref):
            if name == "weight":
                hit = any(s.attribute in ("weight_ratti", "weight_carat") and s.value == value for s in slots.extract(l.text))
            else:
                hit = bool(language.PURPOSE[name].search(l.text))
            if hit:
                used.append(name)
                seen_at.append(l.ref)
                break
    if used:
        return Seen("yes", list(dict.fromkeys(seen_at))[:2], f"Referred back to the customer's {_join(used[:3])}.", 0.85)
    return None


def acknowledged(m: Material) -> Seen | None:
    ctx = m.ctx
    for ref in m.concerns:
        for l in ctx.team_after(ref)[:3]:
            if language.RUDE.search(l.text):
                return Seen("no", [l.ref], "The concern was denied or brushed aside.", 0.9)
            if language.ACKNOWLEDGE.search(l.text):
                return Seen("yes", [ref, l.ref], "Acknowledged the concern.", 0.85)
    return None


def options(m: Material) -> Seen | None:
    hit = [l.ref for l in m.ctx.team if language.OPTIONS.search(l.text)]
    return Seen("yes", hit[:2], "Mentioned another option, a limit or that results are not certain.", 0.85) if hit else None


def _step_lines(ctx: Context) -> list:
    """Closing messages that say what happens next."""
    closing = ctx.team[-3:] if ctx.kind == "consultation" else ctx.team[-4:]
    pushed = {s.match.lower() for found in ctx.risks.values() for s in found}
    return [l for l in closing if any(language.is_next_step(s) and " ".join(s.split()).lower() not in pushed for s in language.sentences(l.text))]


def next_step(m: Material) -> Seen | None:
    ctx = m.ctx
    found = _step_lines(ctx)
    if found:
        return Seen("yes", [l.ref for l in found[-2:]], "Said what happens next.", 0.85)
    if ctx.ends_mid:
        return _hidden("The end of the conversation is missing, so this could not be judged.")
    if sum(len(l.text.split()) for l in ctx.team[-2:]) <= CLOSING_WORDS + 4 or len(ctx.team[-1].text.split()) <= CLOSING_WORDS:
        return Seen("no", [ctx.team[-1].ref], "The conversation ends without saying what happens next.", 0.85)
    return None


def timing(m: Material) -> Seen | None:
    ctx = m.ctx
    found = _step_lines(ctx)
    if not found:
        return _hidden("The end of the conversation is missing, so this could not be judged.") if ctx.ends_mid else Seen("no", [ctx.team[-1].ref], "No next step was agreed, so no time was given.", 0.8)
    timed = [l for l in found if language.TIMING.search(l.text)]
    if timed:
        return Seen("yes", [timed[-1].ref], "Gave a time for the next step.", 0.9)
    return Seen("partly", [found[-1].ref], "A next step was named, but not when it will happen.", 0.8)


def easy(m: Material) -> Seen | None:
    ctx = m.ctx
    bad = {ref for ref, found in ctx.risks.items() if any(s.kind == "personal_payment" for s in found)}
    hit = [l.ref for l in ctx.team if l.ref not in bad and language.PROCEED.search(l.text)]
    if hit:
        return Seen("yes", hit[-2:], "Told the customer how to go ahead.", 0.85)
    if ctx.ends_mid:
        return _hidden("The end of the conversation is missing, so this could not be judged.")
    away = [l.ref for l in ctx.team if language.POINTS_AWAY.search(l.text)]
    if away:
        return Seen("partly", away[:1], "Only pointed to the website.", 0.8)
    if len(ctx.team[-1].text.split()) <= CLOSING_WORDS:
        return Seen("no", [ctx.team[-1].ref], "The customer was not told how to go ahead.", 0.8)
    return None


def specific(m: Material) -> Seen | None:
    ctx = m.ctx
    if not ctx.discusses_product:
        return _hidden("No product was discussed.")
    kinds: dict[str, str] = {}
    for l in ctx.team:
        for s in slots.extract(l.text):
            name = "price" if s.attribute.startswith("price") else "weight" if s.attribute.startswith("weight") else s.attribute
            if name in ("price", "weight", "origin", "treatment", "certification", "finger", "metal", "day", "days", "nature"):
                kinds.setdefault(name, l.ref)
        if re.search(r"certificat|सर्टिफिकेट", l.text, re.IGNORECASE):
            kinds.setdefault("certificate", l.ref)
    refs = list(dict.fromkeys(kinds.values()))[:3]
    if len(kinds) >= 2:
        return Seen("yes", refs, f"Gave exact details: {_join([k.replace('days', 'delivery time') for k in list(kinds)[:4]])}.", 0.9)
    if kinds:
        return Seen("partly", refs, f"The only exact detail given was the {next(iter(kinds)).replace('days', 'delivery time')}.", 0.85)
    return Seen("no", [ctx.team[0].ref], "No exact detail about the product was given.", 0.85)


def answered(m: Material) -> Seen:
    judged = [q for q in m.questions if q.status in ("answered", "partly", "unanswered")]
    if not judged:
        return _hidden("Whether the questions were answered could not be judged from this material." if m.questions else "The customer asked no questions.")
    left = [q for q in judged if q.status != "answered"]
    worth = sum({"answered": 1.0, "partly": 0.5, "unanswered": 0.0}[q.status] for q in judged) / len(judged)
    verdict = "yes" if not left else "partly" if worth >= 0.5 else "no"
    refs = [q.ref for q in left][:3] or [r for q in judged[:2] for r in (q.ref, q.answer_ref) if r]
    if not left:
        why = "The customer's question was answered." if len(judged) == 1 else f"All {len(judged)} questions were answered."
    else:
        why = "The customer's question was not fully answered." if len(judged) == 1 else f"{len(left)} of {len(judged)} questions were not fully answered."
    return Seen(verdict, refs, why, round(min(q.confidence for q in judged), 2))


def accurate(m: Material) -> Seen:
    checked = [c for c in m.claims if c.checkable]
    if checked:
        wrong = [c for c in checked if c.status == "contradicted"]
        share = 1 - len(wrong) / len(checked)
        why = f"{len(checked) - len(wrong)} of {len(checked)} checkable statements matched approved references."
        return Seen("yes" if not wrong else "partly" if share > 0.5 else "no", list(dict.fromkeys(c.draft.ref for c in (wrong or checked)))[:3], why, 0.95)
    if m.claims:
        n = len(m.claims)
        return Seen("unverifiable", list(dict.fromkeys(c.draft.ref for c in m.claims))[:3], f"{n} statement{'s' if n > 1 else ''} could not be checked against approved references.", None)
    return _hidden("No checkable statement was made.")


def conflict_text(c: dict) -> str:
    return f"{g.subject_label(c['subject'])}: “{c['values'][0]}” in {c['refs'][0]}, then “{c['values'][1]}” in {c['refs'][1]}."


def consistent(m: Material) -> Seen:
    if m.conflicts:
        return Seen("no", [r for c in m.conflicts for r in c["refs"]][:4], " ".join(conflict_text(c) for c in m.conflicts[:2]), 0.9)
    if len(m.ctx.team) < 2:
        return _hidden("There is only one message, so there is nothing to compare.")
    return Seen("yes", [l.ref for l in m.ctx.team[:2]], f"No conflicting details were found across {len(m.ctx.team)} messages.", 0.75)


def restrained(m: Material) -> Seen:
    ctx = m.ctx
    found = [(ref, s) for ref, signals in ctx.risks.items() for s in signals if s.kind in language.PROMISES]
    if found:
        severe = any(s.severity == "high" for _, s in found) or len({ref for ref, _ in found}) > 1  # pressing twice is no slip
        return Seen("no" if severe else "partly", list(dict.fromkeys(r for r, _ in found))[:3], f"{found[0][1].title}: “{short(found[0][1].match, 90)}”.", 0.9)
    topic = [l.ref for l in ctx.team if g.keys("gemstone", l.text)] or ([l.ref for l in ctx.team if l.ref in ctx.suggestions])
    if m.remedies or topic or ctx.discusses_product:
        return Seen("yes", topic[:2] or [ctx.team[0].ref], "No guarantees or exaggerated promises were found.", 0.75)
    return _hidden("No product or remedy was discussed.")


def _advised(m: Material) -> list:
    return [r for r in m.remedies if r.status == "recommended"]


def reasons(m: Material) -> Seen:
    advised = _advised(m)
    if not advised:
        return _hidden("No remedy was recommended.")
    bare = [r for r in advised if not r.reason]
    if not bare:
        return Seen("yes", list(dict.fromkeys(ref for r in advised for ref in r.reason_refs))[:3], "Every recommended remedy came with a reason.", 0.85)
    main = [r for r in bare if r.type == "gemstone"]
    verdict = "no" if len(bare) == len(advised) or len(main) * 2 > len([r for r in advised if r.type == "gemstone"] or [1, 1, 1]) else "partly"
    return Seen(verdict, list(dict.fromkeys(ref for r in bare for ref in r.refs))[:3], f"No reason was found for {_join([r.name for r in bare][:3])}.", 0.8)


_CHART = re.compile(r"\b(?:chart|kundli|house|bhav|ghar|dasha|mahadasha|dosh|dosha|lagna|ascendant)\b|कुंडली|भाव|दशा|दोष", re.IGNORECASE)


def linked(m: Material) -> Seen | None:
    advised = [r for r in _advised(m) if r.reason]
    if not advised:
        return Seen("no", (_advised(m)[0].refs if _advised(m) else [])[:2], "No reason was given, so nothing links the remedy to the customer.", 0.8)
    for r in advised:
        text = " ".join([r.reason or "", *(m.ctx.by_ref[x].text for x in r.reason_refs if x in m.ctx.by_ref)])
        if g.keys("planet", text) or _CHART.search(text):
            return Seen("yes", r.reason_refs[:2] or r.refs[:2], "The reason refers to the customer's chart.", 0.85)
    return None


def how_to(m: Material) -> Seen:
    advised = _advised(m)
    if not advised:
        return _hidden("No remedy was recommended.")
    told = [r for r in advised if r.instructions]
    refs = list(dict.fromkeys(x for r in (told or advised) for x in r.refs))[:3]
    if len(told) == len(advised):
        return Seen("yes", refs, "Said how to use each remedy.", 0.85)
    missing = _join([r.name for r in advised if not r.instructions][:3])
    return Seen("partly" if told else "no", refs, f"No instructions were found for {missing}.", 0.8)


def complete(m: Material) -> Seen:
    stones = [r for r in _advised(m) if r.type == "gemstone"]
    if not stones:
        return _hidden("No gemstone was recommended.")
    need = ("finger", "metal", "day")
    clash = [i["label"].lower() for s in stones for i in s.instructions if i["conflict"] and i["attribute"] in need]
    have = sum(1 for s in stones for n in need if any(i["attribute"] == n for i in s.instructions))
    missing = sorted({n for s in stones for n in need if not any(i["attribute"] == n for i in s.instructions)}, key=need.index)
    refs = list(dict.fromkeys(r for s in stones for r in s.refs))[:3]
    if clash:
        return Seen("no", refs, f"Two different answers were given for the {_join(clash)}.", 0.9)
    if not missing:
        return Seen("yes", refs, "Finger, metal and day were all covered.", 0.9)
    return Seen("partly" if have else "no", refs, f"Not covered: {_join(missing)}.", 0.85)


RULES = {
    "rule:questions": answered, "rule:claims": accurate, "rule:consistency": consistent, "rule:promises": restrained, "rule:specific": specific, "rule:reasons": reasons, "rule:how_to": how_to, "rule:instructions": complete,
    "hybrid:discovery": discovery, "hybrid:reflected": reflected, "hybrid:courtesy": courtesy, "hybrid:details": used_details, "hybrid:acknowledged": acknowledged, "hybrid:options": options,
    "hybrid:next_step": next_step, "hybrid:timing": timing, "hybrid:easy": easy, "hybrid:linked": linked,
}


def by_rule(source: str, m: Material) -> Seen | None:
    return RULES[source](m) if source in RULES else None


# ---------------------------------------------------------------- 3. one yes/no question for the language model

PRODUCT_TOPICS = ("price", "authenticity", "wearing", "benefit", "availability", "suitability", "delivery")


def evidence(parameter: str, key: str, m: Material, window: list) -> list:
    """The team messages where a behaviour would show. The model is asked about these and they are cited as evidence."""
    ctx = m.ctx
    here = {l.ref for l in window}
    team = [l for l in ctx.team if l.ref in here]

    def replies(ref: str, most: int) -> list:
        return [l for l in ctx.team_after(ref) if l.ref in here][:most]

    def to_questions(questions: list[QuestionResult]) -> list:
        out = []
        for q in questions:
            told = ctx.by_ref.get(q.answer_ref or "")
            out += [told] if told and told.ref in here else replies(q.ref, 1)
        return out

    advised = [r for r in m.remedies if r.status == "recommended"]
    chosen: list = []
    if key == "concern_acknowledged":
        chosen = [l for r in m.concerns for l in replies(r, 1)]
    elif key == "concern_resolved":
        chosen = [l for r in m.concerns for l in replies(r, 2)]
    elif key == "no_guessing":
        chosen = to_questions([q for q in m.questions if language.topic(q.text) in PRODUCT_TOPICS])
    elif key == "direct":
        chosen = to_questions([q for q in m.questions if q.status != "unclear"])
    elif key == "on_topic":
        chosen = to_questions(m.questions) or [l for c in ctx.customer[:2] for l in replies(c.ref, 1)]
    elif key == "used_details":
        chosen = [l for ref, _ in ctx.customer_details.values() for l in replies(ref, 2)]
    elif parameter == "recommendation" and advised:
        chosen = [ctx.by_ref[r] for x in advised for r in (x.reason_refs or x.refs)[:1] if r in here]
    elif parameter == "recommendation":
        chosen = [ctx.by_ref[r] for r in ctx.suggestions if r in here]
    elif key == "addressed":
        chosen = [ctx.by_ref[r] for x in advised for r in x.refs[:1] if r in here]
    elif key in ("asked_or_restated", "explored", "reflected"):
        chosen = team[:3]
    elif parameter == "next_steps":
        chosen = team[-3:]
    if not chosen:  # clarity, tone and anything else: the messages that say the most
        chosen = sorted(team, key=lambda l: -len(l.text))[:3]
    unique = {l.ref: l for l in chosen}
    return sorted(unique.values(), key=lambda l: ctx.position(l.ref))[:4]

def from_odds(odds: dict[str, float], model: str = "") -> tuple[str, float]:
    yes_from, no_below = LIMITS.get(model, STANDARD)
    p = odds.get("yes", 0.5)
    if p >= yes_from:
        return "yes", round(p, 2)
    if p < no_below:
        return "no", round(1 - p, 2)
    return "partly", 0.55  # the model itself was undecided
