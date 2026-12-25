"""Splits a customer's question into the details it asks for and checks which of them later replies gave.

"What is the price, is it from Zambia, and do you accept returns?" holds three asks. A reply that only gives the
price answers one of three. Asks this vocabulary does not know are left for the language model to judge.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from . import language, slots

_I = re.IGNORECASE
_YES_NO_REPLY = re.compile(
    r"^\W*(?:(?:hello|namaste|hi|sir|madam|ma'?am|ji|ok(?:ay)?)\W+)*(?:yes|yeah|yep|no|nope|haan?|ji\W+haan?|haanji|nahi|nahin|bilkul|sure|of course|certainly|definitely|zaroor|zarur|not (?:at all|possible|available|needed|required|necessary|included)|no need|हाँ|हां|जी|नहीं|नही|बिल्कुल|ज़रूर|जरूर)(?![a-z])", _I)
_WH = re.compile(r"\b(?:what|which|when|where|why|who|how|kaun ?s[aei]|kon ?s[aei]|konsa|kaise|kaisa|kaisi|kab|kahan|kaha|kitn[aei]|kyun|kyu|kyon|kis|kya (?:hai|hoga|kar[uo]\w*|rate|price|matlab))\b|कैसे|कब|कहाँ|कहां|कितन|क्यों|किस|कौन|क्या है|क्या होगा", _I)
# "That cannot be promised" is an honest and complete answer to "will this surely work?". "I will find out" is not.
_CANNOT_SAY = re.compile(r"\b(?:nahi|nahin)\s+(?:keh|kah|bol)\s+(?:sakt\w*|sakenge)|\b(?:can(?:no|')?t|cannot|can not|could not|won'?t|will not)\s+(?:say|promise|guarantee|claim|assure)\b|\b(?:no|not a|nobody can|no one can)\s+(?:guarantee|promise)\b|\bguarantee\w*\s+(?:nahi|nahin|nhi)\b|\b(?:it |that |this |yeh |ye )?(?:depends|varies|differs)\b|\b(?:depend karta|alag alag|alag hota)\b|\b(?:zaroori|jaruri|pakka) nahi\b|नहीं कह सक|गारंटी नहीं|निर्भर करता|ज़रूरी नहीं|जरूरी नहीं", _I)
_FINDS_OUT = re.compile(r"\blet me (?:check|ask|find)|\b(?:will|'ll) (?:check|ask|find out|get back|confirm)|\b(?:check|pata|confirm) kar(?:ke|ta|ti|kar)?\b|\bpooch\s*kar|\bpuch\s*kar|पूछकर|पता कर", _I)
# "I asked about Dubai" repeats a question that was passed over
_AGAIN = re.compile(r"\bi (?:had |have |already |just )*(?:asked|was asking|am asking|meant|wanted to know)\b|\byou (?:did not|didn'?t|have not|haven'?t|still have not) (?:answer\w*|repl\w+|tell|told|say|said|mention\w*)\b|\bmy question (?:was|is)\b|\b(?:maine|mene|main ne|mainne)\b[^.?!]{0,30}\b(?:pucha|poocha|puchha|poochha)\b|\b(?:jawab|javab|answer) (?:nahi|nahin) (?:diya|mila|aaya)\b|मैंने[^.?!]{0,30}पूछा|जवाब नहीं", _I)
_EARLIER = re.compile(r"\b(?:my|mere|meri|mera|other|baaki|baki|previous|earlier|pehle wale|rest of the|remaining|both|dono)\b[^.?!]{0,24}\b(?:questions?|sawal\w*|sawaal\w*|queries|query|points?)\b|(?:बाकी|दूसरे|मेरे)[^.?!]{0,20}(?:सवाल|प्रश्न)", _I)
_FREE = re.compile(r"\b(?:free|muft|no (?:extra )?charge|koi charge nahi)\b|मुफ़्त|मुफ्त", _I)
_WHEN = re.compile(r"\b(?:today|tonight|tomorrow|kal|aaj|parso|next week|agle hafte|same day)\b|कल|आज|परसों", _I)


_EFFECT = r"asar|effect\w*|results?\b|fayda|faayda|fark\b|farak|difference|improve\w*|start(?:s)? working|kaam kar\w*"
_ARRIVES = re.compile(r"deliver|reach|arriv|receiv|ship|dispatch|pahunch|pahuch|milega|milegi|mil jay|aa jay|मिल|पहुँच|पहुंच|डिलीवर", _I)


def _slot(*names: str) -> Callable[[str], bool]:
    return lambda text: any(s.attribute in names or (s.attribute.startswith("price") and "price" in names) for s in slots.extract(text))


def _says(pattern: str) -> Callable[[str], bool]:
    compiled = re.compile(pattern, _I)
    return lambda text: bool(compiled.search(text))


_RETURNS_TOLD = _says(r"return|refund|exchange|replac|wapas|vapas|money back|\bcollect|pick(?:ed|s)?[ -]?(?:it )?up|le (?:jaye|jayi|jae|aaye)[a-z]*|वापस|रिटर्न")


def _returns_told(text: str) -> bool:
    return _RETURNS_TOLD(language.NO_WISH_TO_RETURN.sub(" ", text))


@dataclass(frozen=True)
class Ask:
    key: str
    label: str
    asked: re.Pattern
    given: Callable[[str], bool]
    yes_no: bool = False  # "yes" or "no" is a complete answer


def _ask(key: str, label: str, asked: str, given: Callable[[str], bool], yes_no: bool = False) -> Ask:
    return Ask(key, label, re.compile(asked, _I), given, yes_no)


ASKS = [
    _ask("price", "the price", r"\b(?:prices?|costs?|rates?|how much|charges?|fees?|daam|keemat|kimat|kitne (?:ka|ki|me|mein|rupa\w+)|kitna (?:hoga|lagega|padega|charge|paisa))\b|कीमत|दाम|कितने (?:का|की|में|रुपये)|कितना (?:होगा|लगेगा)|मूल्य", lambda t: _slot("price")(t) or bool(_FREE.search(t)) or slots.price_alone(t) is not None),
    _ask("delivery", "the delivery time", r"\b(?:how (?:many|long)[^.?!]{0,25}(?:day|deliver|reach|arrive|take|ship)\w*|when will (?:it|i|my|the)[^.?!]{0,30}(?:arrive|reach|come|get|receive|deliver)|delivery (?:time|date|kab|kitne)|kitne din(?:o)? (?:me|mein|lag)|kab (?:tak )?(?:milega|milegi|mil jayega|aayega|ayega|pahunch\w*|deliver)|deliver\w* (?:kab|kitne))\b|कितने दिन|कब (?:तक )?(?:मिलेगा|मिलेगी|आएगा|पहुँचेगा)",
         lambda t: any(_slot("days", "weeks", "months", "hours")(x) or (_ARRIVES.search(x) and (_slot("day")(x) or _WHEN.search(x))) for x in language.sentences(t))),
    _ask("effect", "when to expect a result", rf"\b(?:kab|kitne|kitna|how (?:long|soon|many)|when)\b[^.?!]{{0,40}}(?:{_EFFECT})|(?:{_EFFECT})[^.?!]{{0,25}}\b(?:kab|kitne|how (?:long|soon)|when)\b|(?:कब|कितने|कितना)[^.?!]{{0,30}}(?:असर|फायदा|फ़ायदा|परिणाम)",
         lambda t: any(_slot("days", "weeks", "months")(x) or re.search(rf"(?:{_EFFECT}|असर|फायदा|फ़ायदा|परिणाम)[^.?!]*(?:alag|differ|var(?:y|ies)|depend|guarant|fix|nahi|not|अलग|नहीं)|(?:alag|differ|var(?:y|ies)|depend)[^.?!]*(?:{_EFFECT}|person|vyakti|insaan)", x, _I) for x in language.sentences(t))),
    _ask("finger", "which finger", r"\b(?:which|what|kis|kaun ?si|konsi)\b[^.?!]{0,14}\b(?:finger|ungli|ungali)\b|किस उ[ंँ]गली|कौन ?सी उ[ंँ]गली", _slot("finger")),
    _ask("metal", "which metal", r"\b(?:which|what|kis|kaun ?si|konsi)\b[^.?!]{0,14}\b(?:metal|dhatu)\b|\b(?:gold|silver|sone|chandi)\s+(?:or|ya)\s+(?:gold|silver|sone|chandi|panchdhatu)\b|किस धातु", _slot("metal")),
    _ask("day", "which day", r"\b(?:which|what|kis|kaun ?se)\b[^.?!]{0,10}\b(?:day|din)\b|किस दिन|कौन ?से दिन", _slot("day")),
    _ask("weight", "the weight", r"\b(?:how many|kitn[ei]|what|which)\s+(?:ratti|rati|carats?|weight)\b|\b(?:weight|wajan|vajan)\s+(?:kitna|kya)\b|कितने रत्ती|कितना वज़?न", _slot("weight_ratti", "weight_carat")),
    _ask("count", "how many times", r"\b(?:how many times|kitni (?:baar|bar|mala)|kitne (?:jaap|jap))\b|कितनी बार", _slot("count")),
    _ask("certificate", "the certificate", r"\b(?:certificat\w*|certified|lab report)\b|सर्टिफिकेट|प्रमाण ?पत्र", _says(r"certificat|certified|\blab\b|laborator|report|सर्टिफिकेट|प्रमाण"), True),
    _ask("origin", "where it is from", r"\b(?:origin|where (?:is|does|did)[^.?!]{0,25}from|kahan (?:ka|ki|se)|kaha (?:ka|ki|se)|from which (?:country|place)|(?:is|are) (?:it|this|the|your)[^.?!]{0,25} from)\b|कहाँ (?:का|की|से)|कहां (?:का|की|से)", lambda t: _slot("origin")(t) or bool(re.search(r"\borigin\b", t, _I))),
    _ask("treatment", "whether it is treated", r"\b(?:un)?(?:heated|treated|treatment)\b|हीटेड", _says(r"heat|treat|\boil|हीट|ट्रीट"), True),
    _ask("nature", "whether it is genuine", r"\b(?:is|are|ye|yeh|kya|will)\b[^.?!]{0,40}\b(?:natural|original|genuine|real|asli|nakli|fake|authentic)\b|\b(?:asli|original|genuine|natural|real)\b[^.?!]{0,16}\b(?:hai|he|h|hoga|na)\b|how (?:will|do|can) i know[^.?!]{0,30}(?:genuine|real|original|natural|fake)|असली|नकली",
         lambda t: _slot("nature")(t) or bool(re.search(r"certificat|\blab\b|laborator|सर्टिफिकेट", t, _I)), True),
    _ask("discount", "a discount", r"\b(?:discount|concession|(?:any|koi) offer|(?:best|last|final|lowest) price|(?:price|rate|daam) (?:kam|less)|kam (?:kar\w*|karo\w*|ho (?:sakta|jayega)|karenge)|kuch kam|bargain|negotiab\w+)\b|छूट|डिस्काउंट|कम कर",
         _says(r"discount|\boffer\b|\boff\b|fixed|concession|special price|best price|kam (?:nahi|kar|ho)|(?:%|percent)|छूट|डिस्काउंट|कम (?:नहीं|कर)"), True),
    _ask("payment", "how it can be paid", r"\b(?:instal?ments?|emi|kist\w*|part payment|cash on delivery|cod|(?:pay|payment)[^.?!]{0,20}(?:later|half|parts?|online|cash|card|upi|kaise|how)|how (?:can|do|should) (?:i|we) pay)\b|किस्त|भुगतान कैसे",
         _says(r"instal?ment|\bemi\b|\bkist|\bcod\b|cash|\bupi\b|\bcard\b|payment|\bpay\b|prepaid|advance|transfer|किस्त|भुगतान|पेमेंट"), True),
    _ask("photo", "a photo or video", r"\b(?:send|share|show|see|need|want|have|please|pls|plz|kindly|more|real|actual|koi|bhej\w*|dikha\w*)\b[^.?!]{0,25}(?<!in the )(?<!like the )(?<!as the )\b(?:photos?|pics?|pictures?|images?|videos?)\b|\b(?:photos?|pics?|pictures?|images?|videos?)\s+(?:please|pls|plz|bhej\w*|dikha\w*|send|share|chahiye|mil\w*|hai|available)\b|फोटो (?:भेज|दिखा)",
         _says(r"photo|\bpics?\b|picture|image|video|not included in export|no readable text|\blink\b|https?://|फोटो|वीडियो"), True),
    _ask("returns", "the return policy", r"\b(?:returns?|refund|exchange|replace(?:ment)?|wapas|vapas|money back)\b|वापस|रिटर्न", _returns_told, True),
    _ask("availability", "whether it is available", r"\b(?:do you (?:have|sell|keep)|is (?:it|this) available|available|in stock|stock (?:me|mein)|milega kya|mil jayega|mil sakta|rakhte (?:ho|hain))\b|उपलब्ध|मिल (?:जाएगा|सकता)", _says(r"\b(?:available|in stock|stock (?:me|mein)|we have|out of stock|not available|mil jayega|hamare paas)\b|उपलब्ध"), True),
]


# Where one question ends and the next begins: "does it have a certificate, can I pay in parts, and do you ship to Dubai?"
_ASKING = re.compile(r"^\s*(?:(?:and|also|aur|but|so|then|ok(?:ay)?|please|secondly|firstly|और|तो)\s+)*(?:(?:what|which|who|whom|whose|where|when|why|how)\b(?:\s+\S+){0,3}?\s+(?:is|are|was|were|do|does|did|can|could|will|would|should|may|has|have)\b|what about\b|how (?:much|many|long|soon|far)\b|(?:do|does|did|is|are|was|can|could|will|would|should|may|shall|have|has)\s+(?:you|i|we|it|this|that|there|these|those|they|he|she|the|your|my|any|a|an)\b)", _I)
_HINDI_ASKING = re.compile(r"\b(?:kya|kab|kahan|kahaan|kaha|kaise|kaisa|kaisi|kitn[aei]|kaun|kon|konsa|kaunsa|kis|kyun|kyu|kyon)\b|क्या|कब|कहाँ|कहां|कैसे|कैसा|कितन|कौन|किस|क्यों", _I)
_JOINT = re.compile(r"\s*[,;]\s*(?:(?:and|also|aur|plus|&|और)\s+)?|\s+(?:and|aur|plus|&|और)\s+(?:also\s+|then\s+)?", _I)


def clauses(sentence: str) -> list[str]:
    """Splits a sentence that asks several things. Both sides of a joint must be questions of their own."""
    out, start = [], 0
    for m in _JOINT.finditer(sentence):
        left, right = sentence[start:m.start()], sentence[m.end():]
        ahead = _JOINT.split(right, maxsplit=1)[0]
        if all(_ASKING.match(x) or _HINDI_ASKING.search(x) for x in (left, ahead)):
            out.append(left.strip())
            start = m.end()
    out.append(sentence[start:].strip())
    return [c for c in out if re.search(r"\w", c)]


@dataclass
class Part:
    text: str
    asks: list[Ask] = field(default_factory=list)
    yes_no: bool = False
    earlier: bool = False  # points back to questions asked before
    sentence: str = ""  # the whole sentence it was said in
    request: bool = False  # "photo bhejo": a polite "sure" is no answer to it


def parts(text: str) -> list[Part]:
    """Question sentences in one message, each with the details it asks for. Greetings and chasers are left out."""
    if language.is_chaser(text):
        return []
    found = []
    for whole, sentence, several in ((s, c, len(cs) > 1) for s in language.sentences(text) for cs in [clauses(s)] for c in cs):
        again = _AGAIN.search(sentence)
        if not again and not several and not language.is_question(sentence) and not language.is_request(sentence):
            continue
        asks = [a for a in ASKS if a.asked.search(sentence)]
        if any(a.key == "effect" for a in asks) and not re.search(r"deliver|reach|arriv|pahunch|pahuch|parcel|courier|order|डिलीवर|पहुँच|पहुंच", sentence, _I):
            asks = [a for a in asks if a.key != "delivery"]  # "in how many days will I see a result?"
        if any(a.key == "payment" for a in asks) and re.search(r"\b(?:cod|cash on delivery|emi|instal?ments?)\b[^.?!]{0,12}\bavailable\b", sentence, _I):
            asks = [a for a in asks if a.key not in ("availability", "delivery")]  # "COD available?" is about paying
        request = not language.is_question(sentence) and language.is_request(sentence)
        part = Part(sentence, asks, bool(not _WH.search(sentence) and not again and not (request and not asks)), bool(_EARLIER.search(sentence)), sentence=whole, request=request)
        found.append(part)
    return found


@dataclass
class Judgement:
    status: str | None  # answered | partly | unanswered, or None when the model has to judge
    ref: str | None
    missing: list[str]
    open_asks: list[Ask]
    undecided: list[Part] = field(default_factory=list)  # for the model, one question each
    given: int = 0  # details that were asked for and given


def judge(found: list[Part], replies: list, earlier_open: list[Ask]) -> Judgement:
    """replies: later lines from the team, oldest first. earlier_open: asks still open from the previous question."""
    asks: list[Ask] = []
    unknown = []
    for part in found:
        if part.earlier and not part.asks:
            asks += [a for a in earlier_open if a not in asks]
            if not earlier_open:
                unknown.append(part)
        elif part.asks:
            asks += [a for a in part.asks if a not in asks]
        else:
            unknown.append(part)
    first = replies[0] if replies else None
    yes_no = sum(p.yes_no for p in found)  # a single "yes" can only answer a single yes/no question
    direct = bool(first and yes_no <= 1 and (_YES_NO_REPLY.search(first.text) or (_CANNOT_SAY.search(first.text) and not _FINDS_OUT.search(first.text))))
    given: dict[str, str] = {}
    for a in asks:
        hit = next((r.ref for r in replies if a.given(r.text)), None)
        sent_later = a.key == "photo" and any(p.request and a in p.asks for p in found)
        if hit is None and direct and a.yes_no and not sent_later and sum(x.yes_no for x in asks) == 1 and not any(p.asks and _WH.search(p.text) and a in p.asks for p in found):
            hit = first.ref
        if hit:
            given[a.key] = hit
    undecided = [p for p in unknown if not (direct and p.yes_no)]
    left = [a for a in asks if a.key not in given]
    missing = [a.label for a in left]
    if undecided:
        return Judgement(None, next(iter(given.values()), None), missing, left, undecided, len(given) + len(unknown) - len(undecided))
    done = len(given) + (len(unknown) if direct else 0)
    total = len(asks) + len(unknown)
    status = "answered" if done == total else "partly" if done else "unanswered"
    return Judgement(status, next(iter(given.values()), first.ref if direct and unknown else None), missing, left, [], done)
