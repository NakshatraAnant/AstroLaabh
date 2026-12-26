"""The analysis pipeline: lines of a conversation in, evidence-backed findings out.

Rules read everything that wording can settle. The language model answers short questions about the rest, always
with the message it relies on. Arithmetic turns the answers into scores. This module has no database access, so
the same code runs in production, in tests and in the quality benchmark.
"""
from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from ..domain import asks, language, scoring, slots
from ..domain import glossary as g
from ..domain.wording import many, neutral, short
from . import behaviours, consultation, llm, prompts, signals, verification
from .behaviours import Material, Seen, conflict_text
from .context import Context, QuestionResult
from .llm import Chat, count_tokens
from .prompts import Line
from .verification import ClaimDraft, ClaimResult, Fact, KnowledgeBase

log = logging.getLogger("astro.analysis")
Progress = Callable[[int, str], None]
WINDOW_TOKENS = 5200
PATIENCE = 600  # so many more, to wait for the customer to speak
NEAREST = 6  # references looked at for one statement
ANSWERED_FROM, UNANSWERED_BELOW = 0.60, 0.50  # average of both wordings, where a partial answer counts half
MOST_PARTS = 4  # a message with more open questions than this is judged as a whole
REMEDY_FROM = 0.60  # below this the model is not sure enough to call a remedy recommended or advised against


@dataclass
class FindingDraft:
    category: str  # risk | opportunity
    kind: str
    severity: str
    title: str
    explanation: str
    refs: list[str]


@dataclass
class FollowUpDraft:
    kind: str
    title: str
    detail: str
    priority: str
    refs: list[str]
    due_hours: int | None = None


@dataclass
class Draft:
    facts: dict
    questions: list[QuestionResult]
    claims: list[ClaimResult]
    parameters: list[scoring.ParameterResult]
    overall: scoring.Overall
    findings: list[FindingDraft]
    follow_ups: list[FollowUpDraft]
    limits: list[dict]
    attention: list[str]
    confidence: float | None
    remedies: list[consultation.Remedy] = field(default_factory=list)
    customer_report: dict | None = None
    usage: dict = field(default_factory=dict)
    timings: dict = field(default_factory=dict)
    rules_only: bool = False
    answers: list[dict] = field(default_factory=list)  # what the model was asked and how sure it was, for measuring


class Reader:
    """Asks the model about the right part of a conversation. Long conversations are read in overlapping parts."""

    def __init__(self, lines: list[Line], kind: str, model_file: str | None, enabled: bool = True):
        self.kind, self.enabled = kind, enabled
        self.windows = _windows(lines) if enabled else [lines]
        self.system = prompts.system(kind)
        self._openings = [prompts.opening(w, kind) for w in self.windows]
        self.model, self.name = model_file, llm.name_of(model_file or llm.standard())
        self._chat: tuple[int, Chat] | None = None
        self.usage = {"prompt_tokens": 0, "output_tokens": 0, "seconds": 0.0, "calls": 0}
        self.answers: list[dict] = []

    def ask(self, task: prompts.Task, window: int = 0):
        if not self.enabled:
            return None
        if self._chat is None or self._chat[0] != window:
            self._chat = (window, Chat(self.system, self._openings[window], self.model))
        chat = self._chat[1]
        before = dict(chat.usage)
        try:
            reply = chat.ask(task)
            told = {"odds": {k: round(v, 3) for k, v in reply.odds.items()}} if reply.odds else {"text": reply.raw}
            self.answers.append({"task": task.name, "about": task.about, **told})
            return reply
        finally:
            for key in self.usage:
                self.usage[key] = round(self.usage[key] + chat.usage[key] - before[key], 1)

    def window_of(self, ref: str) -> int:
        return next((i for i, w in enumerate(self.windows) if any(l.ref == ref for l in w)), 0)


def analyse(lines: list[Line], kind: str, rubric: dict, base: KnowledgeBase, *, quality: dict | None = None, model_file: str | None = None,
            progress: Progress = lambda p, s: None, use_model: bool = True) -> Draft:
    """kind: sales | support | consultation. use_model=False runs only the rules, and the result says so."""
    started = time.monotonic()
    lines = [l for l in lines if l.role != "system" and "deleted" not in l.flags]
    quality = quality or {}
    ctx = Context(lines, kind, quality, bool(quality.get("starts_mid_conversation")), bool(quality.get("ends_mid_conversation")))
    reader = Reader(lines, kind, model_file, use_model and bool(lines))
    many = len(reader.windows) > 1

    progress(3, "Finding approved references")
    statements = _references(ctx, base)  # before the language model starts, so the two never need memory together
    progress(5, "Reading the conversation")
    signals.read(ctx, reader)
    facts = _facts(ctx, reader, lambda done, total: progress(15 + int(25 * done / total), "Finding what was discussed" + (f" (part {min(done * len(reader.windows) // total + 1, len(reader.windows))} of {len(reader.windows)})" if many else "")))
    progress(40, "Checking customer questions")
    questions = _questions(ctx, reader)
    remedies: list[consultation.Remedy] = []
    if kind == "consultation":
        progress(50, "Listing remedies discussed")
        remedies = consultation.find_remedies(lines, _remedy_asker(reader) if use_model else None, consultation.approved_mantras(base))
        facts["remedies"] = [r.as_dict() for r in remedies]
        if not facts.get("observations"):
            facts["observations"] = consultation.chart_statements(lines)
    progress(60, "Verifying statements against approved references")
    claims = _verify(ctx, base, reader, statements)
    conflicts = verification.contradictions(lines)
    material = Material(ctx, questions, claims, conflicts, remedies, ctx.concerns)
    progress(72, "Checking behaviours against the rubric")
    facts["readable_share"] = readable = round(sum(l.role != "unknown" and (1.0 if l.confidence is None else l.confidence) >= 0.6 for l in lines) / len(lines), 2) if lines else 1.0
    parameters = _score(rubric, material, reader, readable)
    overall = scoring.score_overall(parameters, rubric, readable)
    progress(95, "Preparing findings and follow-ups")
    findings = _findings(ctx, questions, claims, conflicts, facts, remedies, parameters, reader)
    follow_ups = _follow_ups(ctx, questions, claims, findings, facts, conflicts)
    known = [p.confidence for p in parameters if p.confidence is not None]
    draft = Draft(facts, questions, claims, parameters, overall, findings, follow_ups, _limits(ctx, overall, use_model), _attention(findings, overall), round(sum(known) / len(known), 2) if known else None, remedies, usage=reader.usage, rules_only=not use_model)
    draft.answers = reader.answers
    if kind == "consultation":
        draft.customer_report = consultation.customer_report(facts, remedies, lines, base, conflicts)
    draft.timings = {"total_seconds": round(time.monotonic() - started, 1), "model_seconds": reader.usage["seconds"], "model_calls": reader.usage["calls"], "parts": len(reader.windows)}
    return draft


# ---------------------------------------------------------------- input handling

def _windows(lines: list[Line]) -> list[list[Line]]:
    """Splits very long conversations where the customer speaks, repeating a few lines so context carries over. In a long speech
    of one person that place never comes, so then it splits between two messages."""
    if sum(len(l.text) for l in lines) < WINDOW_TOKENS:  # a token is never shorter than one character
        return [lines]
    out, current, size = [], [], 0
    for line in lines:
        cost = count_tokens(line.text) + 8
        if current and size + cost > WINDOW_TOKENS + (0 if line.role == "customer" else PATIENCE):
            out.append(current)
            again, size = [], 0
            for before in reversed(current[-4:]):
                size += count_tokens(before.text) + 8
                if size > WINDOW_TOKENS // 4:
                    break
                again.insert(0, before)
            current = again
            size = sum(count_tokens(l.text) + 8 for l in current)
        current.append(line)
        size += cost
    if current:
        out.append(current)
    return out or [lines]


def _valid(refs, ctx: Context, roles: tuple[str, ...] | None = None) -> list[str]:
    by = ctx.by_ref
    return [r for r in dict.fromkeys(refs or []) if r in by and (roles is None or by[r].role in roles)]


def _faithful(text: str | None, refs: list[str], ctx: Context) -> bool:
    """Numbers and gemstones the model wrote must also be in the messages it points to."""
    return not consultation.unsupported_details(text or "", [ctx.by_ref[r].text for r in refs])


def _without(text: str, missing: list[str]) -> str:
    """Removes sentences containing details that cannot be found in the conversation."""
    kept = [s for s in language.sentences(text) if not any(m.lower() in s.lower() for m in missing)]
    return " ".join(kept).strip()


# ---------------------------------------------------------------- facts

_CAME_FOR = re.compile(r"The customer (?:came|sought|is seeking|was seeking|contacted|reached out|approached|(?:wants|wanted) to (?:buy|purchase))\b", re.IGNORECASE)


def _adds(text: str, already: str | None) -> bool:
    """Whether a later part of a long talk brings new topics, and does not only repeat the worries named before."""
    if not already:
        return True
    old, new = ({w.rstrip("s") for w in _meaning(t)} - {"you", "your", "came", "talk", "talked", "worrie", "worry", "concern", "regarding", "also"} for t in (already, text))
    return len(new & old) < len(new) / 2


def _facts(ctx: Context, reader: Reader, tick) -> dict:
    facts: dict = {"summary": ""}
    extra = (prompts.overview(),) if ctx.kind == "consultation" else ()
    plan = [(w, task) for w, window in enumerate(reader.windows) for task in (prompts.summary(ctx.kind), *extra, *prompts.fact_tasks(window, ctx.kind))] if reader.enabled else []
    said, points = [l.text for l in ctx.lines], []
    for done, (window, task) in enumerate(plan):
        tick(done, len(plan) + 1)
        reply = reader.ask(task, window)
        if task.name == "summary":
            text = neutral(reply.data["text"])
            missing = consultation.unsupported_details(text, said)
            text = _without(text, missing) if missing else text
            if window:  # a later part of a long talk cannot show why the customer came
                text = " ".join(s for s in language.sentences(text) if not _CAME_FOR.match(s.strip()))
            facts["summary"] = f"{facts['summary']} {text}".strip()
            continue
        if task.name == "overview":
            if consultation.allowed_overview(reply.data["text"], said) and _adds(reply.data["text"], facts.get("overview")):
                also = reply.data["text"].replace(prompts.OVERVIEW, "You also talked about", 1) if facts.get("overview") else reply.data["text"]
                facts["overview"] = f"{facts.get('overview', '')} {also}".strip()
            continue
        kept = facts.setdefault(task.name, [])
        for item in reply.data["items"]:
            refs = _valid(item["refs"], ctx)
            text = neutral(item["text"].strip(" ."))
            if refs and text and _faithful(text, refs, ctx) and not _echo(text) and (point := _new_point(points, text, refs)):
                kept.append(point)
    if reader.enabled and ctx.customer:
        reply = reader.ask(prompts.mood(), len(reader.windows) - 1)
        facts["sentiment"] = {"label": reply.data["answer"], "confidence": reply.confidence(reply.data["answer"]), "basis": "inferred"}
    if ctx.kind == "consultation" and not facts.get("overview") and (topics := [c["text"] for c in facts.get("concerns", []) if consultation.allowed_overview(c["text"], said)]):
        facts["overview"] = "You talked about these topics: " + "; ".join(x if x[:2].isupper() else x[0].lower() + x[1:] for x in topics) + "."
    if ctx.kind != "consultation":
        needs = facts.pop("needs", None) or []
        facts["requirement"] = needs[0] if needs else None
        facts["other_needs"] = needs[1:]
        facts["budget"] = _budget(ctx)
        facts["recommendations"] = _quotes([ctx.by_ref[r] for r in ctx.suggestions], language.recommends)
    facts["products"] = _products(ctx)
    facts["interest"] = _quotes(ctx.customer, language.purchase_interest)
    worries = [ctx.by_ref[r] for r in ctx.concerns]
    facts["objections"] = [q for l in worries for q in (_quotes([l], language.CONCERN) or _quotes([l], lambda s: True))][:5]
    facts["commitments"] = _promises(ctx.team)
    facts["customer_commitments"] = _promises(ctx.customer)
    facts["next_steps"] = _next_steps(ctx)
    return facts


_CHANNEL = re.compile(r"\b(?:whats ?app|e-?mail|sms|in writing|call you|link)\b", re.IGNORECASE)


def _promises(lines: list[Line], most: int = 8) -> list[dict]:
    """What was promised, in the order it was said. When there is too much of it, promises with a time or a way to deliver them come first."""
    found = _quotes(lines, language.is_commitment, len(lines))
    first = sorted(found, key=lambda q: not (language.TIMING.search(q["text"]) or _CHANNEL.search(q["text"])))[:most]
    return [q for q in found if q in first]


_PROMISING = frozenset("i we you your our my team will shall can also yes ok okay sure please hum main mai aap aapko hai".split())  # in every promise, whatever it is about


def _once(promised: list[dict]) -> list[dict]:
    """The same promise made twice is followed up once, in its fuller wording. What has a date comes first, because it can be late."""
    kept: list[dict] = []
    for p in sorted(promised, key=lambda q: -len(q["text"])):
        words = {w.rstrip("s") for w in _meaning(p["text"]) if w not in _PROMISING}
        same = next((k for k in kept if len(words) > 1 and len(words & k["words"]) >= 0.7 * len(words)), None)
        if same:
            same["refs"] = list(dict.fromkeys([*p["refs"], *same["refs"]]))
        else:
            kept.append({**p, "words": words, "at": promised.index(p)})
    return sorted(kept, key=lambda k: (not language.TIMING.search(k["text"]), k["at"]))


def _next_steps(ctx: Context, most: int = 6) -> list[dict]:
    """The steps named at the end, each sentence by itself. An astrologer also says there what the customer should do."""
    planned, tasks = [], []
    for at, l in enumerate(ctx.closing(4)):
        for s in (" ".join(s.split()) for s in language.sentences(l.text)):
            if not language.only_announces(s) and (step := language.is_next_step(s)) or ctx.kind == "consultation" and language.is_task(s):
                (planned if step else tasks).append((at, {"text": short(s, 300), "refs": [l.ref], "basis": "quoted"}))
    kept = (planned[-most:] + tasks)[:most]
    return [q for _, q in sorted(kept, key=lambda x: x[0])]


_SMALL_WORDS = frozenset("a an the and or of for in on at to is are was were be been being has have had with about their they them customer customers s its it that this who which very own since from by".split())


def _meaning(text: str) -> set[str]:
    """The words that carry the meaning, with numbers as digits, so that "four years" equals "4 years"."""
    parts, last = [], 0
    for value, start, end in g.numbers(text):
        parts += [text[last:start], f" {value:g} "]
        last = end
    found = (w.strip(".") for w in re.findall(r"[\w.]+", ("".join(parts) + text[last:]).lower().replace("’", " ").replace("'", " ")))
    return {w for w in found if w and w not in _SMALL_WORDS}


def _new_point(points: list[dict], text: str, refs: list[str]) -> dict | None:
    """None when the same thing is already listed. The fuller wording is kept, and both places are cited."""
    words = _meaning(text)
    for p in points:
        have = _meaning(p["text"])
        few = min(len(words), len(have))
        if words == have or (few > 1 and len(words & have) >= 0.8 * few):
            if len(words) > len(have):
                p["text"] = text[0].upper() + text[1:]
            p["refs"] = list(dict.fromkeys([*p["refs"], *refs]))[:4]
            return None
    points.append({"text": text[0].upper() + text[1:], "refs": refs, "basis": "inferred"})
    return points[-1]


def _quotes(lines: list[Line], found, most: int = 5) -> list[dict]:
    """The sentences that match, word for word. These are facts someone said, not interpretations."""
    test = found if callable(found) else found.search
    out = []
    for l in lines:
        said = [" ".join(s.split()) for s in language.sentences(l.text) if test(s)]
        if said:
            out.append({"text": short(" ".join(said)), "refs": [l.ref], "basis": "quoted"})
    return out[:most]


_EXAMPLES = ("no promotion for four years", "works in a bank", "mercury is weak in the second house", "speak again after one month", "an emerald for their daughter", "delivery before a wedding", "afraid the stone is fake", "send photos tomorrow", "5 ratti emerald")


def _echo(text: str) -> bool:
    """A small model sometimes repeats the example from the question instead of answering."""
    return text.lower().strip(" .") in _EXAMPLES


def _budget(ctx: Context) -> dict | None:
    for l in ctx.customer:
        money = [s for s in slots.extract(l.text) if s.attribute == "price"]
        if re.search(r"budget|बजट", l.text, re.IGNORECASE):
            near = money or [s for s in (slots.Slot("price", v, l.text[a:b], a) for v, a, b in g.numbers(l.text)) if s.value >= 500]
            if near:
                return {"text": f"Budget around ₹{float(near[-1].value):,.0f}", "amount": float(near[-1].value), "refs": [l.ref]}
    return None


def _products(ctx: Context) -> list[dict]:
    """Gemstones named by either side, with who raised them first."""
    found: dict[str, dict] = {}
    for l in ctx.lines:
        for key in g.keys("gemstone", l.text):
            entry = found.setdefault(key, {"key": key, "text": g.label("gemstone", key), "first_by": l.role, "refs": []})
            entry["refs"].append(l.ref)
    return [{**v, "refs": v["refs"][:6]} for v in found.values()]


# ---------------------------------------------------------------- questions, remedies, claims

def _questions(ctx: Context, reader: Reader) -> list[QuestionResult]:
    out: list[QuestionResult] = []
    still_open: list[asks.Ask] = []
    for line in ctx.customer:
        parts = asks.parts(line.text)
        if not parts:
            continue
        if _illegible(line.text):
            out.append(QuestionResult(line.ref, short(line.text), "other", "unclear", None, "The question itself could not be understood."))
            continue
        later = ctx.team_after(line.ref)
        text = short(" ".join(dict.fromkeys(p.sentence for p in parts)))
        result = QuestionResult(line.ref, text, language.topic(text), "unclear", None)
        out.append(result)
        if not later:
            result.note = "No reply follows this in the material provided. One may have been sent later."
            continue
        found = asks.judge(parts, later, still_open)
        still_open = found.open_asks or still_open
        result.missing = tuple(found.missing)
        if found.status != "answered" and len(parts) == 1 and (taken_up := _taken_up(line, later)):
            result.status, result.answer_ref, result.confidence, result.missing = "answered", taken_up.ref, 0.85, ()
        elif found.status:
            result.status, result.answer_ref, result.confidence = found.status, found.ref, 0.9
        elif reader.enabled:
            _ask_about(result, line, later, found, len(parts), reader, ctx.kind)
        else:
            result.note = "This needs the language model or a person to judge."
        if result.status == "partly" and result.missing:
            result.note = f"Not answered: {', '.join(result.missing)}."
        if result.status == "unanswered" and _maybe_unheard(ctx, line.ref):
            result.status, result.note = "unclear", "Some later messages have no known speaker, so this could not be judged."
    return out


def _maybe_unheard(ctx: Context, ref: str) -> bool:
    """Whether the answer may be in what an unknown voice said: soon after the question, or because many of the later messages have no known speaker."""
    later = ctx.lines[ctx.position(ref) + 1:]
    unknown = [l for l in later if l.role == "unknown"]
    return any(l in unknown for l in later[:8]) or len(unknown) > len(later) / 10


def _illegible(text: str) -> bool:
    """Too little of a message was understood to know what was asked."""
    rest = re.sub(r"\[[^\]]*\]", " ", text)
    return rest != text and len(re.findall(r"[^\W\d_]{2,}", rest)) < 3


def _ask_about(result: QuestionResult, line: Line, later: list[Line], found: asks.Judgement, parts: int, reader: Reader, kind: str) -> None:
    """Lets the model judge what the rules could not. Several questions in one message are judged one by one."""
    window = reader.window_of(line.ref)
    later = _likely_answers(line, later)
    if len(found.undecided) > MOST_PARTS:
        found.undecided, parts = [asks.Part(line.text)], 1
    several = parts > 1
    worth, open_parts = float(found.given), []
    sure = []
    for part in found.undecided:
        odds = [reader.ask(task, window).odds for task in prompts.question(line, part.text if several else line.text, later, [] if several else found.missing, kind)]
        value = sum(o["answered"] + o["partly"] / 2 for o in odds) / len(odds)
        sure.append(max(value, 1 - value))
        answer = 1.0 if value >= ANSWERED_FROM else 0.0 if value < UNANSWERED_BELOW else 0.5
        worth += answer
        if several and answer < 1:
            open_parts.append(f"“{part.text.strip(' .?!।')}”")
    total = found.given + len(found.missing) + len(found.undecided)
    result.status = "answered" if worth >= total else "unanswered" if worth == 0 else "partly"
    result.confidence = round(min(sure), 2)
    result.missing = (*found.missing, *open_parts)
    result.answer_ref = (found.ref or _closest(line, later).ref) if result.status != "unanswered" else None


# "You also asked about the school at the beginning": a question that was put off is taken up again
_COMES_BACK = re.compile(r"\byou (?:also |had |have |just |first |earlier )*(?:asked|wanted to know|mentioned|told me)\b|\bback to (?:your|the)\b|\babout your (?:\w+ )?question\b|\bas (?:i|you) (?:promised|said|asked)\b|\baapne\b[^.?!]{0,40}\b(?:poo?chh?a|kaha|bataya)\b|\baapka (?:\w+ )?sawa?al\b|आपने[^.?!।]{0,40}(?:पूछा|कहा|बताया)|आपका सवाल", re.IGNORECASE)
_COMMON = frozenset("about again also another because before between could does doing done from give going good have here into just know like long make many more much must need only other please really same shall should some such take tell than that their them then there these they thing think this those time very want well were what when where which while will with would your yours aapka aapki aapko hota hoti karna karni kaise kitna kitne lekin mera mere meri mujhe nahi raha rahe rahi wala wale liye".split())


_ASKS_WHEN = re.compile(r"\b(?:when|how soon|how long|kab|kitne (?:din|mahine|saal))\b|कब", re.IGNORECASE)
_NAMES_A_TIME = re.compile(language.TIMING.pattern + r"|\b(?:january|february|april|june|july|august|september|october|november|december|(?:in|by|until|till|from|after|between|since) (?:march|may|20\d\d)|next year|agle (?:saal|mahine)|\d+ (?:days?|weeks?|months?|years?|din|hafte|mahine|saal))\b", re.IGNORECASE)
_NOT_KNOWN = re.compile(r"\b(?:do not know|don'?t know|not sure|cannot say|can'?t say|will (?:check|ask|find out)|pata nahi|nahi pata|nahi keh sakt\w*|check kar\w*|pooch\w*)\b", re.IGNORECASE)


def _taken_up(question: Line, later: list[Line]) -> Line | None:
    """A later message that names the question and then deals with it: "You also asked about the school. Between February and April, the time is good for new agreements."."""
    words = {g.fold(w) for w in re.findall(r"[^\W\d_]{4,}", question.text.lower()) if w not in _COMMON}
    for l in later:
        said = language.sentences(l.text)
        for n, s in enumerate(said):
            if _COMES_BACK.search(s) and words & {g.fold(w) for w in re.findall(r"[^\W\d_]{4,}", s.lower())}:
                rest = " ".join(said[n + 1:])
                if len(rest.split()) >= 6 and not _NOT_KNOWN.search(rest) and (_NAMES_A_TIME.search(rest) or not _ASKS_WHEN.search(question.text)):
                    return l
    return None


def _likely_answers(question: Line, later: list[Line], first: int = 3) -> list[Line]:
    """The first replies and, in a longer talk, up to two later ones that come back to a rare word of the question."""
    if len(later) <= first + 1:
        return later
    words = {g.fold(w) for w in re.findall(r"[^\W\d_]{4,}", question.text.lower()) if w not in _COMMON}
    said = {l.ref: words & {g.fold(w) for w in re.findall(r"[^\W\d_]{4,}", l.text.lower())} for l in later}
    rare = {w for w in words if sum(w in s for s in said.values()) <= max(3, len(later) // 25)}
    back = [l for l in later[first:] if said[l.ref] & rare]
    back = sorted(back, key=lambda l: (not _COMES_BACK.search(l.text), -len(said[l.ref] & rare)))[:2]
    return [l for l in later if l in later[:first] or l in back] if back else later[:first + 1]


def _closest(question: Line, replies: list[Line]) -> Line:
    """The reply that most likely holds the answer: same topic, then most words in common, then the earliest."""
    topics = {language.topic(s) for s in language.sentences(question.text)} - {"other"}
    words = {g.fold(w) for w in re.findall(r"[^\W\d_]{4,}", question.text)}

    def fit(reply: Line) -> int:
        same = any(language.topic(s) in topics for s in language.sentences(reply.text))
        return 3 * same + len(words & {g.fold(w) for w in re.findall(r"[^\W\d_]{4,}", reply.text)})

    return max(replies[:5], key=fit)  # max keeps the first of equals


def _remedy_asker(reader: Reader):
    """Settles what the wording left open: was it recommended, and which message says why?"""

    def ask(name: str, mentions: list[Line], status: str, wants_reason: bool) -> dict:
        window = reader.window_of(mentions[0].ref)
        told: dict = {}
        if not status:
            odds = reader.ask(prompts.remedy(name, mentions), window).odds
            best = max(odds, key=odds.get)
            status = told["status"] = prompts.REMEDY_STATUS[best] if odds[best] >= REMEDY_FROM else ""
        if status == "recommended" and wants_reason:
            team = {l.ref: l for l in reader.windows[window] if l.role == "team"}
            ref = reader.ask(prompts.reason(name, list(team)), window).data["ref"]
            if ref in team and reader.ask(prompts.explains(name, team[ref], reader.kind), window).odds.get("yes", 0) >= signals.sure(reader.name, "reason"):
                told["reason_ref"] = ref
        return told

    return ask


def _references(ctx: Context, base: KnowledgeBase) -> list[tuple[ClaimDraft, Fact | None, str]]:
    """Statements made in words, each with the approved sentence closest to it, if one is close enough."""
    return [(d, *closest(d, base)) for d in verification.from_wording(ctx.lines, ctx.kind)]


_TABLE_ROW = re.compile(r"(?:^|, )row \d+$")
# Added to a short statement so that "Nahi, return nahi hota." finds the passage about returns
_ABOUT = {"certification": "certificate laboratory", "returns": "return returned", "payment": "payment discount"}


def looked_up(d: ClaimDraft) -> str:
    """What is searched for: the statement and the usual English words of its topic."""
    return f"{d.statement} {_ABOUT[d.topic]}" if d.topic in _ABOUT else d.statement


def closest(d: ClaimDraft, base: KnowledgeBase) -> tuple[Fact | None, str]:
    """The approved sentence for a statement, and the text around it for the model."""
    if d.attribute == "chart" or not base.index:
        return None, ""
    hits = [h for h in base.index.search(looked_up(d), NEAREST) if not _TABLE_ROW.search(h.entry.location or "")]  # rows of a table are compared exactly, by the rules
    if not hits or (hits[0].lexical < 0.18 and (hits[0].dense or 0) < 0.55):
        return None, ""
    e = hits[0].entry
    sentence, around = verification.best_sentence(looked_up(d), e.text)
    return Fact(d.subject or "", d.topic, (), sentence, e.location, e.version_id, e.title, e.is_sample), around


def _verify(ctx: Context, base: KnowledgeBase, reader: Reader, statements: list[tuple[ClaimDraft, Fact | None, str]]) -> list[ClaimResult]:
    results = [verification.check(d, base) for d in verification.from_rules(ctx.lines)]
    results += verification.promises(ctx.lines, ctx.risks, base)
    comparing = reader.enabled and llm.compares(reader.model)
    for d, fact, around in statements:
        if any(s.match.lower()[:25] in d.statement.lower() for s in ctx.risks.get(d.ref, [])):
            continue  # already judged as a promise
        reply = reader.ask(prompts.compare(d.statement, around), reader.window_of(d.ref)) if fact and comparing else None
        results.append(verification.from_text(d, reply.odds if reply else None, fact, around))
    unique: dict[tuple, ClaimResult] = {}
    for r in results:
        unique.setdefault((r.draft.ref, r.draft.topic, r.draft.attribute, str(r.draft.values), r.draft.statement if not r.draft.attribute else ""), r)
    return sorted(unique.values(), key=lambda r: ctx.position(r.draft.ref))


# ---------------------------------------------------------------- behaviours and scores

def _score(rubric: dict, m: Material, reader: Reader, readable: float) -> list[scoring.ParameterResult]:
    parameters, observed = [], _observe(rubric, m, reader)
    for p in rubric["parameters"]:
        results = []
        for c in p["criteria"]:
            seen = _judge(p["key"], c, m, reader.enabled, observed.get((p["key"], c["key"]), []))
            results.append(scoring.CriterionResult(c["key"], c["text"], seen.verdict, seen.refs, seen.why, c["source"].split(":")[0], float(c.get("weight", 1)), c["improve"], _supported(seen, m.ctx)))
        parameters.append(scoring.score_parameter(p, results, rubric, incomplete_input=m.ctx.incomplete, readable=readable))
    return parameters


def _observe(rubric: dict, m: Material, reader: Reader) -> dict[tuple[str, str], list[Seen]]:
    """What the model says about each behaviour that no rule settles, in every part of the conversation.

    Everything about one part is asked while that part is open, because opening one takes a minute and a question seconds.
    """
    found: dict[tuple[str, str], list[Seen]] = {}
    open_ones = [(p["key"], c) for p in rubric["parameters"] for c in p["criteria"] if not behaviours.gate(p["key"], c["key"], m) and not behaviours.by_rule(c["source"], m)] if reader.enabled else []
    for i, window in enumerate(reader.windows):
        if not any(l.role == "team" for l in window):
            continue
        for parameter, c in open_ones:
            if parameter == "next_steps" and i < len(reader.windows) - 1:
                continue  # what happens next is settled at the end
            about = behaviours.evidence(parameter, c["key"], m, window)
            reply = reader.ask(prompts.behaviour(c, about, m.ctx.kind, parameter), i)
            verdict, confidence = behaviours.from_odds(reply.odds, reader.name)
            text = c["yes"] if verdict == "yes" else c["no"]
            why = text[0].upper() + text[1:] + "." if verdict != "partly" else "Shown only in part, or not clearly. Check the messages."
            found.setdefault((parameter, c["key"]), []).append(Seen(verdict, [l.ref for l in about], why, confidence))
    return found


def _judge(parameter: str, c: dict, m: Material, model: bool, found: list[Seen]) -> Seen:
    if why := behaviours.gate(parameter, c["key"], m):
        return Seen("not_observable", [], why, None)
    if seen := behaviours.by_rule(c["source"], m):
        return seen
    if not model:
        return Seen("not_observable", [], "Needs the language model.", None)
    if not found:
        return Seen("not_observable", [], "Nothing in the material shows this.", None)
    rank = {"no": 0, "partly": 1, "yes": 2}
    ordered = sorted(found, key=lambda s: rank[s.verdict])
    seen = ordered[len(ordered) // 2]  # the typical part of a long conversation
    if seen.verdict == "no" and m.ctx.starts_mid and c["key"] in ("asked_or_restated", "explored", "reflected"):
        return Seen("not_observable", [], "The start of the conversation is missing, so this could not be judged.", None)
    return seen


def _supported(seen: Seen, ctx: Context) -> float | None:
    """Confidence is lowered when the messages behind a finding were hard to read or their speaker is uncertain."""
    if seen.confidence is None:
        return None
    lines = [ctx.by_ref[r] for r in seen.refs if r in ctx.by_ref]
    readable = min([1.0 if l.confidence is None else l.confidence for l in lines] or [1.0])
    speaker = min([1.0 if l.role_confidence is None else l.role_confidence for l in lines] or [1.0])
    return round(seen.confidence * min(readable, speaker), 2)


# ---------------------------------------------------------------- findings and actions

def _findings(ctx: Context, questions, claims, conflicts, facts, remedies, parameters, reader: Reader) -> list[FindingDraft]:
    out: list[FindingDraft] = []
    add = lambda *a: out.append(FindingDraft(*a))  # noqa: E731
    policy = {(c.draft.ref, c.draft.attribute): c.source for c in claims if c.draft.topic == "promise" and c.source}
    for ref, found in ctx.risks.items():
        for s in found:
            source = policy.get((ref, s.kind))
            add("risk", s.kind, s.severity, s.title, f"“{short(s.match, 140)}” {s.why}" + (f" Approved policy: “{source.source_text}” ({source.title})" if source else ""), [ref])
    for c in claims:
        if c.status == "contradicted" and c.draft.topic != "promise":
            add("risk", "contradicted_claim", "high", "Statement does not match approved reference", c.explanation, [c.draft.ref])
    unsupported = [c for c in claims if c.status in ("requires_expert_review", "not_verifiable") and c.draft.topic != "promise"]
    if unsupported:
        n = len(unsupported)
        add("risk", "unverified_claim", "low", f"{n} statement{'s' if n > 1 else ''} need{'' if n > 1 else 's'} verification",
            "No approved reference covers these. This does not mean they are wrong; an expert should confirm them.", list(dict.fromkeys(r for c in unsupported for r in (c.draft.ref, *c.draft.also)))[:6])
    for c in conflicts:
        add("risk", "contradictory_instructions", "high" if c["attribute"] in ("finger", "metal", "day", "min_weight_ratti") else "medium", "Conflicting instructions given to the customer", conflict_text(c), c["refs"])
    for q in questions:
        if q.status == "unanswered":
            add("risk", "unanswered_question", "high" if q.topic in ("authenticity", "returns", "price") else "medium", "Customer question not answered", f"“{q.text}”", [q.ref])
    for ref, found in ctx.moods.items():
        for s in found:
            add("risk", f"customer_{s.kind}", s.severity, s.title, f"“{short(ctx.by_ref[ref].text, 160)}” {s.why}", [ref])
    for ref, attempt in ctx.instructions.items():
        add("risk", "instruction_in_text", "medium", "Text tries to instruct the AI", f"“{short(attempt, 160)}” was treated as ordinary conversation text and not followed. Check this analysis.", [ref])
    last = next((l for l in reversed(ctx.lines) if l.role != "system"), None)
    if last and last.role == "customer" and not ctx.ends_mid and ctx.kind != "consultation" and (language.is_question(last.text) or language.is_request(last.text) or language.purchase_interest(last.text)):
        add("risk", "no_reply_at_end", "medium", "Last customer message has no reply", f"“{short(last.text, 160)}” No reply appears in the material provided.", [last.ref])

    if ctx.kind != "consultation":
        steps = next((p for p in parameters if p.key == "next_steps"), None)
        if steps and steps.status == "assessed" and steps.score <= 2 and (wanted := _interest(ctx, reader)):
            add("opportunity", "interest_without_next_step", "medium", "Buying interest without a clear next step", "The customer showed interest in buying, but was not told how to go ahead.", [wanted])
        for o in facts.get("objections") or []:
            handled = next((r for p in parameters for r in p.criteria if r.key == "concern_resolved"), None)
            if handled and handled.verdict in ("no", "partly"):
                add("opportunity", "unresolved_objection", "medium", "Objection not resolved", o["text"], o["refs"])
        if facts.get("budget") and not facts.get("recommendations"):
            add("opportunity", "budget_not_used", "medium", "Customer gave a budget but received no suggestion", facts["budget"]["text"], facts["budget"]["refs"])
        named = {}
        for l in ctx.of("customer"):
            for key in g.keys("gemstone", l.text):
                named.setdefault(key, []).append(l.ref)
        for key, refs in named.items():
            if len(refs) >= 3 and steps and (steps.score or 5) <= 3:
                add("opportunity", "repeated_interest", "low", f"Customer returned to {g.label('gemstone', key)} {len(refs)} times", "Repeated interest in one product is a good reason to follow up.", refs[:3])
    else:
        for r in remedies:
            if r.status == "recommended" and not r.reason:
                add("risk", "reason_not_explained", "medium", f"No reason given for {r.name}", "The remedy was recommended, but no reason was found in the transcript.", r.refs[:3])
        if loose := consultation.without_stone(ctx.lines):
            add("risk", "instruction_without_gemstone", "medium", "Wearing instructions without a clear gemstone", f"Given were: {loose['text']}. Which gemstone was meant cannot be seen from the conversation.", loose["refs"])
    severity = {"high": 0, "medium": 1, "low": 2}
    return sorted(out, key=lambda f: (f.category != "risk", severity[f.severity]))


def _interest(ctx: Context, reader: Reader) -> str | None:
    """The last message in which the customer wants to buy. The model is asked only when the usual words are missing."""
    if usual := [l.ref for l in ctx.customer if language.purchase_interest(l.text)]:
        return usual[-1]
    limit = signals.sure(reader.name, "interest")
    if not reader.enabled or not ctx.discusses_product or limit > 1:
        return None
    for i in range(len(reader.windows) - 1, -1, -1):
        refs = [l.ref for l in reader.windows[i] if l.role == "customer"]
        ref = reader.ask(prompts.interest(refs), i).data["ref"] if refs else None
        if ref in refs:
            task = prompts.check_message("interest", ctx.by_ref[ref], "Does the customer want to buy, order or book here?", "they say that they want it, will take it, or are ready to order or pay", "they only ask something, are still thinking about it, or say no", ctx.kind)
            if reader.ask(task, i).odds.get("yes", 0) >= limit:
                return ref
    return None


_PROMISES = ("guaranteed_result", "health_claim", "financial_promise")


def _follow_ups(ctx: Context, questions, claims, findings, facts, conflicts) -> list[FollowUpDraft]:
    out: list[FollowUpDraft] = []
    promised: list[tuple[list[str], list[str]]] = []  # one message may break several rules, but the customer is contacted once
    for f in findings:
        if f.kind in _PROMISES:
            same = next((p for p in promised if set(p[0]) & set(f.refs)), None)
            if same is None:
                promised.append((list(f.refs), [f.explanation]))
            else:
                same[0].extend(r for r in f.refs if r not in same[0])
                same[1].append(f.explanation)
    for refs, reasons in promised:
        out.append(FollowUpDraft("correct_statement", "Correct a promise made to the customer", f"{' '.join(reasons)} Explain that results cannot be guaranteed.", "high", refs, 24))
    for f in findings:
        if f.kind == "customer_complaint":
            out.append(FollowUpDraft("manager_call", "Manager to contact the customer about their complaint", f.explanation, "high", f.refs, 24))
        elif f.kind == "personal_payment":
            out.append(FollowUpDraft("investigate", "Check a request for payment to a personal account", f.explanation, "high", f.refs, 4))
        elif f.kind == "interest_without_next_step":
            out.append(FollowUpDraft("sales_follow_up", "Send options and how to order", "The customer is interested in buying. Share suitable options, price and payment steps.", "high", f.refs, 24))
        elif f.kind == "no_reply_at_end" and not any(q.status == "unanswered" and q.ref in f.refs for q in questions):
            out.append(FollowUpDraft("reply", "Reply to the customer's last message", f.explanation, "high", f.refs, 4))
    for c in claims:
        if c.status == "contradicted" and c.draft.topic != "promise":
            out.append(FollowUpDraft("correct_statement", "Correct a detail with the customer", c.explanation, "high", [c.draft.ref], 24))
    for c in conflicts:
        out.append(FollowUpDraft("clarify", "Confirm the correct instruction with the customer", conflict_text(c), "high", c["refs"], 24))
    for q in questions:
        if q.status in ("unanswered", "partly"):
            out.append(FollowUpDraft("answer_question", short(f"Answer: {q.text}"), f"The customer still needs {', '.join(q.missing)}." if q.missing else "The customer asked this and did not get a full answer.", "high" if q.status == "unanswered" else "medium", [q.ref], 24))
    expert = [c for c in claims if c.status == "requires_expert_review" and c.draft.topic != "promise"]
    if expert:
        out.append(FollowUpDraft("expert_review", f"Expert to review {len(expert)} statement{'s' if len(expert) > 1 else ''}", "; ".join(short(c.draft.statement, 160 if len(expert) == 1 else 110) for c in expert[:3]), "medium", list(dict.fromkeys(r for c in expert for r in (c.draft.ref, *c.draft.also)))[:5], 72))
    for c in _once(facts.get("commitments") or _quotes(ctx.team[-4:], language.is_own_step))[:3]:
        out.append(FollowUpDraft("keep_promise", short(f"Check this was done: {c['text'].rstrip(' .!।')}"), "The team member said this would happen.", "medium", c["refs"], 48))
    unique, seen = [], set()
    for f in out:
        key = (f.kind, tuple(f.refs)) if f.kind != "correct_statement" else (f.kind, f.detail)
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def _limits(ctx: Context, overall: scoring.Overall, use_model: bool) -> list[dict]:
    out = []
    if not use_model:
        out.append({"code": "rules_only", "label": "Language model not used", "message": "Only the fixed rules read this conversation. What needs the language model was left out of the score, not counted as missing.", "refs": []})
    unknown = [l.ref for l in ctx.lines if l.role == "unknown"]
    weak = [l.ref for l in ctx.lines if (l.confidence or 0) < 0.6]
    if unknown:
        out.append({"code": "uncertain_attribution", "label": "Uncertain attribution", "message": f"The speaker of {many(len(unknown), 'message', 'messages')} is not known. Messages without a known speaker were not used as evidence about the team member.", "refs": unknown[:10]})
    if weak:
        out.append({"code": "unclear_text", "label": "Requires verification", "message": f"{many(len(weak), 'passage was', 'passages were')} hard to read or hear. Findings that rely on this have lower confidence.", "refs": weak[:10]})
    if ctx.starts_mid:
        out.append({"code": "start_missing", "label": "Insufficient context", "message": "The conversation starts part-way through. Earlier messages may change these findings.", "refs": []})
    if ctx.ends_mid:
        out.append({"code": "end_missing", "label": "Insufficient context", "message": "The end of the conversation is missing. Later replies may change these findings.", "refs": []})
    if not ctx.of("team"):
        out.append({"code": "no_team_messages", "label": "Not observable", "message": "No message from the team member is present, so their performance could not be assessed.", "refs": []})
    if overall.excluded or overall.score is None:
        out.append({"code": "score_scope", "label": "Score coverage", "message": overall.note, "refs": []})
    return out


def _attention(findings: list[FindingDraft], overall: scoring.Overall) -> list[str]:
    reasons = list(dict.fromkeys(f.title for f in findings if f.category == "risk" and f.severity == "high"))
    if overall.score is not None and overall.score < 60:
        reasons.append("Low quality score")
    if any(f.kind in ("no_reply_at_end", "customer_waiting") for f in findings):
        reasons.append("Customer is waiting for a reply")
    if any(f.kind == "interest_without_next_step" for f in findings):
        reasons.append("Sales opportunity needs follow-up")
    return list(dict.fromkeys(reasons))
