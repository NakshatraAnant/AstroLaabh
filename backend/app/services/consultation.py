"""Remedies and the customer summary.

The model may suggest which remedies came up and why. Quantities, fingers, metals, days and mantras are read
from the transcript by rules, so they are always the astrologer's own details. The customer summary is
assembled from these checked parts; the model never writes it freely.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from ..domain import glossary as g
from ..domain import language, slots
from ..domain.wording import many, short
from .prompts import Line

INSTRUCTIONS = {
    "weight_ratti": "Weight", "weight_carat": "Weight", "metal": "Metal", "finger": "Finger", "hand": "Hand", "day": "Day to start wearing", "time": "Time", "count": "Repetitions", "duration": "Duration",
    "before": "Before wearing",
}
# "Before that, keep it in raw milk and Ganga water for ten minutes"
_PREPARE = re.compile(r"\b(?:raw milk|kachch?[ae] doodh|ganga ?(?:jal|water)|panchamrit|panchamrut|energi[sz]\w+|purif(?:y|ied|ication)|cleans\w+|abhimantrit|shuddh|pran ?prat\w+)\b|कच्चे दूध|गंगाजल|गंगा जल|अभिमंत्रित|शुद्ध", re.IGNORECASE)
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
    heard: str | None = None  # a mantra whose exact words are not certain: what the speech recognition wrote

    def as_dict(self) -> dict:
        return {"name": self.name, "type": self.type, "status": self.status, "gem": self.gem, "refs": self.refs, "reason": self.reason, "reason_refs": self.reason_refs,
                "instructions": self.instructions, "notes": self.notes, "heard": self.heard}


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
_GIVE_TO = re.compile(r"\bgive\s+((?:[a-z]+\s+){0,4}?[a-z]+)\s+to\s+(?:(?:a|an|the|some)\s+)?(?:(?:poor|needy|hungry|blind|old)\b|some(?:one|body) (?:who|in need|poor|needy)|people (?:who|in need)|temple\b|orphanage\b|beggars?\b|charity\b)", re.IGNORECASE)
# "Give green fodder to a cow on Wednesdays", "gaay ko roti khilaiye". The food is named only when the word is a food, because speech recognition mishears it easily.
_ANIMALS = {"a cow": r"cows?|gaa?y|gaai|gau|गाय", "birds": r"birds?|pigeons?|pakshi\w*|chidiy\w*|kabutar\w*|पक्षि\S*|चिड़िय\S*|कबूतर\S*", "dogs": r"dogs?|kutt[aeo]\w*|कुत्त\S*", "crows": r"crows?|kau[wv]?[aeo]\w*|कौ[एव]\S*", "ants": r"ants?|chee?nt\w*|चींटि\S*", "fish": r"fish(?:es)?|mach?hl\w*|मछल\S*"}
_FEEDS = {name: re.compile(rf"\bgive\s+([^.?!]{{0,40}}?)\s*\bto\s+(?:(?:a|an|the|some|one)\s+)?(?:\w+\s+)?(?:{said})(?![\w\u0900-\u097f])|(?<![\w\u0900-\u097f])(?:{said})\s+(?:ko|को)\s+([^.?!।]{{0,40}}?)\s*(?:khila\w*|di(?:jiye|jie)\w*|daa?l\w*|dena|de(?:n|in)?\b|do\b|खिला\S*|दीजिए|दें|डाल\S*)", re.IGNORECASE) for name, said in _ANIMALS.items()}
_FOOD = re.compile(r"^(?:(?:some|a|an|the|green|fresh|dry|hara|hari|thodi|thoda|ek)\s+)*(?:fodder|grass|roti|rotis|chapatis?|bread|jaggery|gud|rice|grains?|seeds?|milk|spinach|palak|bananas?|fruits?|vegetables?|sabzi|chana|dal|flour|aa?ta|sugar|water|paani|wheat|bajra|leaves|chaa?ra|ghaas|daana|dana|चारा|रोटी|गुड़|दाना|आटा|पानी|घास)$", re.IGNORECASE)
_GIVES_ADVICE = re.compile(r"(?<!\bi )(?<!\bwe )(?<!\bthey )(?<!\bhe )(?<!\bshe )(?<!people )(?<!\bnot )(?<!n't )(?<!\bto )\bgive\b|\b(?:khila(?:iye|o|na|en|ein)|daa?l(?:iye|o|na|en|ein)|di(?:jiye|jie)|dena)\b|खिला(?:इए|एं|एँ|ओ|ना)|डाल(?:िए|ें|ना)|दीजिए|दें", re.IGNORECASE)
_YANTRA = re.compile(r"((?:[a-z]+\s+)?yantra)\b|यंत्र", re.IGNORECASE)
_DO = re.compile(
    r"\b(?:i (?:would )?(?:recommend|suggest|advise)|recommend\w*|suggest\w*|you (?:should|can|may|need to|must|have to)|(?:he|she|they) (?:should|can|must)|should (?:wear|take|do|chant|keep)|please (?:wear|chant|do|keep|donate)|wear (?:a |an |the |it|this)|take (?:a |an |the )?\w+|chant|recite|donate|feed|offer|light|keep a|also keep|do the|perform|(?:salah|sujhav|sujhaav|raay)\s+(?:d(?:unga|ungi|oonga|oongi|eta|eti|enge|ena|i|iya)|hai|yahi|yeh|ye)|(?:meri|mera|hamari|hamara)\s+(?:salah|sujhav|sujhaav|raay)"
    r"|pehn(?:na chahiye|iye|o|ein|lo|en)|pehen(?:na chahiye|iye|o| lena| lijiye| lo)|pahen(?:na chahiye|iye|o| lena| lijiye)|dhaa?ran (?:kare\w*|kar\w*|kijiye)|(?:kar(?:iye|en|ein|na chahiye|o|lena)|kijiye|kar (?:lijiye|len[a]?|lo|dijiye)|jaap kar\w*|padh(?:iye|o|en|na)|rakh(?:iye|o|en|na)|jala(?:iye|o|na)|chadha(?:iye|o|na)|chahiye|le (?:lijiye|lo|lena)))\b"
    r"|पहन(?:िए|ें|ना चाहिए|िये|ो)|धारण कर|कीजिए|करें|करिए|जाप|रखें|रखिए|चाहिए|सलाह (?:द|है)|सुझाव (?:द|है)", re.IGNORECASE)
_TO_DO = re.compile(r"\b(?:bol|jap|padh|sun|likh|gaa|kar|le|de|rakh|jala|chadha|pehn|pehen|pahan|pahen|pahn)(?:na|ni)(?:\s+(?:hai|hoga|hogi|rahega|padega))?\s*(?:[.,;!।]|$)|(?:बोल|पढ़|जप|कर|पहन|रख|जला|चढ़ा|ले|दे)ना(?:\s+(?:है|होगा))?\s*(?:[.,;!।]|$)", re.IGNORECASE)
_SAY = re.compile(r"\b(?:say|repeat|recite|chant|jap(?:iye|iyega|o|en|ein|e|na)|bol(?:iye|iyega|o|en|ein|na)|padh(?:iye|iyega|o|en|ein|na)|begin with|start with)\b|जप(?:िए|ें|ो|ना)|बोल(?:िए|ें|ो|ना)|पढ़(?:िए|ें|ो|ना)", re.IGNORECASE)
_WE_SAY = re.compile(r"\b(?:i|we|they|people|some)\s+(?:\w+\s+)?(?:say|repeat|recite|chant)\b", re.IGNORECASE)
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


_WHY = re.compile(r"\b(?:chart|kundli|kundali|house|bhav|dasha|mahadasha|dosh|dosha|weak|strong|kamzor|kamjor|mazboot|helps?|calm\w*|sha+nt\w*|strength\w*|supports?|balance\w*|good for|reduces?|removes?|for (?:your|his|her|their)|ke liye)\b|कमज़ोर|कमजोर|शांत|मजबूत|के लिए|दोष|दशा", re.IGNORECASE)


# The planet a stone is worn for, as the trade uses it. It only helps to recognise a reason; it is never told to anybody as a fact.
_PLANET_OF = {"ruby": "sun", "pearl": "moon", "red_coral": "mars", "emerald": "mercury", "yellow_sapphire": "jupiter", "diamond": "venus", "white_sapphire": "venus", "opal": "venus", "blue_sapphire": "saturn", "hessonite": "rahu", "cats_eye": "ketu"}
_STATE = re.compile(r"\b(?:weak\w*|strong|troubl\w*|disturb\w*|afflict\w*|difficult|unfavou?rable|low|sits?|stands?|placed|house|lord|rul(?:es|ing)|period|transit|dasha|mahadasha|sade ?sati|dosh\w*|needs?|support\w*|belongs|kamzor|kamjor|kharab|bhaa?ri|pareshan\w*|ashubh|neech|khana|ghar)\b|कमज़ोर|कमजोर|खराब|भारी|परेशान|दोष|दशा|घर", re.IGNORECASE)
_EFFECT = re.compile(r"\b(?:helps?|calm\w*|sha+nt\w*|peace\w*|strength\w*|supports?|balance\w*|good for|reduces?|removes?|brings?|easier)\b|शांत|शांति|मजबूत|मज़बूत", re.IGNORECASE)
_DENIED = re.compile(r"\b(?:not|no|never|cannot|can'?t|won'?t|nahi|nahin)\b|नहीं", re.IGNORECASE)


def _beside(mention: _Mention, against: bool) -> str | None:
    """The reason in the sentence next to the remedy: "Rahu is troubling him. He should wear a hessonite." Quoted as said."""
    from .verification import _sentence_at

    text = mention.line.text
    low, high = _sentence_at(text, mention.start)
    said = lambda part: [s for s in language.sentences(part) if not s.rstrip().endswith("?") and not language.team_risks(s) and not _DO.search(s)]  # noqa: E731
    before, after = said(text[:low]), said(text[high + 1:])
    if against:  # "The sun is the lord of your ascendant, so this stone would not suit you."
        for s in after[:2]:
            if (m := _BECAUSE.search(s)) and len(s[m.end():].split()) >= 3:
                return _quoted(s[m.end():])
            if (m := _THEREFORE.search(s)) and len(s[:m.start()].split()) >= 3:
                return _quoted(s[:m.start()])
        return None
    planets = {_PLANET_OF.get(mention.gem)} if mention.gem else set(g.keys("planet", mention.name))
    for s in (*before[-1:], *after[:1]):
        if planets & set(g.keys("planet", s)) and _STATE.search(s) and len(s.split()) >= 4:
            return _quoted(s)
    return next((_quoted(s) for s in after[:1] if _EFFECT.search(s) and not _DENIED.search(s) and len(s.split()) >= 4), None)


_LEADS_IN = re.compile(r"^(?:(?:and|so|now)\s+)?(?:the reason is(?: that)?|(?:that|this) is because|because|kyunki|iska kaaran (?:ye |yeh )?hai(?: ki)?)\s+", re.IGNORECASE)


def _quoted(said: str) -> str:
    said = _LEADS_IN.sub("", " ".join(said.split()).strip(" ,;.!?।"))
    return said[:1].upper() + said[1:]


def _own_words(text: str, mention: _Mention) -> str:
    """The sentence of a message that explains most: it names the chart, a planet or an effect. Quoted as said."""
    told = [s for s in language.sentences(text) if not s.rstrip().endswith("?")] or [text]
    best = max(told, key=lambda s: (2 * bool(_WHY.search(s)) + bool(g.keys("planet", s)) + (g.fold(mention.name.split()[0]) in {w for w, _, _ in g.tokens(s)}) / 2, len(s)))
    return " ".join(best.split()).strip(" ,;.!।")


# ---------------------------------------------------------------- mantras

MANTRA_OPEN = "Mantra (exact words to be confirmed)"
_MANTRA_WORDS = frozenset(
    "om aum namah namaha namo nama shivaya shivay bhagavate bhagwate vasudevaya vasudevay narayanaya narayanay narayana vishnave ramaya hanumate hanumataye ganapataye ganpataye ganeshaya gan gam durgayai durgaye lakshmyai laxmyai saraswatyai kalikayai"
    " suryaya ghrini adityaya hram hrim hreem hraum hroum som somaya chandraya shram shrim shreem shraum kram krim kreem kraum kroum bhaum bhaumaya mangalaya angarakaya bum budhaya bram brim breem braum broum gram grim greem graum groum"
    " gurave guruve brihaspataye dram drim dreem draum droum shum shukraya sham shanaishcharaya shanaischaraya shanicharaya pram prim preem praum proum ram rahave bhram bhrim bhreem bhraum bhroum kem ketave stram strim streem straum stroum sah saha klim kleem aim ye".split())
# Speech recognition often writes "on" or nothing for "Om". "Chant … namah" and "… namah 108 times" still show that it was a mantra.
_CHANTED = re.compile(
    r"\b(?:chant|recite|repeat|jaap|jap|mantra(?:\s+(?:is|hai))?|say)\s+((?:[a-z]+\s+){0,6}?[a-z]*nam(?:aha|ah|a|o))\b"
    r"|((?:\b[a-z]+\s+){1,4}?[a-z]*nam(?:aha|ah|a|o))\b\W+(?:\w+\W+){0,4}?(?:times|baar|bar|mala)\b", re.IGNORECASE)
# "Say the mantra of Mercury": recommended, but its words are not there
_WORDLESS = re.compile(r"\b(?:chant|recite|repeat|say|do|begin with|start with)\s+(?:the|a|this|that|your)\s+((?:\w+\s+){0,2}mantra(?:\s+(?:of|for)\s+(?:the\s+)?\w+)?)|\b((?:\w+\s+(?:ka|ke|ki)\s+)?mantra)\s+(?:ka\s+jaap\s+|ko\s+)?(?:bol|padh|jap|kar|kijiy|kariy)\w*", re.IGNORECASE)


def _mantra(said: str, spoken: bool, approved: list[str]) -> tuple[str, str | None]:
    """The name to show and, when the words are not certain, what was heard.

    Written messages are taken as they are. Speech recognition writes mantras by ear, so its spelling is replaced by an approved one,
    but only when every single word fits: no word is ever added, left out or guessed."""
    said = " ".join(said.split())
    if not spoken:
        return said, None
    words = re.findall(r"[a-z]+", said.lower())
    if words and all(w in _MANTRA_WORDS for w in words):
        return said, None
    for one in approved:
        right = re.findall(r"[a-z]+", one.lower())
        if len(right) == len(words) and fuzz.ratio(" ".join(words), " ".join(right)) >= 85 and all(fuzz.ratio(a, b) >= 65 for a, b in zip(words, right, strict=True)):
            return one, None
    return (said, None) if re.search(r"[\u0900-\u097f]", said) and not words else (MANTRA_OPEN, said)


def approved_mantras(base) -> list[str]:
    """As they are written in the approved references."""
    return list(dict.fromkeys(str(v) for (_, attribute), facts in base.facts.items() if attribute == "mantra" for f in facts for v in f.values)) if base else []


@dataclass
class _Mention:
    key: tuple
    name: str
    type: str
    gem: str | None
    line: Line
    start: int
    end: int
    heard: str | None = None


def _mentions(lines: list[Line], mantras: list[str]) -> list[_Mention]:
    """Every remedy named by the astrologer, found by vocabulary."""
    out: list[_Mention] = []
    for line in lines:
        text = line.text
        if line.role != "team":
            continue
        taken: list[tuple[int, int]] = []

        def add(key: tuple, name: str, kind: str, start: int, end: int, gem: str | None = None, heard: str | None = None, taken=taken) -> None:
            if any(start < e and s < end for s, e in taken):
                return
            taken.append((start, end))
            out.append(_Mention(key, name, kind, gem, line, start, end, heard))  # noqa: B023

        for key, start, end in g.find("gemstone", text):
            add(("gem", key), g.label("gemstone", key), "gemstone", start, end, key)
        spoken = line.start_ms is not None
        named = [(str(s.value), s.start, s.start + len(s.text)) for s in slots.extract(text) if s.attribute == "mantra"]
        if spoken:
            named += [(m.group(1) or m.group(2), m.start(1) if m.group(1) else m.start(2), m.end(1) if m.group(1) else m.end(2)) for m in _CHANTED.finditer(text)]
        for said, start, end in named:
            name, heard = _mantra(said, spoken, mantras)
            add(("mantra", g.fold(name)), name, "mantra", start, end, heard=heard)
        if not named and not any(re.search(pattern, text, re.IGNORECASE) for pattern in _CHANTS.values()) and (m := _WORDLESS.search(text)):
            add(("mantra", g.fold(MANTRA_OPEN)), MANTRA_OPEN, "mantra", m.start(), m.end(), heard=m.group(1) or m.group(2))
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
        for m in _GIVE_TO.finditer(text):
            thing = re.sub(r"^(?:also|some|a|an|the)\s+", "", " ".join(m.group(1).split()), flags=re.IGNORECASE)
            add(("donation", g.fold(thing.split()[-1])), f"Donate {thing}", "donation", m.start(), m.end())
        for animal, pattern in _FEEDS.items():
            for m in pattern.finditer(text):
                food = " ".join((m.group(1) or m.group(2) or "").split())
                add(("donation", animal), f"Feed {food} to {animal}" if _FOOD.match(food) else f"Feed {animal}", "donation", m.start(), m.end())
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
    if _DO.search(clause) or (mention.type == "donation" and _GIVES_ADVICE.search(clause)) or (_TO_DO.search(clause) and not _OWN_PLAN.search(clause)) or (mention.type == "mantra" and _SAY.search(clause) and not _WE_SAY.search(clause)):
        return "recommended"
    return None


def _joined(mentions: list[_Mention], at: dict[str, int]) -> list[_Mention]:
    """A mantra that was understood in one place and garbled or only mentioned in another is the same mantra."""
    clear = [x for x in mentions if x.type == "mantra" and not x.heard and re.match(r"om\b|aum\b|ॐ|ओम", x.name, re.IGNORECASE)]
    for x in mentions:
        if not x.heard:
            continue
        planet = set(g.keys("planet", x.heard))
        if "mantra" in x.heard.lower():  # "the mantra of Mercury"
            same = [c for c in clear if planet & set(g.keys("planet", c.name))] if planet else [c for c in clear if len({c.key for c in clear}) == 1]
        else:
            same = [c for c in clear if fuzz.ratio(g.fold(x.heard), g.fold(c.name)) >= 60]
        if same:
            nearest = min(same, key=lambda c: abs(at[c.line.ref] - at[x.line.ref]))
            x.key, x.name, x.heard = nearest.key, nearest.name, None
    return mentions


def find_remedies(lines: list[Line], ask=None, mantras: list[str] | None = None) -> list[Remedy]:
    """One entry per remedy. Rules find them, read the instructions and quote the reason; `ask` may settle unclear ones.

    ask(name, mentions, status) returns {"status": ..., "reason_ref": ...} from the language model. It only judges and
    points; the reason shown is always the astrologer's own sentence.
    """
    at = {l.ref: i for i, l in enumerate(lines)}
    groups: dict[tuple, list[_Mention]] = {}
    for mention in _joined(_mentions(lines, mantras or []), at):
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
            if reason := _reason(x.line.text, x.start, x.end) or (_beside(x, status == "advised_against") if status in ("recommended", "advised_against") else None):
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
        remedy = Remedy(first.name, first.type, status, refs, first.gem, reason, reason_refs, [], notes, first.heard)
        if first.heard:
            notes.append(f"Heard as “{first.heard}”.")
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
                shown = _times(s) if s.attribute == "count" else _value(s.attribute, s.value)
                details[s.attribute] = {"attribute": s.attribute, "label": "Day" if s.attribute == "day" else INSTRUCTIONS[s.attribute], "value": shown[0].upper() + shown[1:], "refs": [x.line.ref], "conflict": False}
        when = re.search(r"\b(?:before (?:sleeping|bed|sunrise|eating)|every (?:day|morning|evening|night)|daily|roz|once a (?:day|week)|sone se pehle)\b", x.line.text[low:high], re.IGNORECASE)
        if when and "time" not in details:
            details["time"] = {"attribute": "time", "label": "Time", "value": when.group()[0].upper() + when.group()[1:], "refs": [x.line.ref], "conflict": False}
    if remedy.type == "mantra" and "count" not in details:
        for found in _repetitions(remedy, lines, at):
            details["count"] = found
    return [details[k] for k in ("count", "day", "time") if k in details]


_ADVICE = re.compile(r"\b(?:wear|chant|donate|take|fast|puja|mantra|recommend|suggest|remedy|pehn\w*|pehen\w*|pahen\w*|jaap|daan|upay)\b|पहन|जाप|दान|उपाय", re.IGNORECASE)


_THIS_STONE = re.compile(r"\b(?:this|that|such an?|yeh?|yah|woh?|vah|is|us)\s+(?:gem(?:stone)?|stone|ring|ratna?|nagina|nag|patt?har|angoothi|anguthi)\b|(?:यह|ये|वह|वो|इस|उस)\s+(?:रत्न|पत्थर|अंगूठी)", re.IGNORECASE)


def _with_name(sentence: str, line: Line, before: Line | None) -> str | None:
    """"This stone would not suit you" alone says nothing, and beside another stone it misleads. None when it is not clear which stone is meant."""
    this = _THIS_STONE.search(sentence)
    if not this or g.keys("gemstone", sentence):
        return sentence
    named = g.keys("gemstone", line.text) or (g.keys("gemstone", before.text) if before else [])
    return f"{sentence[:this.end()]} [{g.label('gemstone', named[0])}]{sentence[this.end():]}" if len(named) == 1 else None


def chart_statements(lines: list[Line]) -> list[dict]:
    """What the astrologer said about the chart, word for word. Remedies and advice are listed elsewhere."""
    from .verification import _CHART

    out = []
    for i, line in enumerate(lines):
        if line.role != "team":
            continue
        for sentence in language.sentences(line.text):
            plain = " ".join(sentence.split())
            if not plain.endswith("?") and g.keys("planet", plain) and _CHART.search(plain) and not _ADVICE.search(plain) and (plain := _with_name(plain, line, lines[i - 1] if i else None)):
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


_NOT_A_STONE = re.compile(r"rudraks\w*|bracelet|kada\b|kavach|yantra|thread|dhaa?ga|kalava|रुद्राक्ष|धागा", re.IGNORECASE)


def without_stone(lines: list[Line]) -> dict | None:
    """Wearing instructions that were given although nobody can say for which gemstone, for example because its name was not understood."""
    from .verification import subject_at

    found: dict[str, list[str]] = {}
    refs: list[str] = []
    for i, line in enumerate(lines):
        if line.role != "team" or line.text.rstrip().endswith("?") or not _WEAR.search(line.text) or _NOT_A_STONE.search(line.text):
            continue
        for s in slots.extract(line.text):
            if s.attribute in ("weight_ratti", "weight_carat", "metal", "finger", "hand") and subject_at(lines, i, s.start, window=10) is None:
                shown = _value(s.attribute, s.value)
                if shown not in found.setdefault(s.attribute, []):
                    found[s.attribute].append(shown)
                refs.append(line.ref)
    if len(found) < 2:  # one stray word such as "gold" is not an instruction
        return None
    place = {"metal": "in ", "finger": "on the "}
    return {"text": ", ".join(place.get(a, "") + " or ".join(v).lower() for a, v in found.items()), "refs": list(dict.fromkeys(refs))[:5]}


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
        for sentence in language.sentences(line.text):
            if (found := _PREPARE.search(sentence)) and not sentence.endswith("?") and (gem := subject_at(lines, i, line.text.find(sentence) + found.start(), window=10)):
                per.setdefault((gem, "before"), []).append(short(sentence.strip(" .!।"), 200))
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
            conflict = attribute != "before" and any(not (a & b) for i, a in enumerate(sets) for b in sets[i + 1:]) or any(len(v) > 1 and not either and attribute in ("finger", "hand", "day") for v, _, either in mentions)
            values = list(dict.fromkeys(v for vs, _, _ in mentions for v in vs))
            shown = [v if attribute == "duration" else f"“{v}”" if attribute == "before" else _value(attribute, v) for v in values]
            out.setdefault(gem, []).append({"attribute": attribute, "label": INSTRUCTIONS[attribute], "value": (" / " if conflict else ", " if attribute in ("time", "before") else " or ").join(shown), "refs": list(dict.fromkeys(r for _, r, _ in mentions)), "conflict": conflict})
    return out


def _times(count) -> str:
    """"one hundred and eight times" -> "108 times"."""
    text = " ".join(count.text.split())
    spoken = next(iter(g.numbers(text)), None)
    return f"{spoken[0]:g}{text[spoken[2]:]}" if spoken and spoken[1] == 0 else text


def _repetitions(remedy: Remedy, lines: list[Line], at: dict[str, int]) -> list[dict]:
    for ref in remedy.refs:
        for line in lines[at[ref]:at[ref] + 3]:
            if line.role == "team":
                counts = [s for s in slots.extract(line.text) if s.attribute == "count"]
                if counts:
                    return [{"attribute": "count", "label": "Repetitions", "value": _times(counts[0]), "refs": [line.ref], "conflict": False}]
    return []


# ---------------------------------------------------------------- customer summary

_NOT_FOR_OVERVIEW = re.compile(r"astrolog|recommend|suggest|advi[sc]|wear|\bstone|gem|remed|puja|pooja|mantra|\bring\b|guarantee|promis|assur|sure(?:ly)?\b|certain|definite", re.IGNORECASE)
_WILL = re.compile(r"\bwill\b|\bgoing to\b", re.IGNORECASE)
_ASKING = re.compile(r"\b(?:whether|when|if|what|how|why|who)\b", re.IGNORECASE)


def allowed_overview(text: str, said: list[str]) -> bool:
    """The first sentence says why the customer came. A promise, a stone or an instruction has no place in it, and neither has anything nobody said."""
    if not text or _NOT_FOR_OVERVIEW.search(text) or g.keys("gemstone", text) or language.team_risks(text) or unsupported_details(text, said):
        return False
    return all(_ASKING.search(text[:m.start()]) for m in _WILL.finditer(text))  # "whether they will get the job" is a question, "the loan will be gone" is a promise


def _overview(facts: dict, remedies: list[Remedy], stone_open: bool) -> str:
    stones = [r.name for r in remedies if r.status == "recommended" and r.type == "gemstone"]
    others = sum(r.status == "recommended" and r.type != "gemstone" for r in remedies)
    told = [*stones, *([("another remedy" if stones else "a remedy") if others == 1 else "other remedies" if stones else "remedies"] if others else [])]
    if told:
        second = f"Your astrologer recommended {', '.join(told[:-1])}{' and ' if len(told) > 1 else ''}{told[-1]}. You find the details below."
    else:
        second = "" if stone_open or any(r.status == "unclear" for r in remedies) else "No gemstone or remedy was clearly recommended."
    return f"{facts.get('overview') or ''} {second}".strip()


def unclear_passages(lines: list[Line]) -> list[Line]:
    """What somebody from the team, or somebody unknown, said and nobody could understand."""
    return [l for l in lines if l.role in ("team", "unknown") and ("unclear" in l.flags or re.search(r"\[unclear", l.text, re.IGNORECASE))]


_ABOUT_A_STONE = re.compile(r"\b(?:gem\w*|stone|ratna|nag|nagina|patt?har)\b|रत्न|पत्थर", re.IGNORECASE)


def _stone_not_understood(remedies: list[Remedy], lines: list[Line]) -> list[str]:
    """Passages about a stone that were not understood. Then nobody can say that no stone was recommended."""
    if any(r.type == "gemstone" and r.status in ("recommended", "unclear") for r in remedies):
        return []
    return [l.ref for l in unclear_passages(lines) if _ABOUT_A_STONE.search(l.text) or g.keys("gemstone", l.text)]


def customer_report(facts: dict, remedies: list[Remedy], lines: list[Line], base, conflicts: list[dict]) -> dict:
    clarify: list[dict] = []
    if loose := without_stone(lines):
        clarify.append({"text": f"Wearing instructions were given ({loose['text']}), but it was not clear for which gemstone. Please confirm with your astrologer.", "refs": loose["refs"], "about": "gemstones"})
    if refs := _stone_not_understood(remedies, lines):
        clarify.append({"text": "Something was said about a gemstone that could not be understood. Please ask your astrologer what was meant.", "refs": refs[:5], "about": "gemstones"})
    gemstones, practices, others = [], [], []
    for r in remedies:
        if r.status == "unclear":
            clarify.append({"text": f"Whether {r.name} is recommended for you was not clear. Please confirm with your astrologer.", "refs": r.refs[:3], **({"about": "gemstones"} if r.type == "gemstone" else {})})
            continue
        if r.status != "recommended":
            continue
        if r.heard:
            clarify.append({"text": "A mantra was recommended, but its exact words are not certain. Please ask your astrologer for them.", "refs": r.refs[:3]})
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
        "overview": _overview(facts, remedies, any(c.get("about") == "gemstones" for c in clarify)), "observations": [{"text": o["text"][:1].upper() + o["text"][1:], "refs": o["refs"]} for o in facts.get("observations", []) if not language.team_risks(o["text"])],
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
    shown = g.fold(" ".join(text for place, text in texts(content) if place not in ("Overview", "Key observations")))  # named there only is not enough
    stones = set(g.keys("gemstone", " ".join(i.get("name", "") for i in content.get("gemstones", []))))
    out = []
    for r in remedies:
        if r["status"] not in _LEFT_OUT or (r["type"] == "gemstone" and set(g.keys("gemstone", r["name"])) & stones) or g.fold(r["name"]) in shown:
            continue
        out.append({"severity": "confirm", "code": "left_out", "place": "Gemstones" if r["type"] == "gemstone" else "Mantras and rituals" if r["type"] in ("mantra", "ritual") else "Other remedies",
                    "message": f"{r['name']} {_LEFT_OUT[r['status']]} ({', '.join(r['refs'][:3])}). It is not in the summary. Add it if it belongs there."})
    return out


def review_checks(content: dict, lines: list[Line], claims: list[dict], remedies: list[dict] | None = None, recognised: bool = False) -> list[dict]:
    """What a reviewer must fix or confirm before a summary can be approved. recognised: the text comes from speech recognition."""
    checks: list[dict] = []
    spoken = [l.text for l in lines]
    said = {phrase.lower() for text in spoken for phrase in _INTERNAL.findall(text)}  # "I am losing confidence" is the customer's own wording
    for place, text in texts(content):
        if found := next((f for f in _INTERNAL.finditer(text) if f.group().lower() not in said), None):
            checks.append({"severity": "block", "code": "internal_information", "place": place, "message": f"“{found.group()}” looks like internal information. Remove it before approving."})
        if place not in ("To confirm", "Personal note") and (risk := next(iter(language.team_risks(text)), None)):
            checks.append({"severity": "confirm", "code": "promise", "place": place, "message": f"“{short(risk.match, 90)}” reads like a promise or puts pressure on the customer. Leave it out or word it differently."})
        missing = unsupported_details(text, spoken)
        if missing:
            checks.append({"severity": "confirm", "code": "not_in_transcript", "place": place, "message": f"{', '.join(f'“{x}”' for x in missing[:4])} does not appear in the transcript."})
    if unclear := unclear_passages(lines):
        checks.append({"severity": "confirm", "code": "unclear_passages", "place": "Whole summary", "message": f"{many(len(unclear), 'passage was', 'passages were')} not understood ({', '.join(l.ref for l in unclear[:8])}). Check the original there: a remedy or an instruction may be missing."})
    for r in remedies or []:
        if r.get("heard") and r["status"] == "recommended":
            checks.append({"severity": "confirm", "code": "mantra_words", "place": "Mantras and rituals", "message": f"The exact words of a mantra are not certain. Understood was only “{r['heard']}” ({', '.join(r['refs'][:3])}). Write them down after checking, or leave the point open."})
    checks += _left_out(content, remedies or [])
    recommended = " ".join(i.get("name", "") for i in content.get("gemstones", []))
    stones = set(g.keys("gemstone", recommended))
    for key in g.keys("gemstone", content.get("overview") or ""):
        if key not in stones:
            checks.append({"severity": "confirm", "code": "overview_differs", "place": "Overview", "message": f"The overview names {g.label('gemstone', key)}, but it is not among the recommended gemstones below."})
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
    if recognised:
        checks.append({"severity": "info", "code": "recognised_speech", "place": "Whole summary", "message": "The text comes from speech recognition, which mishears some words. Compare names, numbers and quotes with the recording."})
    unique, seen = [], set()
    for c in checks:
        if (c["code"], c["message"]) not in seen:
            seen.add((c["code"], c["message"]))
            unique.append(c)
    return unique
