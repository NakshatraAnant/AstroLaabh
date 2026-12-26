"""Finds wearing instructions, prices and policies in a sentence using vocabulary rules, not a model."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from . import glossary as g

_UNIT = {
    "weight_ratti": r"ratti|rati|रत्ती", "weight_carat": r"carats?|karats?|cts?|कैरेट|kairat",
    "count": r"times|baar|bar|बार|mala|maala|माला|jaap|jap|जाप", "days": r"(?:(?:working|business|calendar|kaam ?kaaji|kaam ke|karya) )?(?:days?|din|diwas|divas)|दिन|कार्य ?दिवस", "weeks": r"weeks?|hafte|hafta|हफ्ते", "months": r"months?|mahine|mahina|महीने",
    "hours": r"hours?|hrs?|ghante|घंटे", "percent": r"%|percent|pratishat|प्रतिशत",
}
_AFTER = {k: re.compile(rf"^\s*[-–]?\s*(?:to\s+|se\s+)?(?:{v})(?![a-z])", re.IGNORECASE) for k, v in _UNIT.items()}
_MONEY_BEFORE = re.compile(r"(?:₹|rs\.?|inr|rupees|rupaye|रु\.?|रुपये)\s*$", re.IGNORECASE)
_MONEY_AFTER = re.compile(r"^\s*(?:/-|rs\b|rupees|rupaye|rupay|rupiya|inr|₹|रुपये|रुपए)", re.IGNORECASE)
_PRICE_WORD = re.compile(r"(?:price|rate|cost|costs|charges?|fees?|mrp|amount|total|daam|keemat|kimat|कीमत|दाम)\b[^.?!\d]{0,22}$|(?:कीमत|दाम|मूल्य)[^.?!\d]{0,22}$", re.IGNORECASE)
_PER = re.compile(r"(?:per|/|prati|प्रति)\s*(carat|ct|ratti|kairat|piece|pc|gram|mukhi|कैरेट|रत्ती)|(?:carat|ratti|kairat)\s*(?:ka|ke hisaab|ke hisab)", re.IGNORECASE)
# A price without the word price or a currency sign: "34,000 ka hai", "1,100 each", "for 4.25 ratti it is thirty four thousand"
_SAID_AS_PRICE = re.compile(r"^\s*(?:/-\s*)?(?:(?:ka|ki|ke|का|की|के)\s+(?:hai|h|he|hain|hoga|hogi|milega|milegi|padega|padegi|aata|aati|aayega|aayegi|है|हैं|होगा|होगी|मिलेगा|मिलेगी|पड़ेगा|पड़ेगी)|(?:me|mein|main|में)\s+(?:mil\w*|aa\w*|de\s+d\w+|le\s+l\w+|ho\s+jay\w+|मिल\S*|आ\S*)|(?:lagega|lagegi|lagenge|padega|padegi|lagta|लगेगा|लगेंगे|पड़ेगा)|(?:each|per piece|a piece|only|final|fixed|for (?:both|the pair|the set)))(?![a-z\u0900-\u097f])", re.IGNORECASE)
_ENDS_HERE = re.compile(r"^\s*(?:/-)?\s*(?:$|[.,;!?।)\n]|(?:hai|h|he|hain|है|hoga|only|and|aur|or|with|including|incl|plus|for|ka|ki|ke|me|mein|se start|onwards|sir|madam|ma'?am|ji)\b)", re.IGNORECASE)
_WEIGHED = re.compile(r"(?:ratt?i|rati|carats?|karats?|cts?|kairat|रत्ती|कैरेट)(?![a-z\u0900-\u097f])\s*(?:(?:wala|wali|ka|ki|ke|liye|stone|the|price|is|it|it's|comes|to|costs|for|at|around|about|lagbhag|approx|yeh|ye|hai|aur|iska|uska|वाला|का|की|के|है|=|:|-|–)\s*){0,6}$", re.IGNORECASE)
_A_REFERENCE = re.compile(r"(?:[a-z#-]\s*|\b(?:order|invoice|bill|tracking|awb|id|no\.?|number|pin|code|otp|phone|mobile|call|whatsapp|year|since|in|san|saal)\s*(?:is|hai|:|-|#)?\s*)$", re.IGNORECASE)
_YEARLIKE = re.compile(r"^(?:19|20)\d\d$")


def _bare_price(value: float, written: str, before: str, rest: str) -> bool:
    """Whether a plain number is a price. Orders, years, phone numbers and counts are not."""
    if not 100 <= value < 10_000_000 or any(p.match(rest) for p in _AFTER.values()) or (written[0].isdigit() and _A_REFERENCE.search(before) and "," not in written and not _WEIGHED.search(before)):
        return False
    if _SAID_AS_PRICE.match(rest):
        return not (_YEARLIKE.match(written) and not re.match(r"\s*(?:each|per piece|a piece|only)", rest, re.IGNORECASE))
    return value >= 500 and not _YEARLIKE.match(written) and bool(_WEIGHED.search(before)) and bool(_ENDS_HERE.match(rest))


# "28500", "Eighteen thousand, sir", "28500 ek ka": a price only as the answer to a question about the price
_LEAD = re.compile(r"^\W*(?:(?:it is|it's|its|that is|that's|this is|yeh|ye|around|about|only|just|sirf|bas|namaste|hello|hi|ji|haan|yes|sir|madam|ma'?am|mam|total|kul)\W+)*$", re.IGNORECASE)
_TAIL = re.compile(r"^\W*(?:(?:/-|rs|rupees|only|just|total|sir|madam|ma'?am|mam|ji|bhai|each|a piece|per piece|for (?:one|both|each)|(?:ek|dono|do)\s+(?:ka|ki|ke)|hai|hoga|padega|lagega)\b\W*)*$", re.IGNORECASE)


def price_alone(text: str) -> Slot | None:
    """The number of a reply that is nothing but a number, for example after "What does it cost?"."""
    for low, high in ((m.start(), m.end()) for m in re.finditer(r"[^.?!\n।]+(?:\.\d+[^.?!\n।]*)*", text)):
        sentence = text[low:high]
        numbers = g.numbers(sentence)
        if len(numbers) == 1 and 100 <= numbers[0][0] < 10_000_000 and _LEAD.match(sentence[:numbers[0][1]]) and _TAIL.match(sentence[numbers[0][2]:]):
            value, start, end = numbers[0]
            return Slot("price", value, sentence[start:end], low + start)
    return None


_MANTRA = re.compile(r"((?:\bom\b|\baum\b|ॐ|ओम)\s+(?:nam(?:ah|aha|a|o)\s+(?:shivaya?|bhagv\w+\s+\w+|bhagav\w+\s+\w+|narayan\w*)|नम[ःो:]?\s*(?:शिवाय|भगवते\s+\S+|नारायणाय))|(?:\bom\b|\baum\b|ॐ|ओम)[^.,;!?\n]{2,70}?(?:namah(?:a)?|namaha|namo|swaha|svaha|नमः|नम:|स्वाहा))", re.IGNORECASE)
_TIME = {"morning": r"morning|subah|savere|सुबह|sunrise|suryoday|sooryoday", "evening": r"evening|shaam|sham ko|शाम|sunset", "bath": r"after (?:a |your |the |taking (?:a |your )?)?bath(?:ing)?|nahane ke baad|snan ke baad|nahakar|स्नान"}


_UNTREATED = re.compile(r"\bun-?(?:heated|treated)\b|\b(?:not|no|non|never|without|bina|zero)[\s-]+(?:been\s+|any\s+|kisi\s+|koi\s+)?(?:heat|treat)\w*|\bheat(?:ed)?\s+nah[i]n?\b|बिना हीट", re.IGNORECASE)
_HEATED = re.compile(r"\bheat(?:ed|[\s-]treat\w*|ing)\b|हीटेड", re.IGNORECASE)
# "Fake" is left out on purpose: sellers say it about other shops ("others are all fake"), not about their own stone
_NATURE = {"natural": re.compile(r"\b(?:natural|original|asli|genuine|real|ओरिजिनल)\b|असली|प्राकृतिक", re.IGNORECASE), "synthetic": re.compile(r"\b(?:synthetic|lab[\s-](?:made|grown|created)|artificial|imitation)\b", re.IGNORECASE), "cultured": re.compile(r"\bcultured\b", re.IGNORECASE)}


# "Tahiti origin": a place the glossary does not know is still a statement that needs checking
_PLACE = re.compile(r"\b([A-Z][a-z]{3,19})\s+origin\b|\borigin\s*(?:is|hai|:|-)\s*([A-Z][a-z]{3,19})\b")
_NOT_A_PLACE = {"what", "which", "whose", "country", "same", "natural", "original", "genuine", "stone", "this", "that", "their", "your", "best", "good", "iska", "iski", "uska", "uski", "pukka", "sahi", "exact", "verified", "certified"}


# "We ship all over India", "our Bangkok office": where a parcel goes or people are, not where the stone comes from
_GOES_TO = re.compile(r"(?:\b(?:all over|across|anywhere (?:in|within)|everywhere in|throughout|within|outside|inside|whole of|pan|poore|pure|puri|sare|saare|(?:ship\w*|deliver\w*|courier\w*|send|sent|export\w*|parcels?|travel\w*|liv(?:e|es|ing)|stay\w*|settled|based|located|office|branch|customers?|clients?|people)(?: \w+){0,2} (?:to|in|from|within|across))|पूरे|सारे)[\s-]*(?:the )?$", re.IGNORECASE)
_PLACE_OF = re.compile(r"^\s*(?:(?:mein|me|main|ke|ka|ki|में|के|का|की)\s+)?(?:(?:kahin|kahi|sab jagah|har jagah|andar|bahar)\b|(?:bhi )?(?:deliver\w*|shipping|ship\b|courier|office|branch|center|centre|store|shop|showroom|number|time\b)|कहीं|डिलीवरी|ऑफिस)", re.IGNORECASE)


@dataclass(frozen=True)
class Slot:
    attribute: str
    value: str | float
    text: str
    start: int


def extract(text: str) -> list[Slot]:
    return list(_extract(text))


@lru_cache(2048)  # the same sentences are looked at many times during an analysis
def _extract(text: str) -> tuple[Slot, ...]:
    slots: list[Slot] = []
    if m := _UNTREATED.search(text):
        slots.append(Slot("treatment", "untreated", m.group(), m.start()))
    elif m := _HEATED.search(text):
        slots.append(Slot("treatment", "heated", m.group(), m.start()))
    elif m := re.search(r"\b(?:minor oil|oiled|oil treat\w*)\b", text, re.IGNORECASE):
        slots.append(Slot("treatment", "oiled", m.group(), m.start()))
    for nature, pattern in _NATURE.items():
        if (m := pattern.search(text)) and not re.search(r"\b(?:not|nahi|nahin)\s*$", text[:m.start()], re.IGNORECASE):
            slots.append(Slot("nature", nature, m.group(), m.start()))
    for kind in ("origin", "finger", "metal", "day", "hand", "certification"):
        for key, start, end in g.find(kind, text):
            if kind == "finger" and key in ("index", "middle") and text[start:end].lower() in ("index", "middle") and not re.search(r"finger|ungli|उंगली", text, re.IGNORECASE):
                continue
            if kind == "origin" and (_GOES_TO.search(text[:start]) or _PLACE_OF.match(text[end:])):
                continue
            slots.append(Slot(kind, key, text[start:end], start))
    if not any(s.attribute == "origin" for s in slots):
        for m in _PLACE.finditer(text):
            place = m.group(1) or m.group(2)
            if place.lower() not in _NOT_A_PLACE and not g.keys("gemstone", place):
                slots.append(Slot("origin", place.lower(), place, m.start(1) if m.group(1) else m.start(2)))
    for value, start, end in g.numbers(text):
        rest, before = text[end:], text[:start]
        money = bool(_MONEY_BEFORE.search(before) or _MONEY_AFTER.match(rest))
        if not money and value >= 100 and _PRICE_WORD.search(before) and not any(p.match(rest) for p in _AFTER.values()):
            money = True  # "Price is 24,000"
        money = money or _bare_price(value, text[start:end], before, rest)
        per = _PER.match(re.sub(r"^\s*(?:/-|rs\.?|rupees|rupaye|rupay|rupiya|inr|₹|रुपये|रुपए)?\s*(?:ka|ki|hai|है)?\s*", "", rest, flags=re.IGNORECASE)) or _PER.search(rest[:22])
        if money or (per and value >= 50):
            unit = (per.group(1) or "carat").lower() if per else None
            unit = {"ct": "carat", "kairat": "carat", "कैरेट": "carat", "रत्ती": "ratti", "pc": "piece"}.get(unit, unit)
            slots.append(Slot(f"price_per_{unit}" if unit else "price", value, text[start:end], start))
            continue
        for attribute, pattern in _AFTER.items():
            if pattern.match(rest):
                slots.append(Slot(attribute, value, text[start:end + pattern.match(rest).end()].strip(), start))
                break
    for m in _MANTRA.finditer(text):
        slots.append(Slot("mantra", re.sub(r"\s+", " ", m.group(1)).strip(), m.group(1), m.start()))
    for key, pattern in _TIME.items():
        if m := re.search(pattern, text, re.IGNORECASE):
            slots.append(Slot("time", key, m.group(), m.start()))
    return tuple(sorted(slots, key=lambda s: s.start))


def ranges_overlap(a: float, values: list[float], tolerance: float = 0.02) -> bool:
    """True if a equals one of the values, or lies between a [low, high] pair, within tolerance."""
    if len(values) == 2 and values[0] <= values[1]:
        return values[0] * (1 - tolerance) <= a <= values[1] * (1 + tolerance)
    return any(abs(a - v) <= tolerance * max(abs(v), 1e-9) for v in values)
