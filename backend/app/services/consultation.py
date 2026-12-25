"""Remedies and the customer summary.

The model may suggest which remedies came up and why. Quantities, fingers, metals, days and mantras are read
from the transcript by rules, so they are always the astrologer's own details. The customer summary is
assembled from these checked parts; the model never writes it freely.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..domain import glossary as g
from ..domain import language, slots
from ..domain.wording import many
from .prompts import Line

INSTRUCTIONS = {
    "weight_ratti": "Weight", "weight_carat": "Weight", "metal": "Metal", "finger": "Finger", "hand": "Hand", "day": "Day to start wearing", "time": "Time", "count": "Repetitions", "duration": "Duration",
}
TIMES = {"morning": "Morning", "evening": "Evening", "bath": "after bathing"}
_WEAR = re.compile(r"wear|worn|pehn|pahen|pehen|dhaaran|dharan|ring|angoothi|anguthi|locket|pendant|ungli|finger|पहन|धारण|अंगूठी", re.IGNORECASE)
_DURATION = re.compile(r"trial|try|test|wear|pehn|pahen|tak|continue|lagatar|continuous|for|के लिए|तक", re.IGNORECASE)
_AGAINST = re.compile(r"\b(?:mat|na|nahi|nahin|never|don't|do not|should not|shouldn't|avoid|not)\s+(?:\w+\s+){0,3}(?:pehn|pahen|pehen|wear|dhaaran|dharan|recommend|suggest)|(?:pehn|pahen|pehen|dhaaran|dharan)\w*\s+(?:mat|nahi|nahin)|avoid|(?:मत|नहीं)\s*पहन|पहन\S*\s*(?:मत|नहीं)", re.IGNORECASE)
_OR = re.compile(r"\b(?:or|ya|either|phir)\b|या|/", re.IGNORECASE)


@dataclass
class Remedy:
    name: str
    type: str
    status: str  # recommended | only_discussed | advised_against | unclear
    refs: list[str]
    gem: str | None = None
    reason: str | None = None
    reason_refs: list[str] = field(default_factory=list)
    instructions: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"name": self.name, "type": self.type, "status": self.status, "gem": self.gem, "refs": self.refs, "reason": self.reason, "reason_refs": self.reason_refs,
                "instructions": self.instructions, "notes": self.notes}


# ---------------------------------------------------------------- faithfulness

def _details(text: str, generated: bool) -> dict[tuple[str, str], str]:
    """Checkable details in a text, keyed by meaning so 'Saturday' equals 'shanivar'."""
    out: dict[tuple[str, str], str] = {}
    for s in slots.extract(text):
        if s.attribute in ("finger", "metal", "day", "hand", "certification"):
            out[(s.attribute, str(s.value))] = s.text
    for kind in ("gemstone", "planet"):
        for key, start, end in g.find(kind, text):
            if kind == "planet" and re.match(r"\s*signs?\b", text[end:], re.IGNORECASE):
                continue
            out[(kind, key)] = text[start:end]
    for value, start, end in g.numbers(text):
        written = text[start:end]
        if generated and not any(c.isdigit() for c in written) and not re.match(r"\s*(?:ratt?i|carat|day|week|month|time|hour|rupee|%|percent|mala)", text[end:], re.IGNORECASE):
            continue  # "two options" in a summary is ordinary wording, "two carats" is a detail
        out[("number", f"{value:g}")] = written
    return out


def unsupported_details(text: str, sources: list[str]) -> list[str]:
    """Details in the text that none of the sources contain. An empty list means nothing was added."""
    wanted = _details(text, generated=True)
    if not wanted:
        return []
    known: set[tuple[str, str]] = set()
    for source in sources:
        known |= _details(source, generated=False).keys()
    return [shown for key, shown in wanted.items() if key not in known]


# ---------------------------------------------------------------- remedies

_CHANTS = {
    "Hanuman Chalisa": r"hanuman chalisa|हनुमान चालीसा", "Gayatri Mantra": r"gayatri mantra|गायत्री मंत्र", "Mahamrityunjaya Mantra": r"maha ?mrityunjay\w*|महामृत्युंजय", "Vishnu Sahasranama": r"vishnu sahasr\w*|विष्णु सहस्र\S*",
    "Sundar Kand": r"sundar ?kand|सुंदरकांड", "Durga Saptashati": r"durga (?:saptashati|path)|दुर्गा सप्तशती", "Shri Suktam": r"s(?:h)?ri suktam?|श्री सूक्त",
}
_RITUALS = {
    "Rudrabhishek": r"rudr\w*bhishek|रुद्राभिषेक", "Satyanarayan puja": r"sat(?:h)?yanarayan\w*|सत्यनारायण", "Navagraha shanti puja": r"nav\w*grah\w*|नवग्रह", "Kaal Sarp Dosh puja": r"kaa?l ?sarp|कालसर्प", "Pitra Dosh puja": r"pit[r]?[ai]\w* dosh|tarpan|shraadh?|पितृ दोष",
    "Lakshmi puja": r"la(?:k|x)shmi puja|लक्ष्मी पूजा", "Shani puja": r"shani (?:puja|shanti)|शनि पूजा", "Havan": r"ha[vw]an|homam|yagya|हवन", "Light a diya": r"(?:light|jala\w*)\s+(?:a |one |ek )?(?:\w+ )?(?:diya|deepak|lamp)|(?:diya|deepak)\s+jala\w*|दीपक|दीया",
    "Offer water to the Sun": r"water to the sun|surya\w*\s+(?:dev\s+)?(?:ko\s+)?(?:jal|arghya)|arghya|सूर्य को (?:जल|अर्घ्य)", "Puja": r"\b(?:puja|pooja)\b|पूजा",
}
# "Mangal shanti puja", "Rahu shanti": a ritual for a planet keeps the name of the planet
_RITUALS = {f"{name} shanti puja": rf"\b(?:{said})(?:\s+(?:dosh|dosha|graha?))?\s+(?:(?:shanti|nivaran)(?:\s+(?:ki\s+)?(?:puja|pooja|path))?|puja|pooja)\b" for name, said in {
    "Mangal": "mangal|mars", "Rahu": "rahu", "Ketu": "ketu", "Guru": "guru|brihaspati|jupiter", "Budh": "budh|mercury", "Shukra": "shukra|venus", "Surya": "surya", "Chandra": "chandra"}.items()} | _RITUALS
_FAST = re.compile(r"\b(?:fast(?:ing|s)?|vrat|upvas|upwas)\b|व्रत|उपवास", re.IGNORECASE)
_GIVE = re.compile(r"\b(?:donate|feed)\s+((?:[a-z]+\s+){0,3}?[a-z]+)(?=\s+(?:on|to|every|in|at|for|as|once|daily|also)\b|\s*[.,;!?]|\s*$)|((?:[a-z]+\s+){1,3}?)(?:ka |ki |ke )?(?:daan|dan)\b(?!\w)|([\u0900-\u097f]+(?:\s+[\u0900-\u097f]+)?)\s+(?:का )?दान", re.IGNORECASE)
_YANTRA = re.compile(r"((?:[a-z]+\s+)?yantra)\b|यंत्र", re.IGNORECASE)
_DO = re.compile(
    r"\b(?:i (?:would )?(?:recommend|suggest|advise)|recommend\w*|suggest\w*|you (?:should|can|may|need to|must|have to)|(?:he|she|they) (?:should|can|must)|should (?:wear|take|do|chant|keep)|please (?:wear|chant|do|keep|donate)|wear (?:a |an |the |it|this)|take (?:a |an |the )?\w+|chant|recite|donate|feed|offer|light|keep a|also keep|do the|perform|(?:salah|sujhav|sujhaav|raay)\s+(?:d(?:unga|ungi|oonga|oongi|eta|eti|enge|ena|i|iya)|hai|yahi|yeh|ye)|(?:meri|mera|hamari|hamara)\s+(?:salah|sujhav|sujhaav|raay)"
    r"|pehn(?:na chahiye|iye|o|ein|lo|en)|pehen(?:na chahiye|iye|o| lena| lijiye| lo)|pahen(?:na chahiye|iye|o| lena| lijiye)|dhaa?ran (?:kare\w*|kar\w*|kijiye)|(?:kar(?:iye|en|ein|na chahiye|o|lena)|kijiye|kar (?:lijiye|len[a]?|lo|dijiye)|jaap kar\w*|padh(?:iye|o|en|na)|rakh(?:iye|o|en|na)|jala(?:iye|o|na)|chadha(?:iye|o|na)|chahiye|le (?:lijiye|lo|lena)))\b"
    r"|पहन(?:िए|ें|ना चाहिए|िये|ो)|धारण कर|कीजिए|करें|करिए|जाप|रखें|रखिए|चाहिए|सलाह (?:द|है)|सुझाव (?:द|है)", re.IGNORECASE)
_TO_DO = re.compile(r"\b(?:bol|jap|padh|sun|likh|gaa|kar|le|de|rakh|jala|chadha|pehn|pehen|pahan|pahen|pahn)(?:na|ni)(?:\s+(?:hai|hoga|hogi|rahega|padega))?\s*(?:[.,;!।]|$)|(?:बोल|पढ़|जप|कर|पहन|रख|जला|चढ़ा|ले|दे)ना(?:\s+(?:है|होगा))?\s*(?:[.,;!।]|$)", re.IGNORECASE)
_OWN_PLAN = re.compile(r"\b(?:main|mai|mein|hum|mujhe|mujhko|humein|i|we)\b|मैं|मुझे|हम", re.IGNORECASE)
_BECAUSE = re.compile(r"\b(?:because|since|as (?=it\b|it's|your\b|you\b|the\b|this\b|he\b|she\b|his\b|her\b)|kyunki|kyuki|kyonki|kyon ki|so that|taaki|taki|which will|which helps?(?= you| with| your))\b\s*|(?:क्योंकि|ताकि)\s*", re.IGNORECASE)
_THEREFORE = re.compile(r"\s*[,;]?\s*\b(?:so|therefore|that is why|that's why|isliye|is liye|isi liye|is wajah se|to aap|hence)\b\s*|\s*[,;]?\s*इसलिए\s*", re.IGNORECASE)


def _reason(text: str, start: int, end: int) -> str | None:
    """The astrologer's own reason, taken word for word from the sentence that names the remedy."""
    from .verification import _sentence_at

    low, _ = _sentence_at(text, start)
    _, high = _sentence_at(text, end)
    sentence = text[low:high]
    if m := _BECAUSE.search(sentence):
        after = sentence[m.end():]
        if m.start() > 3:
            reason = after
        else:  # "Because Mercury is weak, wear an emerald"
            reason = re.split(r",", after, maxsplit=1)[0]
    elif (m := _THEREFORE.search(sentence)) and low + m.start() <= start and len(sentence[:m.start()].split()) >= 3:
        reason = sentence[:m.start()]
    else:
        return None
    reason = re.sub(r"^(?:that|ki)\s+", "", " ".join(reason.split()).strip(" ,;.!?।"), flags=re.IGNORECASE)
    return reason[0].upper() + reason[1:] if len(reason.split()) >= 3 else None


_WHY = re.compile(r"\b(?:chart|kundli|kundali|house|bhav|dasha|mahadasha|dosh|dosha|weak|strong|kamzor|kamjor|mazboot|helps?|calm\w*|shant\w*|strength\w*|supports?|balance\w*|good for|reduces?|removes?|for (?:your|his|her|their)|ke liye)\b|कमज़ोर|कमजोर|शांत|मजबूत|के लिए|दोष|दशा", re.IGNORECASE)


def _own_words(text: str, mention: _Mention) -> str:
    """The sentence of a message that explains most: it names the chart, a planet or an effect. Quoted as said."""
    told = [s for s in language.sentences(text) if not s.rstrip().endswith("?")] or [text]
    best = max(told, key=lambda s: (2 * bool(_WHY.search(s)) + bool(g.keys("planet", s)) + (g.fold(mention.name.split()[0]) in {w for w, _, _ in g.tokens(s)}), len(s)))
    return " ".join(best.split()).strip(" ,;.!।")


@dataclass
class _Mention:
    key: tuple
    name: str
    type: str
    gem: str | None
    line: Line
    start: int
    end: int


def _mentions(lines: list[Line]) -> list[_Mention]:
    """Every remedy named by the astrologer, found by vocabulary."""
    out: list[_Mention] = []
    for line in lines:
        text = line.text
        if line.role != "team":
            continue
        taken: list[tuple[int, int]] = []

        def add(key: tuple, name: str, kind: str, start: int, end: int, gem: str | None = None, taken=taken) -> None:
            if any(start < e and s < end for s, e in taken):
                return
            taken.append((start, end))
            out.append(_Mention(key, name, kind, gem, line, start, end))  # noqa: B023

        for key, start, end in g.find("gemstone", text):
            add(("gem", key), g.label("gemstone", key), "gemstone", start, end, key)
        for s in slots.extract(text):
            if s.attribute == "mantra":
                add(("mantra", g.fold(str(s.value))), str(s.value), "mantra", s.start, s.start + len(s.text))
        for table, kind in ((_CHANTS, "mantra"), (_RITUALS, "ritual")):
            for name, pattern in table.items():
                if m := re.search(pattern, text, re.IGNORECASE):
                    if not (name == "Puja" and any(x.type == "ritual" for x in out if x.line is line)):
                        add((kind, name), name, kind, m.start(), m.end())
        for m in _GIVE.finditer(text):
            thing = " ".join((m.group(1) or m.group(2) or m.group(3) or "").split())
            thing = re.sub(r"^(?:also|some|a|an|the|and|to|please|aap|kuch|ya|aur)\s+", "", thing, flags=re.IGNORECASE)
            if thing and not re.fullmatch(r"(?:it|them|this|that|also|please|aap|is|ki|ka)", thing, re.IGNORECASE):
                verb = "Feed" if m.group().lower().startswith("feed") else "Donate"
                add(("donation", g.fold(thing.split()[-1])), f"{verb} {thing}", "donation", m.start(), m.end())
        for m in _FAST.finditer(text):
            if re.search(r"(?:very|so|too|how)\s*$", text[:m.start()], re.IGNORECASE):
                continue
            low = max((x.end() for x in re.finditer(r"[.?!।]", text[:m.start()])), default=0)
            day = next(iter(g.keys("day", re.split(r"[.?!।]", text[low:])[0])), None)
            add(("fast", day), f"Fast on {g.label('day', day)}" if day else "Fasting", "fast", m.start(), m.end())
        for m in _YANTRA.finditer(text):
            add(("yantra", g.fold(m.group())), m.group().strip().capitalize(), "other", m.start(), m.end())
    return out


def _stance(text: str, mention: _Mention) -> str | None:
    """recommended, advised_against, or None when the wording is not clear enough for a rule."""
    from .verification import _sentence_at

    low, high = _sentence_at(text, mention.start)
    if text[high:high + 1] == "?":
        return None
    clause = _clause(text[low:high], mention.gem) if mention.gem else text[low:high]
    if _AGAINST.search(clause):
        return "advised_against"
    if _DO.search(clause) or (_TO_DO.search(clause) and not _OWN_PLAN.search(clause)):
        return "recommended"
    return None


def find_remedies(lines: list[Line], ask=None) -> list[Remedy]:
    """One entry per remedy. Rules find them, read the instructions and quote the reason; `ask` may settle unclear ones.

    ask(name, mentions, status) returns {"status": ..., "reason_ref": ...} from the language model. It only judges and
    points; the reason shown is always the astrologer's own sentence.
    """
    at = {l.ref: i for i, l in enumerate(lines)}
    groups: dict[tuple, list[_Mention]] = {}
    for mention in _mentions(lines):
        groups.setdefault(mention.key, []).append(mention)
    instructions = _instructions(lines)
    out: list[Remedy] = []
    for mentions in groups.values():
        first = mentions[0]
        stances = [_stance(x.line.text, x) for x in mentions]
        notes: list[str] = []
        clear = {s for s in stances if s}
        refs = sorted({x.line.ref for x in mentions}, key=at.get)
        if clear == {"recommended", "advised_against"}:
            status = "unclear"
            notes.append("Recommended in one place and advised against in another.")
        elif clear:
            status = clear.pop()
        else:
            status = ""
        reason, reason_refs = None, []
        for x in mentions:
            if reason := _reason(x.line.text, x.start, x.end):
                reason_refs = [x.line.ref]
                break
        if ask and (not status or (status == "recommended" and not reason)):
            told = ask(first.name, [x.line for x in mentions], status, not reason) or {}
            status = status or told.get("status") or ""
            if not reason and told.get("reason_ref") in at and status == "recommended":
                reason, reason_refs = _own_words(lines[at[told["reason_ref"]]].text, first), [told["reason_ref"]]
        if not status:
            status = "only_discussed"
            notes.append("Mentioned by the astrologer; not clearly recommended.")
        remedy = Remedy(first.name, first.type, status, refs, first.gem, reason, reason_refs, [], notes)
        if remedy.gem:
            remedy.instructions = instructions.get(remedy.gem, [])
        else:
            remedy.instructions = _practice(remedy, mentions, lines, at)
        out.append(remedy)
    order = {"recommended": 0, "unclear": 1, "advised_against": 2, "only_discussed": 3}
    return sorted(out, key=lambda r: (order[r.status], r.type != "gemstone", at.get(r.refs[0], 0)))


def _practice(remedy: Remedy, mentions: list[_Mention], lines: list[Line], at: dict[str, int]) -> list[dict]:
    """How often and when to do a mantra, ritual, fast or donation, read from the same sentence."""
    from .verification import _sentence_at

    details: dict[str, dict] = {}
    for x in mentions:
        low, high = _sentence_at(x.line.text, x.start)
        for s in slots.extract(x.line.text[low:high]):
            if s.attribute in ("count", "day", "time") and s.attribute not in details and not (remedy.type == "fast" and s.attribute == "day"):
                shown = re.sub(r"\s+", " ", s.text) if s.attribute == "count" else _value(s.attribute, s.value)
                details[s.attribute] = {"attribute": s.attribute, "label": "Day" if s.attribute == "day" else INSTRUCTIONS[s.attribute], "value": shown[0].upper() + shown[1:], "refs": [x.line.ref], "conflict": False}
        when = re.search(r"\b(?:before (?:sleeping|bed|sunrise|eating)|every (?:day|morning|evening|night)|daily|roz|once a (?:day|week)|sone se pehle)\b", x.line.text[low:high], re.IGNORECASE)
        if when and "time" not in details:
            details["time"] = {"attribute": "time", "label": "Time", "value": when.group()[0].upper() + when.group()[1:], "refs": [x.line.ref], "conflict": False}
    if remedy.type == "mantra" and "count" not in details:
        for found in _repetitions(remedy, lines, at):
            details["count"] = found
    return [details[k] for k in ("count", "day", "time") if k in details]


_ADVICE = re.compile(r"\b(?:wear|chant|donate|take|fast|puja|mantra|recommend|suggest|remedy|pehn\w*|pehen\w*|pahen\w*|jaap|daan|upay)\b|पहन|जाप|दान|उपाय", re.IGNORECASE)


def chart_statements(lines: list[Line]) -> list[dict]:
    """What the astrologer said about the chart, word for word. Remedies and advice are listed elsewhere."""
    from .verification import _CHART

    out = []
    for line in lines:
        if line.role != "team":
            continue
        for sentence in language.sentences(line.text):
            plain = " ".join(sentence.split())
            if not plain.endswith("?") and g.keys("planet", plain) and _CHART.search(plain) and not _ADVICE.search(plain):
                out.append({"text": plain, "refs": [line.ref]})
    return out[:6]


def _clause(text: str, gem: str) -> str:
    """The part of a sentence around a gemstone, so 'wear neelam, do not wear moonga' is read correctly."""
    parts = re.split(r"[.,;!?।]|\b(?:but|lekin|par|aur|and)\b", text)
    return " ".join(p for p in parts if gem in g.keys("gemstone", p)) or text


def _value(attribute: str, value) -> str:
    if attribute == "time":
        return TIMES.get(str(value), str(value))
    if attribute == "weight_ratti":
        return f"{value:g} ratti"
    if attribute == "weight_carat":
        return f"{value:g} carat"
    if attribute == "count":
        return f"{value:g} times"
    return g.label(attribute, str(value)) if attribute in g.LABELS else str(value)


def _instructions(lines: list[Line]) -> dict[str, list[dict]]:
    from .verification import subject_at

    gathered: dict[str, dict[str, list[tuple[list, str, bool]]]] = {}
    for i, line in enumerate(lines):
        if line.role != "team" or (line.text.strip().endswith("?") and len(line.text) < 60):
            continue
        per: dict[tuple[str, str], list] = {}
        for s in slots.extract(line.text):
            attribute = s.attribute
            if attribute in ("days", "weeks", "months"):
                if not (_DURATION.search(line.text) and _WEAR.search(line.text)):
                    continue
                attribute = "duration"
            if attribute not in INSTRUCTIONS or attribute == "count":
                continue
            gem = subject_at(lines, i, s.start, window=10)
            if gem is None or (attribute in ("day", "time") and not _WEAR.search(" ".join(l.text for l in lines[max(0, i - 2):i + 1]))):
                continue
            per.setdefault((gem, attribute), []).append(s.text if attribute == "duration" else s.value)
        for (gem, attribute), values in per.items():
            unique = list(dict.fromkeys(values))
            gathered.setdefault(gem, {}).setdefault(attribute, []).append((unique, line.ref, bool(_OR.search(line.text)) or attribute == "metal"))
    out: dict[str, list[dict]] = {}
    for gem, attributes in gathered.items():
        for attribute in INSTRUCTIONS:
            mentions = attributes.get(attribute)
            if not mentions:
                continue
            sets = [set(map(str, v)) for v, _, _ in mentions]
            conflict = any(not (a & b) for i, a in enumerate(sets) for b in sets[i + 1:]) or any(len(v) > 1 and not either and attribute in ("finger", "hand", "day") for v, _, either in mentions)
            values = list(dict.fromkeys(v for vs, _, _ in mentions for v in vs))
            shown = [v if attribute == "duration" else _value(attribute, v) for v in values]
            out.setdefault(gem, []).append({"attribute": attribute, "label": INSTRUCTIONS[attribute], "value": (" / " if conflict else ", " if attribute == "time" else " or ").join(shown), "refs": list(dict.fromkeys(r for _, r, _ in mentions)), "conflict": conflict})
    return out


def _repetitions(remedy: Remedy, lines: list[Line], at: dict[str, int]) -> list[dict]:
    for ref in remedy.refs:
        for line in lines[at[ref]:at[ref] + 3]:
            if line.role == "team":
                counts = [s for s in slots.extract(line.text) if s.attribute == "count"]
                if counts:
                    return [{"attribute": "count", "label": "Repetitions", "value": re.sub(r"\s+", " ", counts[0].text), "refs": [line.ref], "conflict": False}]
    return []


# ---------------------------------------------------------------- customer summary

def customer_report(facts: dict, remedies: list[Remedy], lines: list[Line], base, conflicts: list[dict]) -> dict:
    clarify: list[dict] = []
    gemstones, practices, others = [], [], []
    for r in remedies:
        if r.status == "unclear":
            clarify.append({"text": f"Whether {r.name} is recommended for you was not clear. Please confirm with your astrologer.", "refs": r.refs[:3]})
            continue
        if r.status != "recommended":
            continue
        details = []
        for i in r.instructions:
            if i["conflict"]:
                clarify.append({"text": f"{r.name}: two different answers were given for {i['label'].lower()} ({i['value']}). Please confirm before going ahead.", "refs": i["refs"]})
            else:
                details.append({"label": i["label"], "value": i["value"], "refs": i["refs"]})
        item = {"name": r.name, "reason": r.reason, "reason_refs": r.reason_refs, "instructions": details, "refs": r.refs[:4]}
        if r.type == "gemstone":
            item["link"] = _product_link(r.gem, base)
            gemstones.append(item)
        elif r.type in ("mantra", "ritual"):
            practices.append(item)
        else:
            others.append(item)
    return {
        "overview": facts.get("summary") or "", "observations": [{"text": o["text"], "refs": o["refs"]} for o in facts.get("observations", [])],
        "gemstones": gemstones, "mantras_rituals": practices, "other_remedies": others,
        "next_steps": [{"text": f"Your astrologer said: “{s['text']}”", "refs": s["refs"]} for s in facts.get("next_steps", [])], "clarifications": clarify,
    }


def _product_link(gem: str | None, base) -> dict | None:
    """Only when the approved catalogue has exactly one product for this stone and it has a link."""
    items = [p for p in base.products.get(gem, [])] if gem else []
    return {"name": items[0].name, "url": items[0].url} if len(items) == 1 and items[0].url else None


_STAFF = r"(?:employee|agent|astrologer|team(?: member)?|staff|consultant|call|consultation|conversation|parameter|overall|quality|ai|model)"
_INTERNAL = re.compile(  # numbers belong to the phrase, so "score of 45" is found even when somebody mentioned an exam score
    r"\b(?:rubric|coaching|reviewer|risk flags?|quality (?:score|review|check)s?|scor(?:e|ed|ing)(?: (?:of|is|was))?:? \d+|scor(?:e|ed|ing)"
    # ordinary words such as "exam performance" or "more confidence" are only internal when they are about our own work
    rf"|{_STAFF}(?:'s|s'|s|\u2019s)? (?:performance|ratings?|evaluations?|confidence)|(?:performance|evaluation|confidence) (?:scores?|reviews?|ratings?|levels?|reports?|of \d+)"
    r"|(?:low|medium|high) confidence|rat(?:ed|ing)(?: (?:of|is|was))?:? \d+|internal(?:ly)? (?:reports?|notes?|use|only|comments?|reviews?|findings?|assessments?|information|summary)|unverified (?:claims?|statements?)"
    r"|\d+\s*/\s*(?:5|100)|(?:\d+ )?out of (?:5|100))\b", re.IGNORECASE)


def texts(content: dict) -> list[tuple[str, str]]:
    """Every customer-visible text with a readable place name."""
    out = [("Overview", content.get("overview") or "")]
    out += [("Key observations", o.get("text", "")) for o in content.get("observations", [])]
    for section, title in (("gemstones", "Gemstones"), ("mantras_rituals", "Mantras and rituals"), ("other_remedies", "Other remedies")):
        for item in content.get(section, []):
            out += [(title, item.get("name", "")), (title, item.get("reason") or "")]
            out += [(title, f"{i.get('label', '')}: {i.get('value', '')}") for i in item.get("instructions", [])]
    out += [("Next steps", s.get("text", "")) for s in content.get("next_steps", [])]
    out += [("To confirm", c.get("text", "")) for c in content.get("clarifications", [])]
    out.append(("Personal note", content.get("note") or ""))
    return [(place, text) for place, text in out if text and text.strip()]


_LEFT_OUT = {"recommended": "was recommended", "unclear": "was mentioned, but it is unclear whether it was recommended", "only_discussed": "was mentioned, but not clearly recommended"}


def _left_out(content: dict, remedies: list[dict]) -> list[dict]:
    shown = g.fold(" ".join(text for _, text in texts(content)))
    stones = set(g.keys("gemstone", " ".join(i.get("name", "") for i in content.get("gemstones", []))))
    out = []
    for r in remedies:
        if r["status"] not in _LEFT_OUT or (r["type"] == "gemstone" and set(g.keys("gemstone", r["name"])) & stones) or g.fold(r["name"]) in shown:
            continue
        out.append({"severity": "confirm", "code": "left_out", "place": "Gemstones" if r["type"] == "gemstone" else "Mantras and rituals" if r["type"] in ("mantra", "ritual") else "Other remedies",
                    "message": f"{r['name']} {_LEFT_OUT[r['status']]} ({', '.join(r['refs'][:3])}). It is not in the summary. Add it if it belongs there."})
    return out


def review_checks(content: dict, lines: list[Line], claims: list[dict], remedies: list[dict] | None = None) -> list[dict]:
    """What a reviewer must fix or confirm before a summary can be approved."""
    checks: list[dict] = []
    spoken = [l.text for l in lines]
    said = {phrase.lower() for text in spoken for phrase in _INTERNAL.findall(text)}  # "I am losing confidence" is the customer's own wording
    for place, text in texts(content):
        if found := next((f for f in _INTERNAL.finditer(text) if f.group().lower() not in said), None):
            checks.append({"severity": "block", "code": "internal_information", "place": place, "message": f"“{found.group()}” looks like internal information. Remove it before approving."})
        missing = unsupported_details(text, spoken)
        if missing:
            checks.append({"severity": "confirm", "code": "not_in_transcript", "place": place, "message": f"{', '.join(f'“{x}”' for x in missing[:4])} does not appear in the transcript."})
    checks += _left_out(content, remedies or [])
    recommended = " ".join(i.get("name", "") for i in content.get("gemstones", []))
    stones = set(g.keys("gemstone", recommended))
    for c in claims:
        if c["status"] == "contradicted" and c.get("subject") in stones:
            checks.append({"severity": "confirm", "code": "differs_from_reference", "place": "Gemstones", "message": f"{c['explanation']} ({c['ref']})"})
    if content.get("clarifications"):
        checks.append({"severity": "confirm", "code": "open_clarifications", "place": "Open points", "message": f"{many(len(content['clarifications']), 'point still needs', 'points still need')} confirming with the astrologer."})
    for item in content.get("gemstones", []):
        if not item.get("instructions"):
            checks.append({"severity": "info", "code": "no_instructions", "place": "Gemstones", "message": f"No wearing instructions were found for {item.get('name')}. The summary says so."})
        if not item.get("reason"):
            checks.append({"severity": "info", "code": "no_reason", "place": "Gemstones", "message": f"No reason was found for {item.get('name')}. The summary says so."})
    unique, seen = [], set()
    for c in checks:
        if (c["code"], c["message"]) not in seen:
            seen.add((c["code"], c["message"]))
            unique.append(c)
    return unique
