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


@lru_cache(4096)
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


_NO_NAMES = frozenset(("soon", "gi"))  # written almost like "Sun" and "GII"; "gi" is one spelling of "ji"


def find(kind: str, text: str) -> list[tuple[str, int, int]]:
    """All (canonical key, start, end) mentions. Longer phrases win, so 'white sapphire' is not read as something else."""
    return list(_find(kind, text))


@lru_cache(2048)  # the same sentences are looked at many times during an analysis
def _find(kind: str, text: str) -> tuple[tuple[str, int, int], ...]:
    words = tokens(text)
    index = _index(kind)
    longest = max(len(k) for k in index)
    hits, i = [], 0
    while i < len(words):
        for n in range(min(longest, len(words) - i), 0, -1):
            phrase = tuple(w[0] for w in words[i:i + n])
            if n == 1 and text[words[i][1]:words[i][2]].lower() in _NO_NAMES:
                continue
            key = index.get(phrase)
            if key is None and len(phrase[-1]) > 4 and phrase[-1].endswith("s"):  # Mondays, emeralds, pearls
                key = index.get((*phrase[:-1], phrase[-1][:-1]))
            if key:
                hits.append((key, words[i][1], words[i + n - 1][2]))
                i += n - 1
                break
        i += 1
    return tuple(hits)


def keys(kind: str, text: str) -> list[str]:
    return list(dict.fromkeys(k for k, _, _ in find(kind, text)))


def label(kind: str, key: str) -> str:
    return LABELS.get(kind, {}).get(key, key.replace("_", " ").capitalize())


# ---------------------------------------------------------------- numbers

_SPOKEN = {
    0: "zero shunya शून्य ज़ीरो", 1: "one ek एक", 2: "two do दो", 3: "three teen तीन", 4: "four char चार", 5: "five paanch पाँच पांच", 6: "six chhe chhah chah che छह छः छे", 7: "seven saat सात", 8: "eight aath आठ", 9: "nine nau नौ",
    10: "ten das dus दस", 11: "eleven gyarah gyara ग्यारह", 12: "twelve barah बारह", 13: "thirteen terah तेरह", 14: "fourteen chaudah चौदह", 15: "fifteen pandrah पंद्रह पन्द्रह", 16: "sixteen solah सोलह", 17: "seventeen satrah सत्रह", 18: "eighteen atharah अठारह अट्ठारह", 19: "nineteen unnis उन्नीस",
    20: "twenty bees बीस", 21: "ikkis इक्कीस", 22: "bais baees बाईस बाइस", 23: "teis teyis तेईस तेइस", 24: "chaubis chobis चौबीस", 25: "pachis pacchis pachchis पच्चीस", 26: "chhabbis chabbis छब्बीस", 27: "sattais satais सत्ताईस सत्ताइस", 28: "atthais athais atthaees अट्ठाईस अठाईस अट्ठाइस", 29: "untis unatis उनतीस",
    30: "thirty tees तीस", 31: "ikattis iktis ikatis इकतीस इकत्तीस", 32: "battis बत्तीस", 33: "taintis tentis taitis तैंतीस तेंतीस", 34: "chauntis chautis चौंतीस चौतीस", 35: "paintis paitis पैंतीस पैतीस", 36: "chhattis chattis छत्तीस", 37: "saintis saitis सैंतीस", 38: "adtis artis adatis अड़तीस", 39: "untalis unchalis उनतालीस उनचालीस",
    40: "forty fourty chalis चालीस", 41: "iktalis ikatalis इकतालीस", 42: "bayalis byalis biyalis बयालीस", 43: "taintalis tetalis tentalis तैंतालीस तेतालीस", 44: "chauvalis chavalis चौवालीस चवालीस", 45: "paintalis paitalis पैंतालीस पैतालीस", 46: "chhiyalis chiyalis छियालीस", 47: "saintalis saitalis सैंतालीस", 48: "adtalis artalis adatalis अड़तालीस", 49: "unchas unanchas उनचास",
    50: "fifty pachas पचास", 51: "ikyavan ikkyavan ikavan इक्यावन", 52: "bavan बावन", 53: "tirpan tirepan trepan तिरपन तिरेपन", 54: "chauvan चौवन", 55: "pachpan पचपन", 56: "chhappan chappan छप्पन", 57: "sattavan satavan सत्तावन", 58: "atthavan athavan अट्ठावन अठावन", 59: "unsath उनसठ",
    60: "sixty साठ", 61: "iksath इकसठ", 62: "basath बासठ", 63: "tirsath tiresath तिरसठ तिरेसठ", 64: "chausath chaunsath चौंसठ चौसठ", 65: "painsath paisath पैंसठ पैसठ", 66: "chhiyasath chiyasath छियासठ", 67: "sadsath sarsath सड़सठ", 68: "adsath arsath अड़सठ", 69: "unhattar उनहत्तर",
    70: "seventy sattar सत्तर", 71: "ikhattar ikahattar इकहत्तर", 72: "bahattar बहत्तर", 73: "tihattar तिहत्तर", 74: "chauhattar चौहत्तर", 75: "pachattar pachhattar pichattar pachahattar पचहत्तर पिचहत्तर", 76: "chhihattar chihattar छिहत्तर", 77: "satattar satahattar सतहत्तर", 78: "athattar athahattar अठहत्तर", 79: "unasi unyasi उन्यासी उनासी",
    80: "eighty assi अस्सी", 81: "ikyasi इक्यासी", 82: "bayasi byasi बयासी", 83: "tirasi तिरासी", 84: "chaurasi चौरासी", 85: "pachasi pichasi पचासी पिचासी", 86: "chhiyasi chiyasi छियासी", 87: "sattasi satasi सत्तासी सतासी", 88: "atthasi athasi अट्ठासी अठासी", 89: "navasi नवासी",
    90: "ninety nabbe navve नब्बे", 91: "ikyanve ikyanave इक्यानवे", 92: "banve banave बानवे", 93: "tiranve tiranave तिरानवे", 94: "chauranve chauranave चौरानवे", 95: "pachanve pachanave panchanve पंचानवे पचानवे", 96: "chhiyanve chiyanve छियानवे", 97: "sattanve sattanave सत्तानवे", 98: "atthanve athanve अट्ठानवे अठानवे", 99: "ninyanve ninyanave निन्यानवे",
}
UNITS = {fold(w): n for n, ws in _SPOKEN.items() for w in ws.split()}
SCALES = {fold(w): n for n, ws in {100: ["hundred", "sau", "सौ"], 1000: ["thousand", "hazaar", "hazar", "hajar", "k", "हजार", "हज़ार"], 100000: ["lakh", "lakhs", "lac", "lacs", "लाख"], 10000000: ["crore", "crores", "करोड़"]}.items() for w in ws}
QUARTERS = {fold(w): v for w, v in {"sava": 0.25, "sawa": 0.25, "saadhe": 0.5, "sadhe": 0.5, "saade": 0.5, "paune": -0.25, "pauna": -0.25, "सवा": 0.25, "साढ़े": 0.5, "साढे": 0.5, "पौने": -0.25, "पौन": -0.25}.items()}
HALVES = {fold(w): v for w, v in {"dedh": 1.5, "dhai": 2.5, "adhai": 2.5, "डेढ़": 1.5, "ढाई": 2.5}.items()}
_AND, _POINT = {fold("and"), fold("aur")}, {fold("point"), fold("dashamlav"), fold("पॉइंट"), fold("दशमलव")}
_NUMERAL = re.compile(r"\d(?:[\d,]*\d)?(?:\.\d+)?|[\u0966-\u096f]+")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# "do" (do), "ek" (a), "saat" (sat) and "one" are ordinary words too. Alone they only count right before something that is counted.
_AMBIGUOUS = {fold(w) for w in ("do", "saat", "one", "ek", "एक", "दो")}
_COUNTED = re.compile(r"\s*(?:-\s*)?(?:(?:working|business|calendar|kaam ?kaaji|kaam ke|hi|ही)\s+)?(?:days?|din(?:on|o)?|weeks?|hafte|hafton|hafta|months?|mahine|mahino|mahina|years?|saal|hours?|ghante|minutes?|ratt?i|carats?|kairat|mala|times|baar|percent|दिन|दिनों|हफ्ते|हफ्ता|महीने|महीना|साल|घंटे|रत्ती|कैरेट|माला|बार)(?![a-z])", re.IGNORECASE)
_ONCE = re.compile(r"\s*(?:days?|din|baar|times?|दिन|बार)(?![a-z])", re.IGNORECASE)  # "ek din" is some day, "ek baar" is once


# English words that are written almost like the Hindi words for 8, 10, 30 and 3
_NO_NUMBERS = frozenset(("at", "then", "this", "tree", "thin"))


def _unit(word: tuple[str, int, int], text: str) -> int | None:
    if text[word[1]:word[2]].lower() in _NO_NUMBERS:
        return None
    if word[0] == "sat":  # saat is 7, saath is 60, and saath also means "with"
        return 60 if text[word[1]:word[2]].lower().endswith("h") else 7
    return UNITS.get(word[0])


def _spoken(words: list[tuple[str, int, int]], i: int, text: str) -> tuple[float, int] | None:
    """Reads the number that starts at word i. Returns its value and the word after it."""
    total, current, quarter, scaled, j = 0.0, None, 0.0, False, i
    while j < len(words):
        w, start, _ = words[j]
        if j > i and re.search(r"[.;?!,]", text[words[j - 1][2]:start]):
            break
        n = _unit(words[j], text)
        if w in QUARTERS and current is None and not quarter and not scaled:
            quarter = QUARTERS[w]
        elif w in _AND and j > i and ((current and current % 100 == 0) or (current is None and scaled)) and j + 1 < len(words) and (_unit(words[j + 1], text) or 100) < 100:
            pass  # one hundred and eight
        elif w in HALVES and current is None and not quarter:
            current = HALVES[w]
        elif n is not None and (current is None or (current and current % 100 == 0 and n < 100) or (current >= 20 and current % 10 == 0 and n < 10)):
            current = float(n) if current is None else current + n
        elif w in SCALES and w != "k" and (current is not None or (quarter and not scaled)):
            value = (1 if current is None else current) + quarter  # sava lakh is 1.25 lakh, saadhe teen hazaar is 3,500
            quarter = 0.0
            if SCALES[w] == 100:
                current = value * 100
            else:
                total, current, scaled = total + value * SCALES[w], None, True
        else:
            break
        j += 1
    if current is None and not scaled:
        return None
    value = total + (current or 0.0)
    if current is not None and j < len(words) and words[j][0] in _POINT:  # five point two five
        digits, k = "", j + 1
        while k < len(words) and _unit(words[k], text) is not None and len(digits) < 3 and not re.search(r"[.;?!,]", text[words[k - 1][2]:words[k][1]]):
            n = _unit(words[k], text)
            if n >= 10 and digits:
                break
            digits = str(int(digits) + n) if len(digits) == 2 and digits.endswith("0") and n < 10 else digits + str(n)
            k += 1
        if digits:
            return float(f"{int(value)}.{digits}") + quarter, k
    return value + quarter, j


def numbers(text: str) -> list[tuple[float, int, int]]:
    """Numbers in digits or words: '5.25', '4,500', 'sava paanch', 'ek sau aath', 'saadhe teen hazaar', 'पांच'."""
    text = unicodedata.normalize("NFC", text)
    out: list[tuple[float, int, int]] = []
    for m in _NUMERAL.finditer(text):
        value, start, end = float(m.group().translate(_DEVANAGARI_DIGITS).replace(",", "")), m.start(), m.end()
        nxt = re.match(r"\s*([A-Za-z\u0900-\u097f]+)", text[end:])
        scale = SCALES.get(fold(nxt.group(1))) if nxt else None
        before = re.search(r"([A-Za-z\u0900-\u097f]+)\s*$", text[:start])
        if before and fold(before.group(1)) in QUARTERS and value < 100:
            value, start = value + QUARTERS[fold(before.group(1))], before.start(1)
        if scale and scale >= 1000:  # 5 hazaar, 2 lakh, 5k
            value, end = value * scale, end + nxt.end()
        out.append((value, start, end))
    words = [w for w in tokens(text) if not w[0].isdigit()]
    i = 0
    while i < len(words):
        found = _spoken(words, i, text)
        if not found:
            i += 1
            continue
        value, j = found
        start, end = words[i][1], words[j - 1][2]
        rest = text[end:]
        ordinary = j == i + 1 and words[i][0] in _AMBIGUOUS and (not _COUNTED.match(rest) or (value == 1 and _ONCE.match(rest)) or value == 60)
        if not ordinary and not any(s < end and start < e for _, s, e in out):
            out.append((value, start, end))
        i = j
    return sorted(out, key=lambda n: n[1])


def number_values(text: str) -> set[float]:
    return {round(v, 3) for v, _, _ in numbers(text)}


def subject_label(key: str) -> str:
    """Name for a gemstone or a service such as a consultation."""
    return LABELS["gemstone"].get(key) or LABELS["service"].get(key) or key.replace("_", " ").capitalize()
