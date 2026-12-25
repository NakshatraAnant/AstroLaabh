"""Checks what a team member said against approved references.

Order of checks: structured facts first (exact comparison), then approved text (the model may only say whether
the reference supports or contradicts it). With no approved reference the result is "not verifiable" or
"requires expert review". It is never called false just because it could not be checked.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field, replace

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..domain import asks, language, slots
from ..domain import glossary as g
from ..domain.wording import short
from .prompts import Line

RATTI_IN_CARATS = 0.91  # the common trade conversion; printed in explanations when used
PRICE_TOLERANCE = 0.02
SINGLE_VALUE = {"finger", "day", "hand", "min_weight_ratti", "days", "treatment"}
WEARING = {"finger", "metal", "day", "hand", "time", "count"}
CHECKED = WEARING | {"origin", "treatment", "nature"}
NAMES = {"finger": "finger", "metal": "metal", "day": "wearing day", "hand": "hand", "time": "wearing time", "count": "number of repetitions", "days": "number of days", "price": "price",
         "certification": "certificate", "planet": "planet", "mantra": "mantra", "origin": "origin", "treatment": "treatment", "nature": "whether it is natural"}
_PLANET_LINK = re.compile(r"\b(?:stone|gem|gemstone|ratna|ratan)\b[^.?!]{0,15}\b(?:of|for|ka|ki)\b|\b(?:ka|ki)\s+(?:ratna|ratan|stone|gemstone)\b|ruled by|governed by|represents|linked (?:to|with)|associated with", re.IGNORECASE)
_OFFER = re.compile(r"\?|\bcan (?:we|you|i) (?:do|give|get)\b|budget", re.IGNORECASE)
_WORN = re.compile(r"wear|worn|pehn|pahen|pehen|dhaaran|dharan|ring|angoothi|jaap|mantra|finger|ungli|पहन|धारण", re.IGNORECASE)
_WORN_WHEN = re.compile(r"wear|worn|pehn|pahen|pehen|dhaaran|dharan|jaap|mantra|chant|finger|ungli|पहन|धारण|जाप|उंगली", re.IGNORECASE)
_CHANT = re.compile(r"jaap|japa\b|mantra|chant|जाप|मंत्र", re.IGNORECASE)
_ON_THE_BODY = re.compile(r"wear|worn|pehn|pahen|pehen|dhaaran|dharan|finger|ungli|\bring\b|angoothi|पहन|धारण|उंगली", re.IGNORECASE)
_ARRIVES = re.compile(r"\b(?:reach\w*|arriv\w*|receiv\w*|(?:get|have) (?:it|them|your)|with you|(?:working|business) days|mil (?:jay\w*|sakta)|mil(?:ega|egi|enge)|aa jay\w*)\b|मिल (?:जाए|जाये)|मिलेग|पहुँच|पहुंच|आ जाए", re.IGNORECASE)
_EFFECT = re.compile(r"\b(?:results?|effects?|asar|fayda|faayda|fark|farak|benefits?|changes?|improve\w*|naukri|job|shaadi|shadi|refund\w*)\b|असर|फायदा|परिणाम", re.IGNORECASE)
# "The workshop needs two days" says nothing about how long a parcel takes
_OTHER_WORK = re.compile(r"\b(?:workshop|repair\w*|resiz\w*|polish\w*|engrav\w*|test(?:ing|ed|s)?|lab|certificat\w*|making|craft\w*|tayy?ar|taiyar|ban(?:ne|ane|wane)|setting|inspect\w*)\b|मरम्मत|तैयार|बनने", re.IGNORECASE)
_CLAUSE = re.compile(r"[,;:]|\s(?:and|aur|but|lekin|then|phir)\s|और", re.IGNORECASE)
_DISCOUNT = re.compile(r"discount|\boff\b|kam kar|special price|offer price|छूट", re.IGNORECASE)
_NOT_THE_STONE = re.compile(r"^\s*(?:pack\w*|box|bill|invoice|price|certificate|concern|question|buyer|problem|time)", re.IGNORECASE)

# Statements in words that can only be compared with approved wording. Spotted by topic, quoted exactly as said.
_SPOT = [
    ("certification", re.compile(r"certificat\w*|certified|lab(?:oratory)? (?:report|test\w*)|सर्टिफिकेट", re.IGNORECASE)),
    ("returns", re.compile(r"\b(?:returns?|refund\w*|exchange|replacement|wapas)\b|वापस", re.IGNORECASE)),
    ("payment", re.compile(r"\b(?:discount|emi|cash on delivery|cod)\b|\b(?:\d+|five|ten|fifteen|twenty)\s*(?:%|percent) (?:off|discount)|free (?:shipping|delivery)|छूट", re.IGNORECASE)),
    ("benefit", re.compile(r"\b(?:good for|helps?|improves?|increases?|brings?|gives?|removes?|reduces?|attracts?|strengthens?|protects?|for (?:creativity|peace|success|wealth|health|love|confidence|focus|growth)|fayda|faayda|labh|shanti|samriddhi|tarakki|safalta|safal|dhan|sukh)\b|फायदा|लाभ|शांति|सफलता|तरक्की", re.IGNORECASE)),
]
_CHART = re.compile(r"\b(?:house|bhav|dasha|mahadasha|antardasha|dosha?|exalted|debilitated|retrograde|combust|weak|strong|afflicted|kamzor|kamjor|mazboot|neech|uchch|lagna|ascendant|transit|gochar|sade ?sati|conjunction|aspect\w*|chart|kundli|troubling|pressure|well placed|friendly|enemy)\b|भाव|दशा|दोष|कमज़ोर|कमजोर|कुंडली", re.IGNORECASE)
_REMEDY_WORD = re.compile(r"\b(?:stone|gem\w*|ratna|mantra|ring|puja|pooja|remed\w+|upay|pehn\w*|wear\w*)\b|रत्न|मंत्र|उपाय", re.IGNORECASE)


@dataclass(frozen=True)
class Fact:
    subject: str
    attribute: str
    values: tuple
    source_text: str
    location: str | None
    version_id: uuid.UUID | None
    title: str
    is_sample: bool = False


@dataclass(frozen=True)
class CatalogueItem:
    sku: str
    name: str
    gemstone: str | None
    price: float | None
    unit: str | None
    url: str | None
    attributes: dict
    version_id: uuid.UUID | None
    title: str
    is_sample: bool = False


@dataclass
class KnowledgeBase:
    facts: dict[tuple[str, str], list[Fact]] = field(default_factory=dict)
    products: dict[str, list[CatalogueItem]] = field(default_factory=dict)
    index: object | None = None
    versions: list[dict] = field(default_factory=list)

    def add(self, fact: Fact) -> None:
        self.facts.setdefault((fact.subject, fact.attribute), []).append(fact)

    @property
    def empty(self) -> bool:
        return not self.facts and not self.products


def load(session: Session) -> KnowledgeBase:
    """Only approved, unarchived versions are ever loaded."""
    import numpy as np

    from .retrieval import Entry, Index

    base = KnowledgeBase()
    versions = session.scalars(select(m.KnowledgeVersion).join(m.KnowledgeDocument).where(m.KnowledgeVersion.status == "approved", m.KnowledgeDocument.archived_at.is_(None))).all()
    by_id = {v.id: v for v in versions}
    if not by_id:
        base.index = Index([])
        return base
    base.versions = [{"id": str(v.id), "title": v.document.title, "version": v.version, "sample": v.document.is_sample} for v in versions]
    for f in session.scalars(select(m.ApprovedFact).where(m.ApprovedFact.version_id.in_(by_id))):
        v = by_id[f.version_id]
        base.add(Fact(f.subject, f.attribute, tuple(f.values), f.source_text, f.location, v.id, f"{v.document.title} (version {v.version})", v.document.is_sample))
    for p in session.scalars(select(m.Product).where(m.Product.version_id.in_(by_id))):
        v = by_id[p.version_id]
        if p.gemstone:
            base.products.setdefault(p.gemstone, []).append(CatalogueItem(p.sku, p.name, p.gemstone, p.price_inr, p.price_unit, p.url, p.attributes, v.id, f"{v.document.title} (version {v.version})", v.document.is_sample))
    entries = [
        Entry(c.id, c.version_id, by_id[c.version_id].document.title, by_id[c.version_id].document.category, c.heading, c.location, c.text,
              by_id[c.version_id].document.is_sample, np.frombuffer(c.embedding, dtype=np.float32) if c.embedding else None)
        for c in session.scalars(select(m.KnowledgeChunk).where(m.KnowledgeChunk.version_id.in_(by_id)).order_by(m.KnowledgeChunk.version_id, m.KnowledgeChunk.seq))
    ]
    base.index = Index(entries)
    return base


@dataclass
class ClaimDraft:
    ref: str
    statement: str
    topic: str
    subject: str | None = None
    attribute: str | None = None
    values: list = field(default_factory=list)
    stated: str | None = None
    either: bool = False  # alternatives offered in one sentence, for example silver or panchdhatu
    also: list[str] = field(default_factory=list)  # further messages with the same kind of statement


@dataclass
class ClaimResult:
    draft: ClaimDraft
    status: str
    explanation: str
    method: str
    source: Fact | None = None
    confidence: float | None = None

    @property
    def checkable(self) -> bool:
        """Counts towards accuracy. Promises are judged separately, so they are not counted twice."""
        return self.status in ("verified", "supported", "contradicted") and self.draft.topic != "promise"


def show(attribute: str, value) -> str:
    """A value as people write it: "Friday", "Ring finger", "5.25"."""
    if attribute in g.LABELS:
        return g.label(attribute, str(value))
    return f"{value:g}" if isinstance(value, float) else str(value)


def _sentence_at(text: str, offset: int) -> tuple[int, int]:
    """Start and end of the sentence around a position. A full stop inside a number does not end it."""
    start = max((m.end() for m in re.finditer(r"[.?!।\n](?!\d)", text) if m.end() <= offset), default=0)
    end = next((m.start() for m in re.finditer(r"[.?!।\n](?!\d)", text) if m.start() >= offset), len(text))
    return start, end


def subject_at(lines: list[Line], position: int, offset: int, window: int = 8, services: bool = False) -> str | None:
    """What a detail refers to: the gemstone (or service) named in the same sentence, else just before, else recently."""
    text = lines[position].text

    def named(t: str) -> list[tuple[str, int]]:
        found = [(k, start) for k, start, _ in g.find("gemstone", t)]
        if services:
            found += [(k, start) for k, start, _ in g.find("service", t)]
        return sorted(found, key=lambda x: x[1])

    here = named(text)
    low, high = _sentence_at(text, offset)
    same = [x for x in here if low <= x[1] < high]
    if same:
        before = [k for k, start in same if start <= offset]
        return before[-1] if before else same[0][0]
    if before := [k for k, start in here if start <= offset]:
        return before[-1]
    for back in range(position - 1, max(-1, position - window - 1), -1):
        found = list(dict.fromkeys(k for k, _ in named(lines[back].text)))
        if len(found) == 1:
            return found[0]
        if found:
            return None
    return here[0][0] if here else None


def _weight_for(lines: list[Line], i: int, found: list, offset: int) -> tuple[str, float] | None:
    """The weight a price belongs to: in the same sentence, else the only one in the message, else the one the customer just asked about."""
    weights = [s for s in found if s.attribute in ("weight_ratti", "weight_carat")]
    low, high = _sentence_at(lines[i].text, offset)
    same = [s for s in weights if low <= s.start < high]
    pick = min(same, key=lambda s: abs(s.start - offset)) if same else weights[0] if len(weights) == 1 else None
    if pick is None and not weights:
        for back in range(i - 1, max(-1, i - 4), -1):
            if lines[back].role == "customer":
                asked = [s for s in slots.extract(lines[back].text) if s.attribute in ("weight_ratti", "weight_carat")]
                if len({s.value for s in asked}) == 1:
                    pick = asked[0]
                    break
    return (pick.attribute.removeprefix("weight_"), float(pick.value)) if pick else None


def _other_work(sentence: str, start: int) -> bool:
    """Whether a number of days belongs to repairing, making or testing something and not to its way to the customer."""
    low = max((c.end() for c in _CLAUSE.finditer(sentence[:start])), default=0)
    after = _CLAUSE.search(sentence, start)
    clause = sentence[low:after.start() if after else len(sentence)]
    return bool(_OTHER_WORK.search(clause)) and not re.search(language.TOPICS["delivery"], clause, re.I) and not _ARRIVES.search(clause)


def _asked_price(lines: list[Line], i: int) -> bool:
    before = next((l for l in reversed(lines[:i]) if l.role == "customer"), None)
    return bool(before and any(a.key == "price" for part in asks.parts(before.text) for a in part.asks))


def from_rules(lines: list[Line]) -> list[ClaimDraft]:
    """Statements that can be compared exactly: price, origin, treatment, finger, metal, day, delivery time and so on."""
    drafts: list[ClaimDraft] = []
    for i, line in enumerate(lines):
        if line.role != "team":
            continue
        said = " ".join(line.text.split())
        found = slots.extract(line.text)
        if not any(s.attribute.startswith("price") for s in found) and _asked_price(lines, i) and (alone := slots.price_alone(line.text)):
            found = [*found, alone]
        asking = "?" in line.text and not re.search(r"[.!]\s", line.text)
        grouped: dict[tuple[str | None, str], list] = {}
        for s in found:
            if s.attribute not in CHECKED or asking:
                continue
            low, high = _sentence_at(line.text, s.start)
            sentence = line.text[low:high]
            if line.text[high:high + 1] == "?":
                continue  # asked, not stated
            if s.attribute == "nature" and _NOT_THE_STONE.match(line.text[s.start + len(s.text):]):
                continue
            if s.attribute in ("day", "time", "count") and not _WORN_WHEN.search(sentence):
                continue  # "I will call on Friday" is not a wearing instruction
            subject = subject_at(lines, i, s.start)
            if _CHANT.search(sentence) and not _ON_THE_BODY.search(sentence):
                if s.attribute != "count":
                    continue  # the approved day and time are for wearing the stone, not for chanting
                subject = _chanted_for(sentence)
                if subject is None:
                    continue
            grouped.setdefault((subject, s.attribute), []).append(s)
        for (subject, attribute), group in grouped.items():
            if subject is None and (attribute not in WEARING or not _WORN.search(line.text)):
                continue
            values = list(dict.fromkeys(s.value for s in group))
            topic = "wearing" if attribute in WEARING else "quality"
            drafts.append(ClaimDraft(line.ref, said, topic, subject, attribute, values, ", ".join(show(attribute, v) for v in values), either=len(values) > 1))
        for s in found:
            if s.attribute.startswith("price") and not (asking and _OFFER.search(line.text)):
                unit = s.attribute.removeprefix("price_per_") if s.attribute != "price" else None
                draft = ClaimDraft(line.ref, said, "price", subject_at(lines, i, s.start, services=True), "price", [float(s.value)], f"₹{s.value:,.0f}" + (f" per {unit}" if unit else ""))
                draft.values += [unit, None if unit else _weight_for(lines, i, found, s.start)]
                drafts.append(draft)
        for sentence in language.sentences(line.text):
            if sentence.endswith("?"):
                continue
            spread = re.search(r"(\w+)\s*(?:-|–|to|se)\s*(\w+)\s*(?:(?:working|business|kaam ?kaaji|kaam ke) )?(?:days?|din)\b", sentence, re.I)
            pair = [n for part in spread.groups() for n, _, _ in g.numbers(part + " days")][:2] if spread else []
            told = [s for s in slots.extract(sentence) if s.attribute == "days"]
            told = [s for s in told if not _other_work(sentence, s.start)]
            days = pair if len(pair) == 2 and told else [float(s.value) for s in told][:1]
            if not days:
                continue
            topic = "returns" if re.search(language.TOPICS["returns"], sentence, re.I) else "delivery" if re.search(language.TOPICS["delivery"], sentence, re.I) or (_ARRIVES.search(sentence) and not _EFFECT.search(sentence)) or _asked_delivery(lines, i) else None
            if topic:
                drafts.append(ClaimDraft(line.ref, sentence, topic, topic, "days", [float(d) for d in days], " to ".join(f"{d:g}" for d in days) + " days"))
        labs = list(dict.fromkeys(s.value for s in found if s.attribute == "certification"))
        if labs and not asking:
            drafts.append(ClaimDraft(line.ref, said, "certification", subject_at(lines, i, 10_000), "certification", labs, ", ".join(show("certification", v) for v in labs)))
        gems, planets = g.keys("gemstone", line.text), g.keys("planet", line.text)
        if len(gems) == 1 and len(planets) == 1 and _PLANET_LINK.search(line.text) and not asking:
            drafts.append(ClaimDraft(line.ref, said, "astrology", gems[0], "planet", planets, g.label("planet", planets[0])))
    return drafts


def _chanted_for(sentence: str) -> str | None:
    """A chant belongs to the stone or planet named with it, not to the stone that was talked about last."""
    stones, planets = g.keys("gemstone", sentence), g.keys("planet", sentence)
    return stones[0] if len(stones) == 1 else f"planet:{planets[0]}" if len(planets) == 1 and not stones else None


def _asked_delivery(lines: list[Line], i: int) -> bool:
    before = next((l for l in reversed(lines[:i]) if l.role == "customer"), None)
    return bool(before and re.search(language.TOPICS["delivery"], before.text, re.I))


def promises(lines: list[Line], risks: dict[str, list[language.Signal]], base: KnowledgeBase) -> list[ClaimResult]:
    """Risky statements (message -> what was found), compared with the approved policy on what may not be said."""
    out = []
    for line in lines:
        for s in risks.get(line.ref, []):
            facts = base.facts.get(("policy", s.kind), [])
            sentence = next((x for x in language.sentences(line.text) if s.match[:25].lower() in " ".join(x.split()).lower()), line.text)
            draft = ClaimDraft(line.ref, " ".join(sentence.split()), "promise", "policy", s.kind, [s.match], s.match)
            if facts:
                out.append(ClaimResult(draft, "contradicted", f"{s.title}. The approved policy does not allow this.", "rule", facts[0], 0.9))
            else:
                out.append(ClaimResult(draft, "requires_expert_review", f"{s.title}. No approved policy covers it, so a person should decide.", "rule", None, 0.9))
    return out


def from_wording(lines: list[Line], kind: str) -> list[ClaimDraft]:
    """Statements about certificates, returns, benefits and the chart. Quoted exactly; checked against approved text."""
    out: list[ClaimDraft] = []
    chart: list[tuple[str, str]] = []
    for i, line in enumerate(lines):
        if line.role != "team":
            continue
        risky = [s.match.lower()[:25] for s in language.team_risks(line.text)]
        for sentence in language.sentences(line.text):
            plain = " ".join(sentence.split())
            if sentence.endswith("?") or len(plain) < 12 or any(r in plain.lower() for r in risky):
                continue
            if g.keys("planet", plain) and _CHART.search(plain):
                chart.append((line.ref, plain))
                continue
            for topic, pattern in _SPOT:
                if not pattern.search(language.NO_WISH_TO_RETURN.sub(" ", plain)):
                    continue
                if topic != "benefit" and (language.NEXT_STEP.search(plain) or language.TIMING.search(plain)) and not re.search(r"\b(?:every|all|each|always|har|sabhi)\b", plain, re.I):
                    break  # "I will send the certificate today" is a promise to act, tracked as a follow-up
                subject = next(iter(g.keys("gemstone", plain)), None)
                if topic == "benefit":
                    if not subject and not (_REMEDY_WORD.search(plain) and subject_at(lines, i, 0)):
                        break
                    subject = subject or subject_at(lines, i, 0)
                out.append(ClaimDraft(line.ref, short(plain, 300), topic, subject))
                break
    if chart:
        example = short(chart[0][1], 90)
        text = example if len(chart) == 1 else f"{len(chart)} statements about the chart, for example “{example}”"
        refs = list(dict.fromkeys(r for r, _ in chart))
        out.append(ClaimDraft(refs[0], text, "astrology", None, "chart", also=refs[1:]))
    return out


def check(draft: ClaimDraft, base: KnowledgeBase) -> ClaimResult:
    name = NAMES.get(draft.attribute or "", draft.attribute or "statement")
    if draft.attribute == "price":
        return _check_price(draft, base)
    if draft.subject is None:
        return ClaimResult(draft, "insufficient_context", f"It is not clear which gemstone this {name} refers to, so it was not checked.", "none")
    if draft.subject.startswith("planet:"):
        planet = draft.subject.removeprefix("planet:")
        stones = sorted({s for (s, a), found in base.facts.items() if a == "planet" and any(planet in f.values for f in found)})
        if len(stones) != 1:
            return ClaimResult(draft, "not_verifiable", f"No approved reference gives the {name} for {g.label('planet', planet)}.", "none")
        draft = replace(draft, subject=stones[0])
    subject = draft.subject
    facts = base.facts.get((subject, draft.attribute), [])
    if not facts and draft.attribute == "certification":
        facts = base.facts.get(("certification", "certification"), [])
    if not facts:
        return ClaimResult(draft, "not_verifiable", f"No approved reference gives the {name} for {g.subject_label(subject)}.", "none")
    fact = next((f for f in facts if any(v in f.values for v in draft.values)), facts[0])
    approved = list(dict.fromkeys(v for f in facts for v in f.values))
    if draft.attribute == "days":
        low, high = min(map(float, approved)), max(map(float, approved))
        good = all(low <= v <= high for v in draft.values) if len(approved) > 1 else draft.values[-1] == high
        expected = f"{low:g} to {high:g} days" if low != high else f"{high:g} days"
    else:
        matched = [v for v in draft.values if v in approved]
        good = bool(matched) if draft.either else len(matched) == len(draft.values)
        expected = " or ".join(show(draft.attribute, v) for v in approved)
        if draft.either and matched and len(matched) < len(draft.values):
            odd = ", ".join(show(draft.attribute, v) for v in draft.values if v not in approved)
            return ClaimResult(draft, "contradicted", f"The approved reference gives {expected}. It does not include {odd}.", "structured", fact, 0.9)
    if good:
        return ClaimResult(draft, "verified", f"Matches the approved reference: {expected}.", "structured", fact, 0.95)
    return ClaimResult(draft, "contradicted", f"Said {draft.stated}; the approved reference gives {expected}.", "structured", fact, 0.95)


def _check_price(draft: ClaimDraft, base: KnowledgeBase) -> ClaimResult:
    amount, unit, weight = draft.values[0], draft.values[1], draft.values[2]
    if draft.subject is None:
        return ClaimResult(draft, "insufficient_context", "It is not clear which product this price is for, so it was not checked.", "none")
    label = g.subject_label(draft.subject)
    priced = [p for p in base.products.get(draft.subject, []) if p.price]
    if not priced:
        return ClaimResult(draft, "not_verifiable", f"The approved catalogue has no price for {label}.", "none")

    def source(p: CatalogueItem) -> Fact:
        return Fact(draft.subject, "price", (p.price,), f"{p.name} ({p.sku}): ₹{p.price:,.0f}" + (f" per {p.unit}" if p.unit in ("ratti", "carat") else ""), None, p.version_id, p.title, p.is_sample)

    def compare(options: list[tuple[float, CatalogueItem]], what: str) -> ClaimResult:
        expected, best = min(options, key=lambda x: abs(x[0] - amount))
        if abs(expected - amount) <= PRICE_TOLERANCE * expected:
            return ClaimResult(draft, "verified", f"Matches the approved price of {best.name}: ₹{expected:,.0f}.", "structured", source(best), 0.95)
        if _DISCOUNT.search(draft.statement):
            return ClaimResult(draft, "not_verifiable", f"The approved price of {what} is ₹{expected:,.0f}. A discount was mentioned, so check that ₹{amount:,.0f} was allowed.", "structured", source(best), 0.8)
        return ClaimResult(draft, "contradicted", f"Said ₹{amount:,.0f}; the approved price of {what} is ₹{expected:,.0f}.", "structured", source(best), 0.95)

    by_weight = [p for p in priced if p.unit in ("ratti", "carat")]
    pieces = [p for p in priced if p not in by_weight]
    if unit in ("ratti", "carat"):
        rates = [(p.price if p.unit == unit else p.price * RATTI_IN_CARATS if unit == "ratti" else p.price / RATTI_IN_CARATS, p) for p in by_weight]
        if rates:
            return compare(rates, f"{label} per {unit}")
        return ClaimResult(draft, "insufficient_context", f"The approved catalogue lists {label} by piece, not per {unit}, so this rate could not be checked.", "none")
    if weight:
        ratti = weight[1] if weight[0] == "ratti" else weight[1] / RATTI_IN_CARATS
        same = [(p.price, p) for p in pieces if abs(float(p.attributes.get("weight_ratti") or -1) - ratti) < 0.03]
        if same:
            return compare(same, f"the {weight[1]:g} {weight[0]} {label}")
        if by_weight:
            return compare([(p.price * (ratti if p.unit == "ratti" else ratti * RATTI_IN_CARATS), p) for p in by_weight], f"{weight[1]:g} {weight[0]} of {label}")
        listed = sorted({float(p.attributes["weight_ratti"]) for p in pieces if p.attributes.get("weight_ratti")})
        if listed:
            return ClaimResult(draft, "not_verifiable", f"The approved catalogue has no {weight[1]:g} {weight[0]} {label}. It lists {', '.join(f'{w:g}' for w in listed)} ratti.", "structured", source(pieces[0]), 0.9)
    exact = [(p.price, p) for p in pieces if abs(p.price - amount) <= PRICE_TOLERANCE * p.price]
    if exact:
        return compare(exact, label)
    if len(pieces) == 1:
        return compare([(pieces[0].price, pieces[0])], pieces[0].name)
    if not pieces:
        return ClaimResult(draft, "insufficient_context", f"{label} is priced by weight and the weight was not stated, so this total could not be checked.", "none")
    prices = [p.price for p in pieces]
    return ClaimResult(draft, "not_verifiable", f"The weight was not stated and ₹{amount:,.0f} matches no listed {label} (₹{min(prices):,.0f} to ₹{max(prices):,.0f}). Confirm which piece was meant.", "structured", source(pieces[0]), 0.8)


_CONNECTING = {g.fold(w) for w in "not no once after before if can has have been was will do does you your our we us they then than so only also all any every each per about when who which nahi nahin baad pehle agar bhi har jo ho hota hoti jaaye jaata milta milega".split()}


def best_sentence(statement: str, passage: str, room: int = 480) -> tuple[str, str]:
    """The sentence of an approved passage that is closest to the statement, and that sentence with its neighbours.

    The first is shown as the source, so it is short and exact. The second is what the model reads, because a sentence
    alone can be misleading: "arranges a full refund" means something else without "if a parcel arrives damaged"."""
    from .retrieval import terms

    options: list[str] = []
    for sentence in language.sentences(passage):
        if options and options[-1].endswith("?"):
            options[-1] += " " + sentence  # a question without its answer says nothing
        else:
            options.append(sentence)
    if not options:
        return passage, passage[:room]
    wanted = [t for t in dict.fromkeys(terms(statement)) if t not in _CONNECTING]

    def shared(option: str) -> float:
        there = set(terms(option))
        starts = {t[:5] for t in there if len(t) >= 5}
        return sum(1 if t in there else 0.8 if len(t) >= 5 and t[:5] in starts else 0 for t in wanted)

    at = max(range(len(options)), key=lambda i: (shared(options[i]), -len(options[i])))
    first = last = at
    while True:
        size = sum(len(o) + 1 for o in options[first:last + 1])
        if last + 1 < len(options) and size + len(options[last + 1]) <= room:
            last += 1
        elif first > 0 and size + len(options[first - 1]) <= room:
            first -= 1
        else:
            return options[at], " ".join(options[first:last + 1])


NEEDS_EXPERT = {"benefit", "astrology"}


# The most likely answer counts from this certainty on. In the development pairs the right answer had at least 0.46 and a wrong one never more than 0.25.
# The same question gives values up to 0.2 apart on different processors, so the limit lies between the two and not close to either.
SURE = 0.45


def _other_details(statement: str, passage: str) -> bool:
    """A number or a planet in the statement that the approved passage does not contain. Then it cannot say the same."""
    numbers = lambda text: {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}  # noqa: E731
    return bool(numbers(statement) - numbers(passage) or set(g.keys("planet", statement)) - set(g.keys("planet", passage)))


_POLICIES = [re.compile(p, re.IGNORECASE) for p in (
    r"\breturn\w*|\bwapas\w*|\bvapas\w*|वापस|रिटर्न", r"\brefund\w*|\bmoney back\b|रिफंड", r"\bexchang\w*|\breplac\w*|\bbadal\w*|एक्सचेंज|बदल", r"\bcod\b|\bcash on delivery\b", r"\binstal\w+|\bemi\b|\bkist\w*|किस्त", r"\bcertificat\w*|\blab report\w*|सर्टिफिकेट")]
_NO = re.compile(r"\b(?:no|not|never|cannot|can'?t|don'?t|won'?t|doesn'?t|isn'?t|nahi|nahin|nai|mat|without|bina)\b|नहीं|नही", re.IGNORECASE)
_ABOUT_MONEY = re.compile(r"\b(?:charges?|fees?|extra|cost|paise|paisa|problem|issue|dikkat|tension|worry)\b", re.IGNORECASE)  # "no charge for the certificate" is no refusal
_ON_CONDITION = re.compile(r"\b(?:if|after|once|unless|until|except|only|within|when|worn|used|opened|custom\w*|made to order|agar|baad|pehn\w*|pehen\w*|pahan\w*|sirf|jab)\b|अगर|बाद|सिर्फ|\d", re.IGNORECASE)


def _opposite(statement: str, passage: str) -> bool:
    """One says no without any condition where the other says yes: "Return nahi hota" and "Gemstones can be returned within 7 days"."""
    for policy in _POLICIES:
        told = next((s for s in language.sentences(statement) if policy.search(s)), None)
        approved = next((s for s in language.sentences(passage) if policy.search(s)), None)
        if not told or not approved or bool(_NO.search(told)) == bool(_NO.search(approved)):
            continue
        denied = told if _NO.search(told) else approved
        near = any(len(denied[min(a.end(), b.end()):max(a.start(), b.start())].split()) <= 2 for a in policy.finditer(denied) for b in _NO.finditer(denied))
        if near and not _ON_CONDITION.search(denied) and not _ABOUT_MONEY.search(denied):
            return True
    return False


def from_text(draft: ClaimDraft, odds: dict[str, float] | None, fact: Fact | None, around: str = "") -> ClaimResult:
    """Result for a statement compared with an approved passage by the model, or with nothing at all."""
    odds = odds or {}
    other = bool(fact) and _other_details(draft.statement, around or fact.source_text)
    answer = max(odds, key=odds.get) if fact and odds and max(odds.values()) >= SURE else None
    if answer == "supports" and not other:
        return ClaimResult(draft, "supported", "An approved reference says the same.", "text", fact, odds["supports"])
    leans = odds.get("contradicts", 0)
    if answer == "contradicts" or (fact and leans >= 0.2 and leans > odds.get("supports", 0) and _opposite(draft.statement, fact.source_text)):
        return ClaimResult(draft, "contradicted", "An approved reference appears to say otherwise. Please confirm.", "text", fact, odds["contradicts"])
    if fact and odds and odds.get("unrelated", 0) < 0.5:
        why = "An approved reference deals with this, but with other details. Please compare them." if other else "An approved reference deals with this, but it is not clear whether it says the same. Please compare them."
        return ClaimResult(draft, "requires_expert_review" if draft.topic in NEEDS_EXPERT else "not_verifiable", why, "text", fact)
    if fact and not odds:
        return ClaimResult(draft, "requires_expert_review" if draft.topic in NEEDS_EXPERT else "not_verifiable", "Not compared automatically. The approved passage closest to it is shown, so please compare them.", "text", fact)
    if draft.attribute == "chart":
        return ClaimResult(draft, "requires_expert_review", "Chart interpretations cannot be checked against a document. A senior astrologer should review them.", "none")
    if draft.topic in NEEDS_EXPERT:
        return ClaimResult(draft, "requires_expert_review", "This is an astrological or benefit statement that no approved reference covers. A senior astrologer should review it.", "none")
    return ClaimResult(draft, "not_verifiable", "No approved reference covers this statement.", "none")


def contradictions(lines: list[Line]) -> list[dict]:
    """The same detail given two different ways in different messages, for example middle finger, then ring finger."""
    seen: dict[tuple[str, str], list[tuple[str, set, str]]] = {}
    for draft in from_rules(lines):
        if draft.subject and draft.attribute in SINGLE_VALUE | {"metal"}:
            seen.setdefault((draft.subject, draft.attribute), []).append((draft.ref, set(draft.values), draft.stated or ""))
    out = []
    for (subject, attribute), mentions in seen.items():
        for i, (ref, values, stated) in enumerate(mentions):
            clash = next(((r, s) for r, v, s in mentions[i + 1:] if not (v & values)), None)
            if clash:
                out.append({"subject": subject, "attribute": attribute, "refs": [ref, clash[0]], "values": [stated, clash[1]]})
                break
    return out
