"""Brings transcribed Hinglish into the spelling people use in chats.

Speech models write Hindi in Latin letters in a scholarly way ("chaahie", "dijie", "pukharaaj"), while customers and the
team write "chahiye", "dijiye", "pukhraj". Only known words are changed, nothing is guessed, and the text exactly as the
model wrote it is kept next to the result. Text that people typed themselves is never changed.
"""
from __future__ import annotations

import re

_SAME = {  # one common spelling: how speech models write the same word
    "chahiye": "chaahie chaahiye chahie chaahiae", "chahta": "chaahata chaahta", "chahti": "chaahati chaahti", "chahte": "chaahate chaahte", "nahi": "nahin naheen naheeN", "theek": "thik thiik theeka",
    "woh": "vah voh", "yeh": "yah", "wahi": "vahi vahin", "wapas": "vaapas vaapis waapas", "wapasi": "vaapasi", "purana": "puraana", "purani": "puraani", "purane": "puraane", "kuch": "kuchh kuchch", "accha": "achchha achchhaa achchaa achchha",
    "acchi": "achchhi achchi", "acche": "achchhe achche", "pehenna": "pahnana pahanana pahnna pahanna", "pehen": "pahan pahn", "pehna": "pahna pahana", "pehno": "pahno pahnon pahano", "pehle": "pahle pahale", "pehla": "pahla pahala",
    "poochna": "poochhana poochhna puchhna puchhana", "pooch": "poochh puchh", "bahut": "bahot bohot", "rakhna": "rakhana", "rakhte": "rakhate", "rakhti": "rakhati", "karna": "karana", "milta": "milata", "milti": "milati",
    "swagat": "svaagat svagat swaagat", "swasthya": "svaasthya svasthya", "ratna": "ratn", "gyarah": "gyaarah", "barah": "baarah", "shaadi": "shaadee", "naukri": "naukari", "zyada": "jyaada jyada zyaada", "zaroor": "jaroor jarur",
    "zaroorat": "jaroorat jarurat", "aawaz": "aavaaz aavaj avaaz", "bhejenge": "bhejengi bhejange", "banwani": "banvaani banvani", "banwana": "banvaana banvana", "karwana": "karvaana karvana", "karwa": "karva karvaa", "banwa": "banva banvaa",
    "wajah": "vajah", "wazan": "vajan vazan", "waqt": "vakt waqta", "wala": "vaala vala", "wali": "vaali vali", "wale": "vaale vale", "vishwas": "vishvaas vishvas", "bataya": "bataayaa bataaya", "bataya tha": "bataaya tha", "batana": "bataana",
    "pukhraj": "pukharaaj pukharaj pukhraaj pukhuraaj pukhraja", "neelam": "nilam neelama nilama", "moonga": "munga moongaa mungaa moonga", "gomed": "gomeda gomedh", "manik": "maanik maanika", "heera": "hiraa heeraa", "moti": "motee", "rudraksha": "rudraaksh rudraaksha",
    "lehsunia": "lahasuniya lahsuniya lahasunia", "silver": "silva silwar", "Sri Lanka": "shrilanka srilanka", "ungli": "ungali ungalee", "angoothi": "angoothee anguthi angoothhi", "kundli": "kundali kundalee", "budhwar": "budhavaar budhvaar",
    "somwar": "somavaar somvaar", "mangalwar": "mangalavaar mangalvaar", "guruwar": "guruvaar guroovaar", "shukrawar": "shukravaar", "shaniwar": "shanivaar", "ravivar": "ravivaar", "brihaspati": "brihaspatee brhaspati",
    "hafte": "haphte haphate hafate", "hafta": "haphta haphata haphtaa", "hafton": "haphton", "sirf": "sirph siraph", "fayda": "phaayda phayda phaida faaida phaaida", "fark": "phark", "takleef": "takaliph takliph taklif takalif",
    "maaf": "maaph", "muft": "mupht", "taraf": "taraph", "saaf": "saaph", "safed": "saphed", "safal": "saphal", "safalta": "saphalata saphalta safalata", "fikar": "phikar", "fikr": "phikr", "munafa": "munaapha munaafa munapha", "farvari": "pharavari pharvari",
    "Zambia": "zambiya zaambiya zambiyaa", "sapphire": "saffer saffir saphar saphire sapphir saffire safire sapphaire sappire", "dhanyavaad": "dhanyavaada dhanyavad dhanyawad", "pareshani": "pareshaani", "daam": "daama", "keemat": "kimat kimata", "asli": "asalee asali", "nakli": "nakalee nakali", "jaldi": "jaldee",
}
_WORDS = {spoken: usual for usual, forms in _SAME.items() for spoken in forms.split()}
_POLITE = re.compile(r"\b(di|li|ki|pi)j(?:ie|iye|iae)(ga)?\b", re.IGNORECASE)  # dijie -> dijiye
_REQUEST = re.compile(r"\b(bataa?|batlaa?|bhej|bol|sun|kar|dekh|pahan|rakh|ruk|aa|ja|likh|poochh|puchh|banvaa?|karvaa?|mangvaa?|kah|samajh|chal|baith|sunaa?|dikhaa?|bulaa?|milaa?)i(?:e|ye|ae)(ga)?\b", re.IGNORECASE)
_FUTURE = re.compile(r"\b(ja|jaa|aa|kha|laa?|bataa?|banaa?|karvaa?|dikhaa?|paa?|ho|pahunchaa?|milaa?)e(ga|gi|nge|ngi)\b", re.IGNORECASE)  # jaega -> jayega
_STEM = {"pahan": "pehen", "poochh": "pooch", "puchh": "pooch", "banva": "banwa", "karva": "karwa", "mangva": "mangwa", "kah": "keh", "batla": "batla", "batlaa": "batla", "jaa": "ja", "laa": "la", "bataa": "bata", "banaa": "bana", "karvaa": "karwa", "dikhaa": "dikha", "paa": "pa", "milaa": "mila", "sunaa": "suna", "bulaa": "bula", "banvaa": "banwa", "mangvaa": "mangwa",
         "pahunchaa": "pahuncha"}
_WORD = re.compile(r"[A-Za-z]+")
# Speech models write many names in small letters. "sun" and "moon" stay as they are, "may" and "march" are also other words.
_NAMES = {n.lower(): n for n in "Mercury Venus Mars Jupiter Saturn Rahu Ketu Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February April June July August September October November December WhatsApp Google Hanuman Ganga Lakshmi Diwali India Hindi English".split()}
# After a number these can only be the weight unit "ratti", which English models do not know: "5.25 vetti", "8 dutty coral".
# "5 roti" (bread for a cow), "mere saat rahti hai" (she lives with me) and names such as Reddy or Rakti Devi stay as they are.
_NUMBER = r"(?:(?<=\d )|(?<=paanch )|(?<=panch )|(?<=saat )|(?<=chhe )|(?<=aath )|(?<=chaar )|(?<=point five )|(?<=quarter ))"
_RATTI = re.compile(_NUMBER + r"(?:(?:r[aeu](?:kt|tth|tt|th|t)|[wvd][aeu]tt)(?:i|y|ie|ee)|rothy|(?-i:redd[iy])|ra+hti(?= k[aei]\b))\b(?!\s+(?:devi|kumar|ji|agnihotri|nagar)\b)"
                    # Quarters of a number are typical for gemstones, so there more words can be the unit: "5.25 ruphti", "7.5 bretti"
                    r"|(?:(?<=\d\.25 )|(?<=\d\.5 )|(?<=\d\.50 )|(?<=\d\.75 ))(?!(?:[wv]aa?li|[wv]aa?ti|daily|ready|really|rub[yi]|very|duty|roti|rupai|rahi|rani|rakhi|doo?sri|du?sri|di[wv]ali|weekly|[wv]aisi|deni|deri|dhai)\b)(?:br|[rwvd])[a-z]{2,5}(?:i|y|ee|ie)\b", re.IGNORECASE)
# After the name of a lentil this can only be "dal". "chana do" (give chickpeas) and "chana daan" (donate them) stay as they are.
_DAL = re.compile(r"\b(ch?ann?a|masoo?r|urad|udad|moong|mung|arhar|toor|tuvar)( k[ia])? (?:dao|dau|dow|daul|dahl|dhal|doll|dol)\b", re.IGNORECASE)
_BRAND = re.compile(r"\bastro\s*(?:laabh|labh|lab|lap|laab|love|lav)\b", re.IGNORECASE)


def _like(model: str, new: str) -> str:
    return new[:1].upper() + new[1:] if model[:1].isupper() else new


_OWNED = re.compile(r"\b([^\W\d_]{3,}), ?s\b(?= [^\W\d_])")  # "Kaviya, s chart"


def usual(text: str) -> str:
    """The same words in the spelling used in chats."""
    text = _BRAND.sub("AstroLaabh", text)
    text = _OWNED.sub(r"\1's", text)
    text = _DAL.sub(lambda m: f"{m[1]}{m[2] or ''} dal", text)
    text = _POLITE.sub(lambda m: f"{m[1]}jiye{m[2] or ''}", text)
    text = _REQUEST.sub(lambda m: _like(m[1], f"{_STEM.get(m[1].lower(), m[1].lower())}iye{m[2] or ''}"), text)
    text = _FUTURE.sub(lambda m: _like(m[1], f"{_STEM.get(m[1].lower(), m[1].lower())}ye{m[2]}"), text)
    text = _WORD.sub(lambda m: _like(m[0], _WORDS[m[0].lower()]) if m[0].lower() in _WORDS else m[0], text)
    return _WORD.sub(lambda m: _NAMES.get(m[0].lower(), m[0]), text)


def weights(text: str) -> tuple[str, bool]:
    """Repairs a misheard "ratti" straight after a number. Says whether it did, because a person should check it."""
    fixed = _RATTI.sub("ratti", text)
    return fixed, fixed.lower() != text.lower()
