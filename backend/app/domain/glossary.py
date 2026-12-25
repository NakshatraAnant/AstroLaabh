"""Gemstone, metal, finger, day and number vocabulary in English, Hinglish and Hindi.

Spelling of Hinglish is not standardised, so words are folded to a rough sound before matching
(neelam, nilam and neelum all match). Matching is whole-word only.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

GEMSTONES: dict[str, dict] = {
    "blue_sapphire": {"name": "Blue Sapphire (Neelam)", "aliases": ["blue sapphire", "neelam", "nilam", "neelum", "neela pukhraj", "नीलम"]},
    "yellow_sapphire": {"name": "Yellow Sapphire (Pukhraj)", "aliases": ["yellow sapphire", "pukhraj", "pukhraaj", "pokhraj", "pushkaraj", "peela pukhraj", "पुखराज"]},
    "white_sapphire": {"name": "White Sapphire (Safed Pukhraj)", "aliases": ["white sapphire", "safed pukhraj", "सफेद पुखराज"]},
    "ruby": {"name": "Ruby (Manik)", "aliases": ["ruby", "manik", "maanik", "manikya", "मानिक", "माणिक", "माणिक्य"]},
    "pearl": {"name": "Pearl (Moti)", "aliases": ["pearl", "moti", "मोती"]},
    "red_coral": {"name": "Red Coral (Moonga)", "aliases": ["red coral", "coral", "moonga", "munga", "mungaa", "मूंगा", "मूँगा"]},
    "emerald": {"name": "Emerald (Panna)", "aliases": ["emerald", "panna", "पन्ना"]},
    "diamond": {"name": "Diamond (Heera)", "aliases": ["diamond", "heera", "hira", "हीरा"]},
    "hessonite": {"name": "Hessonite (Gomed)", "aliases": ["hessonite", "gomed", "gomedh", "gomedak", "गोमेद"]},
    "cats_eye": {"name": "Cat's Eye (Lehsunia)", "aliases": ["cat's eye", "cats eye", "cat eye", "lehsunia", "lahsuniya", "lehsuniya", "vaidurya", "लहसुनिया"]},
    "opal": {"name": "Opal", "aliases": ["opal", "ओपल"]},
    "amethyst": {"name": "Amethyst (Jamunia)", "aliases": ["amethyst", "jamunia", "jamuniya", "katela", "जमुनिया"]},
    "citrine": {"name": "Citrine (Sunela)", "aliases": ["citrine", "sunela", "sunehla", "सुनेला", "सुनहला"]},
    "peridot": {"name": "Peridot", "aliases": ["peridot", "पेरिडॉट"]},
    "turquoise": {"name": "Turquoise (Firoza)", "aliases": ["turquoise", "firoza", "feroza", "फिरोजा", "फ़िरोज़ा"]},
    "garnet": {"name": "Garnet", "aliases": ["garnet", "गार्नेट"]},
    "moonstone": {"name": "Moonstone", "aliases": ["moonstone", "moon stone", "chandrakant mani", "मूनस्टोन"]},
    "rudraksha": {"name": "Rudraksha", "aliases": ["rudraksha", "rudraksh", "rudraaksh", "रुद्राक्ष"]},
}
METALS = {
    "gold": ["gold", "sona", "sone", "swarna", "सोना", "सोने", "स्वर्ण"], "silver": ["silver", "chandi", "chaandi", "चांदी", "चाँदी"],
    "panchdhatu": ["panchdhatu", "panch dhatu", "paanch dhatu", "पंचधातु"], "copper": ["copper", "tamba", "taamba", "तांबा", "ताँबा"],
    "ashtadhatu": ["ashtadhatu", "asht dhatu", "अष्टधातु"], "platinum": ["platinum", "प्लैटिनम"],
}
FINGERS = {
    "index": ["index finger", "index", "first finger", "tarjani", "तर्जनी"], "middle": ["middle finger", "middle", "madhyama", "madhyma", "beech ki ungli", "bich wali ungli", "मध्यमा"],
    "ring": ["ring finger", "anamika", "अनामिका"], "little": ["little finger", "pinky", "smallest finger", "kanishtha", "kanishthika", "chhoti ungli", "choti ungli", "कनिष्ठा"],
    "thumb": ["thumb", "angutha", "अंगूठा"],
}
HANDS = {"right": ["right hand", "seedha haath", "seedhe haath", "daya haath", "dahine haath", "daye haath", "दाएं हाथ", "सीधे हाथ"],
         "left": ["left hand", "ulta haath", "ulte haath", "baya haath", "baye haath", "बाएं हाथ", "उल्टे हाथ"]}
DAYS = {
    "sunday": ["sunday", "ravivar", "ravivaar", "itvaar", "itwar", "रविवार", "इतवार"], "monday": ["monday", "somvar", "somvaar", "somwar", "सोमवार"],
    "tuesday": ["tuesday", "mangalvar", "mangalvaar", "mangalwar", "मंगलवार"], "wednesday": ["wednesday", "budhvar", "budhvaar", "budhwar", "बुधवार"],
    "thursday": ["thursday", "guruvar", "guruvaar", "guruwar", "brihaspativar", "veervar", "गुरुवार", "बृहस्पतिवार"],
    "friday": ["friday", "shukravar", "shukravaar", "shukrawar", "शुक्रवार"], "saturday": ["saturday", "shanivar", "shanivaar", "shaniwar", "शनिवार"],
}
PLANETS = {  # with the forms used in mantras, such as "Om Brim Brihaspataye Namah"
    "sun": ["sun", "surya", "soorya", "suryaya", "सूर्य", "सूर्याय"],
    "moon": ["moon", "chandra", "chandrama", "somaya", "chandraya", "चंद्र", "चंद्रमा", "सोमाय", "चंद्राय"],
    "mars": ["mars", "mangal", "bhaumaya", "mangalaya", "angarakaya", "मंगल", "भौमाय"],
    "mercury": ["mercury", "budh", "budhaya", "बुध", "बुधाय"],
    "jupiter": ["jupiter", "guru", "brihaspati", "brihaspataye", "gurave", "गुरु", "बृहस्पति", "बृहस्पतये", "गुरवे"],
    "venus": ["venus", "shukra", "shukraya", "शुक्र", "शुक्राय"],
    "saturn": ["saturn", "shani", "shanaishcharaya", "shanicharaya", "shanaye", "शनि", "शनैश्चराय"],
    "rahu": ["rahu", "rahave", "राहु", "राहवे"], "ketu": ["ketu", "ketave", "केतु", "केतवे"],
}
CERTIFICATIONS = {
    "gia": ["gia"], "igi": ["igi"], "gjepc": ["gjepc"], "gii": ["gii"], "igl": ["igl"], "government lab": ["government lab", "govt lab", "sarkari lab", "govt approved lab"],
}
ORIGINS = {
    "sri_lanka": ["sri lanka", "srilanka", "sri lankan", "ceylon", "ceylonese", "shri lanka", "श्रीलंका", "सीलोन"], "myanmar": ["burma", "burmese", "myanmar", "बर्मा"], "zambia": ["zambia", "zambian", "जाम्बिया"],
    "colombia": ["colombia", "colombian", "columbia", "columbian", "कोलंबिया"], "thailand": ["thailand", "thai", "bangkok", "थाईलैंड"], "mozambique": ["mozambique"], "italy": ["italy", "italian", "इटली", "इटालियन"],
    "japan": ["japan", "japanese", "जापान"], "australia": ["australia", "australian"], "nepal": ["nepal", "nepali", "नेपाल", "नेपाली"], "indonesia": ["indonesia", "indonesian"], "kashmir": ["kashmir", "kashmiri"],
    "brazil": ["brazil", "brazilian"], "madagascar": ["madagascar"], "south_sea": ["south sea"], "basra": ["basra"], "russia": ["russia", "russian"], "india": ["india", "indian", "bharat", "भारत"],
}
SERVICES = {"consultation": ["consultation", "consultations", "appointment", "session", "कंसल्टेशन", "परामर्श"], "puja": ["puja", "pooja", "havan", "hawan", "पूजा", "हवन"], "shipping": ["shipping", "courier charge", "delivery charge", "delivery charges"],
            "ring_making": ["making charge", "making charges", "ring making"], "bracelet": ["bracelet", "ब्रेसलेट"], "yantra": ["yantra", "यंत्र"]}
VOCABULARY = {"origin": ORIGINS, "service": SERVICES, "gemstone": {k: v["aliases"] for k, v in GEMSTONES.items()}, "metal": METALS, "finger": FINGERS, "hand": HANDS, "day": DAYS,
              "planet": PLANETS, "certification": CERTIFICATIONS}
LABELS = {
    "origin": {k: k.replace("_", " ").title() for k in ORIGINS}, "nature": {"natural": "Natural", "cultured": "Cultured", "synthetic": "Lab-made"}, "treatment": {"heated": "Heated", "untreated": "Untreated", "oiled": "Minor oil", "treated": "Treated"},
    "service": {"consultation": "Consultation", "puja": "Puja", "shipping": "Shipping", "ring_making": "Ring making", "bracelet": "Bracelet", "yantra": "Yantra"},
    "gemstone": {k: v["name"] for k, v in GEMSTONES.items()},
    "metal": {k: k.capitalize() for k in METALS},
    "finger": {"index": "Index finger", "middle": "Middle finger", "ring": "Ring finger", "little": "Little finger", "thumb": "Thumb"},
    "hand": {"right": "Right hand", "left": "Left hand"}, "day": {k: k.capitalize() for k in DAYS}, "planet": {k: k.capitalize() for k in PLANETS},
    "certification": {**{k: k.upper() for k in CERTIFICATIONS}, "government lab": "Government lab"},
}

_VOWELS = [("aa", "a"), ("ee", "i"), ("ii", "i"), ("oo", "u"), ("uu", "u"), ("ph", "f"), ("w", "v"), ("z", "j"), ("q", "k"), ("dh", "d"), ("th", "t")]
_WORD = re.compile(r"[a-z0-9']+|[\u0900-\u097f]+", re.IGNORECASE)


def fold(word: str) -> str:
    """Rough sound of a Roman-script word. Devanagari words are only normalised."""
    word = unicodedata.normalize("NFC", word.lower()).replace("\u2019", "'")
    if re.search(r"[\u0900-\u097f]", word):
        return word.replace("\u0901", "\u0902").replace("\u093c", "")
    for a, b in _VOWELS:
        word = word.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", word)


def tokens(text: str) -> list[tuple[str, int, int]]:
    return [(fold(m.group()), m.start(), m.end()) for m in _WORD.finditer(unicodedata.normalize("NFC", text))]


@lru_cache
def _index(kind: str) -> dict[tuple[str, ...], str]:
    return {tuple(fold(w) for w in _WORD.findall(alias)): key for key, aliases in VOCABULARY[kind].items() for alias in aliases}


def find(kind: str, text: str) -> list[tuple[str, int, int]]:
    """All (canonical key, start, end) mentions. Longer phrases win, so 'white sapphire' is not read as something else."""
    words = tokens(text)
    index = _index(kind)
    longest = max(len(k) for k in index)
    hits, i = [], 0
    while i < len(words):
        for n in range(min(longest, len(words) - i), 0, -1):
            phrase = tuple(w[0] for w in words[i:i + n])
            key = index.get(phrase)
            if key is None and len(phrase[-1]) > 4 and phrase[-1].endswith("s"):  # Mondays, emeralds, pearls
                key = index.get((*phrase[:-1], phrase[-1][:-1]))
            if key:
                hits.append((key, words[i][1], words[i + n - 1][2]))
                i += n - 1
                break
        i += 1
    return hits


def keys(kind: str, text: str) -> list[str]:
    return list(dict.fromkeys(k for k, _, _ in find(kind, text)))


def label(kind: str, key: str) -> str:
    return LABELS.get(kind, {}).get(key, key.replace("_", " ").capitalize())


# ---------------------------------------------------------------- numbers

UNITS = {fold(w): n for n, ws in {
    0: ["zero", "shunya"], 1: ["one", "ek", "एक"], 2: ["two", "do", "दो"], 3: ["three", "teen", "तीन"], 4: ["four", "char", "chaar", "चार"], 5: ["five", "paanch", "panch", "पांच", "पाँच"],
    6: ["six", "chhe", "chhah", "chah", "छह", "छः"], 7: ["seven", "saat", "सात"], 8: ["eight", "aath", "आठ"], 9: ["nine", "nau", "नौ"], 10: ["ten", "das", "दस"],
    11: ["eleven", "gyarah", "ग्यारह"], 12: ["twelve", "barah", "बारह"], 13: ["thirteen", "terah"], 14: ["fourteen", "chaudah"], 15: ["fifteen", "pandrah", "पंद्रह"], 16: ["sixteen", "solah"],
    17: ["seventeen", "satrah"], 18: ["eighteen", "atharah"], 19: ["nineteen", "unnis"], 20: ["twenty", "bees", "बीस"], 21: ["ikkis", "इक्कीस"], 25: ["pachees", "pachis", "पच्चीस"],
    30: ["thirty", "tees", "तीस"], 40: ["forty", "chalis", "chalees"], 43: ["taintalis"], 45: ["paintalis"], 50: ["fifty", "pachas", "pachaas", "पचास"], 60: ["sixty", "saath"], 70: ["seventy", "sattar"],
    80: ["eighty", "assi"], 90: ["ninety", "nabbe"],
}.items() for w in ws}
SCALES = {fold(w): n for n, ws in {100: ["hundred", "sau", "सौ"], 1000: ["thousand", "hazaar", "hazar", "hajar", "k", "हजार", "हज़ार"], 100000: ["lakh", "lac", "लाख"], 10000000: ["crore", "करोड़"]}.items() for w in ws}
QUARTERS = {fold(w): v for w, v in {"sava": 0.25, "sawa": 0.25, "saadhe": 0.5, "sadhe": 0.5, "paune": -0.25, "सवा": 0.25, "साढ़े": 0.5, "पौने": -0.25}.items()}
HALVES = {fold(w): v for w, v in {"dedh": 1.5, "dhai": 2.5, "adhai": 2.5, "डेढ़": 1.5, "ढाई": 2.5}.items()}
_AND, _POINT = {fold("and"), fold("aur")}, {fold("point"), fold("dashamlav"), fold("पॉइंट"), fold("दशमलव")}
_NUMERAL = re.compile(r"\d[\d,]*(?:\.\d+)?|[\u0966-\u096f]+")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# "do", "saath" and "das" are common words, so a lone small word-number only counts next to a unit or another number.
_AMBIGUOUS = {fold("do"), fold("saath"), fold("one"), fold("ek"), fold("एक"), fold("दो")}


def numbers(text: str) -> list[tuple[float, int, int]]:
    """Numbers in digits or words: '5.25', '4,500', 'sava paanch', 'ek sau aath', 'पांच'."""
    text = unicodedata.normalize("NFC", text)
    found = [(float(m.group().translate(_DEVANAGARI_DIGITS).replace(",", "")), m.start(), m.end()) for m in _NUMERAL.finditer(text)]
    # digits followed by a scale word: 5 hazaar, 2 lakh, 5k
    out: list[tuple[float, int, int]] = []
    for value, start, end in found:
        nxt = re.match(r"\s*([A-Za-z\u0900-\u097f]+)", text[end:])
        scale = SCALES.get(fold(nxt.group(1))) if nxt else None
        if scale and scale >= 1000:
            value, end = value * scale, end + nxt.end()
        before = re.search(r"([A-Za-z\u0900-\u097f]+)\s*$", text[:start])
        if before and fold(before.group(1)) in QUARTERS and value < 100:
            value, start = value + QUARTERS[fold(before.group(1))], before.start(1)
        out.append((value, start, end))
    words = [w for w in tokens(text) if not w[0].isdigit()]
    i = 0
    while i < len(words):
        total, current, used, start = 0.0, None, 0, words[i][1]
        j = i
        quarter = 0.0
        while j < len(words):
            w = words[j][0]
            if used and re.search(r"[.;?!,]", text[words[j - 1][2]:words[j][1]]):
                break
            if w in QUARTERS and not used:
                quarter = QUARTERS[w]
            elif w in _AND and current and current % 100 == 0 and j + 1 < len(words) and UNITS.get(words[j + 1][0], 100) < 100:
                pass  # one hundred and eight
            elif w in HALVES and current is None:
                current = HALVES[w]
            elif w in UNITS:
                if current is not None and current % 100 == 0 and UNITS[w] < 100 and current:
                    current += UNITS[w]
                elif current is None or (current == 0 and total):  # after "thousand": eighteen thousand | five hundred
                    current = float(UNITS[w])
                elif current >= 20 and current % 10 == 0 and UNITS[w] < 10:
                    current += UNITS[w]
                else:
                    break
            elif w in SCALES and w != "k" and (current is not None):
                if SCALES[w] == 100:
                    current *= 100
                else:
                    total += current * SCALES[w]
                    current = 0.0
            else:
                break
            used += 1
            j += 1
        if current is not None and j < len(words) and words[j][0] in _POINT:  # five point two five
            digits, k = "", j + 1
            while k < len(words) and words[k][0] in UNITS and len(digits) < 3 and not re.search(r"[.;?!,]", text[words[k - 1][2]:words[k][1]]):
                n = UNITS[words[k][0]]
                if n >= 10 and digits:
                    break
                digits = str(int(digits) + n) if len(digits) == 2 and digits.endswith("0") and n < 10 else digits + str(n)
                k += 1
            if digits:
                current, used, j = float(f"{int(total + current)}.{digits}"), used + 1, k
                total = 0.0
        if current is not None and used:
            lone = used == 1 and words[i][0] in _AMBIGUOUS
            overlaps = any(s < words[j - 1][2] and start < e for _, s, e in out)
            if not lone and not overlaps:
                out.append((total + current + quarter, start, words[j - 1][2]))
            i = max(j, i + 1)
        else:
            i += 1
    return sorted(out, key=lambda n: n[1])


def number_values(text: str) -> set[float]:
    return {round(v, 3) for v, _, _ in numbers(text)}


def subject_label(key: str) -> str:
    """Name for a gemstone or a service such as a consultation."""
    return LABELS["gemstone"].get(key) or LABELS["service"].get(key) or key.replace("_", " ").capitalize()
