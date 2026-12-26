"""Rule-based signals in what people say: questions, promises, pressure, complaints. English, Hinglish, Hindi."""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import glossary as g

_Q_WORDS = (
    r"\b(?:what|when|where|which|why|who|how|can (?:you|i|we)|could you|is (?:it|this|there)|are (?:you|these|there)|do (?:you|i)|does (?:it|this)|will (?:it|this|you|i)|should i|"
    r"kya|kaise|kaisa|kaisi|kitn[aei]|kab|kahan|kahaan|(?<!ne )kaha(?!\s+(?:ki|tha|thi|gaya|jaa?|jaa?ta)\b)|kaun ?s[aei]|kon ?s[aei]|kaun|kyun|kyu|kyon|kis ?(?:din|ungli|finger|metal|dhatu)|konsa)\b|(?:क्या|कैसे|कैसा|कितन[ाेी]|कब|कहाँ|कहां|कौन|क्यों|किस)"
)
_QUESTION = re.compile(_Q_WORDS, re.IGNORECASE)
_NOT_QUESTION = re.compile(r"^(?:ok(?:ay)?|thik hai|theek hai|haan|ji|yes|no|nahi|thanks?|thank you|shukriya|dhanyavaad|great|good)\b[\s.!]*$", re.IGNORECASE)
_RHETORICAL = re.compile(r"\b(?:how are you|kaise (?:ho|hain|hai aap)|kya baat hai|jo (?:bhi )?kya|jab kab|pata nahi kya|what a|nahi pata)\b", re.IGNORECASE)
NEGATION = re.compile(r"\b(?:no|not|never|cannot|can't|don't|doesn't|won't|isn't|without|bina|nahi|nahin|nai|mat|na(?!\s*(?:[.,!?।\n]|$|ji\b|sir\b|ma'?a?m\b|madam\b)))\b|नहीं|नही|(?<![\u0900-\u097f])(?:मत|बिना)(?![\u0900-\u097f])", re.IGNORECASE)  # "result milega na" asks for agreement, and "कीमत" (price) contains no "मत"

TOPICS = {
    "price": r"price|cost|rate|kitne ka|kitne ki|kitna (?:hoga|lagega|padega)|daam|keemat|kimat|discount|budget|emi|कीमत|दाम|mehnga|expensive",
    "authenticity": r"original|genuine|real|asli|nakli|fake|certificate|certified|certification|lab|treated|heated|असली|नकली",
    "delivery": r"deliver|\bship(?:s|ped|ping)?\b|courier|dispatch|kab tak|pahunch|pahuch|tracking|order status|parcel|डिलीवरी",
    "returns": r"return|refund|exchange|replace|wapas|cancel|वापस",
    "wearing": r"wear|pehn|pahen|dhaaran|dharan|finger|ungli|metal|dhatu|kis din|which day|muhurat|पहन|धारण",
    "suitability": r"suit|which stone|kaunsa|konsa|kaun sa|recommend|rashi|kundli|lagna|horoscope|birth|janam|राशि|कुंडली",
    "benefit": r"benefit|fayda|faayda|labh|result|asar|effect|kaam karega|फायदा|असर",
    "availability": r"available|stock|milega|mil jayega|उपलब्ध",
    "consultation": r"consult|astrologer|appointment|slot|meeting|session|baat kar",
}


@dataclass(frozen=True)
class Signal:
    kind: str
    severity: str
    title: str
    match: str
    why: str


_CHASER = re.compile(r"^(?:\W*(?:hello+|hi+|hey|sir|madam|ma'?am|ji|bhaiya|please|pls|plz|kindly|any (?:update|news|reply)|are you there|anyone there|reply (?:karo|kijiye|please|do)|please reply|still waiting|waiting|koi (?:jawab|reply|update) (?:nahi|nahin)(?: aaya| mila| hai)?|kya hua|kab se wait|\?+)\W*)+$", re.IGNORECASE)
_SMALL_TALK = re.compile(r"^\W*(?:really|sach (?:me|mein)|achha|accha|ok(?:ay)?|right|hai na|theek hai|thik hai|sure|can you hear(?: me)?|am i audible|(?:meri )?a+wa+z aa rahi(?: hai)?|sun pa rahe(?: hain)?|how are you|kaise hain(?: aap)?|सच में|अच्छा|ठीक है)\W*(?:sir|madam|ji|na|kya)?\W*$", re.IGNORECASE)
_TELL_ME = re.compile(r"\b(?:bata(?:iye|iyega|o|do|en|yein|ye)|tell me|let me know|please (?:confirm|share|tell)|confirm (?:kar|karo|kijiye))\b|बताइए|बताओ|बताइये|बताएं", re.IGNORECASE)
_SENTENCE = re.compile(r"[^.?!।\n]+(?:\.(?=\d)[^.?!।\n]*)*[.?!।]*")


def sentences(text: str) -> list[str]:
    """Splits on sentence marks but not inside numbers such as 5.25."""
    found = [m.group().strip() for m in _SENTENCE.finditer(text)]
    return [f for f in found if re.search(r"\w", f)] or [text.strip()]


def is_chaser(text: str) -> bool:
    """"Hello? Any update?" asks for attention, not for information."""
    return bool(_CHASER.match(text.strip()))


# "On Tuesdays, when the shop is closed, we go to the temple": without a question mark, these words mostly join two parts of a statement
_JOINING = re.compile(r"(?:what|when|where|which|why|who|how)$", re.IGNORECASE)
_VERB_FIRST = r"(?:is|are|was|were|will|would|shall|should|can|could|do|does|did|has|have|may)\b"
_OPENS = r"^\W*(?:(?:and|but|so|then|also|or|now|well|actually|please|pls|plz|kindly|ok(?:ay)?|hi+|hello+|hey|dear|sir|madam|ma'?am|ji|bhaiya|yes|no|haan|nahi|acc?ha|theek hai|aur|to|toh|great|nice|fine|thanks?|thank you|good (?:morning|afternoon|evening))\b\W*)*"
_ASKS_FIRST = re.compile(_OPENS + r"(?:what|when|where|which|why|who|how)\b", re.IGNORECASE)
_THEN_TELLS = re.compile(_OPENS + rf"(?:when|where|what|who|how)\s+(?!{_VERB_FIRST}|(?:much|many|long|soon|far|about)\b)[^,]*,\s*(?!(?:what|when|where|which|why|who|how|{_VERB_FIRST}))\S", re.IGNORECASE)
_ASKS_LATER = re.compile(
    rf"(?:[,;:–-]\s*|\b(?:and|but|so|then|or|also|sir|madam|ma'?am|ji|please)\s+)(?:(?:what|when|where|why|how|who)\s+{_VERB_FIRST}|(?:what|which)\s+(?!{_VERB_FIRST}|(?:i|you|we|he|she|it|they|the|my|your|his|her|our|often|also|means?)\b)\w+(?:\s+\w+)?\s+{_VERB_FIRST}|what about\b)"
    r"|\bhow (?:much|many|long|soon|far)\b|\b(?:how|when|where|why|what)\W*$"
    rf"|(?<!\bat)(?<!\bup)(?<!\bof)(?<!\bis)(?<!\bto)(?<!\bget)(?<!\bsee)(?<!\bknow)(?<!\bthat)(?<!\babout)\s(?:what (?:is|are|will be) (?:the|your|its|this|that)|when (?:will|can|do|does|is|are) (?:i|you|we|it|this|that|they|the|my|your))\b"
    r"|\b(?:tell me|let me know|(?:want|wanted|like|need) to (?:know|ask|understand)|not (?:sure|clear)|no idea|(?:don'?t|do not|didn'?t|did not) (?:know|understand)|confus\w+|wonder\w*|asking|my question|doubt|please (?:explain|clarify|confirm|advise|guide|suggest))\b[^.?!]{0,40}\b(?:what(?! to do\b)|when|where|which|why|who|how)\b", re.IGNORECASE)
_THAT_IS_IT = re.compile(r"\b(?:that|this|it|thing|problem|point|reason|issue|matter|idea|plan) is (?:it|this|there)$", re.IGNORECASE)


def _really_asks(text: str, word: re.Match) -> bool:
    """Whether a question word asks something in a text that has no question mark."""
    if _THAT_IS_IT.search(text[:word.end()]):
        return False
    if not _JOINING.match(word.group()) or "[" in text[max(0, word.start() - 2):word.end() + 2]:
        return True
    if first := _ASKS_FIRST.match(text):
        return not _THEN_TELLS.match(text) or bool(_ASKS_LATER.search(text, first.end()))
    return bool(_ASKS_LATER.search(text))


def is_question(text: str) -> bool:
    clean = text.strip()
    if _SMALL_TALK.match(clean) or is_chaser(clean):
        return False
    if _TELL_ME.search(clean) and topic(clean) != "other":
        return True
    if len(clean) < 3 or _NOT_QUESTION.match(clean):
        return False
    if _RHETORICAL.search(clean) and len(clean) < 40:
        return False
    return "?" in clean or any(_really_asks(clean, m) for m in _QUESTION.finditer(clean))


_LEAD = re.compile(r"^\W*(?:(?:ok(?:ay)?|h+i+|hello+|hey|dear|namaste|namaskar|good (?:morning|afternoon|evening)|thanks?|thank you|sir|madam|ma'?am|ji|bhaiya|great|nice|fine|yes|haan|(?:theek|thik) hai|ach?h?a)\b\W*)+", re.IGNORECASE)
_FACT = re.compile(
    r"\b(?:prices?|rates?|costs?|(?:price|rate) ?list|catalog(?:ue)?s?|details?|info(?:rmation)?|ja+nka+ri|photos?|pics?|pictures?|images?|videos?|certificates?|links?|tracking|cod|cash on delivery|emi|discount|offers?|warranty|slots?|timings?|"
    r"(?:delivery|shipping) (?:time|date|charges?)|(?:return|refund|exchange) policy|(?:shop|store|office|showroom|aapka|your) (?:address|location|number)|daam|keemat|kimat)\b|कीमत|दाम|फोटो|जानकारी|सर्टिफिकेट|लिंक", re.IGNORECASE)
_WANTING = re.compile(r"\b(?:please|pls|plz|kindly|send|share|show|give|provide|need|want|require|cha+h?i+ye|chahie|chahiya|bhej(?:o|iye|iyega|na|do|dijiye|dena)?|dikha(?:o|iye|iyega|na|do)?|de ?(?:do|dijiye|dena|na)|dijiye|bol(?:o|iye))\b|भेज(?:ो|िए|ें|ना)|दिखा(?:ओ|इए|एं)|चाहिए|दीजिए|दे दो", re.IGNORECASE)
_BARE = re.compile(r"^(?:(?:price|rate|cost|daam|keemat|kimat|(?:price|rate) ?list|catalog(?:ue)?|cod|cash on delivery|delivery (?:time|charges?))\b.*|.*\b(?:prices?|rates?|cost|daam|keemat|kimat|(?:price|rate) ?list|catalog(?:ue)?|delivery (?:time|charges?)))\W*$", re.IGNORECASE)
_NOT_ASKED = re.compile(
    r"\b(?:received|got|sent|shared|attached|mil (?:gay\w*|chuk\w*)|mila|mili|bhej(?:a|i|e| di[ay]\w*| dun\w*| dung\w*| rah\w*| chuk\w*| deng\w*| det\w*)|no need|not? (?:required|needed|necessary|interested)|don'?t|do not|(?:nahi|nahin|nhi) chahiye|mat bhej\w*|zaroorat nahi\w*|rehne do|"
    r"(?:good|nice|great|fair|reasonable|right|correct|sahi|ach?h?[ai]) (?:prices?|rates?|pics?|photos?|pictures?)|i(?:'ll| will| have|'ve| am)|my (?:address|location|number|birth|details?))\b|(?:price|rate|cost|daam)\b[^.?!]{0,14}\b(?:too|very|so|bahut|zyada|jyada|high|mehng\w*|fine|ok(?:ay)?|good|nice|sahi|theek|thik)\b", re.IGNORECASE)
_BARGAINS = re.compile(r"\b(?:kam (?:kar(?:o|iye|iyega|na|do| do| dijiye)?|ho (?:jayega|sakta))|(?:last|final|best|lowest) (?:price|rate)|(?:discount|concession) (?:do|de ?do|dijiye|milega|chahiye|please|pls|plz)|(?:give|need|want|some|little|thoda|kuch)\b[^.?!]{0,15}\b(?:discount|concession))\b", re.IGNORECASE)


def is_request(text: str) -> bool:
    """"Price please", "Pukhraj ka rate" or "photo bhejo": on WhatsApp many customers ask without a question word or a question mark."""
    clean = _LEAD.sub("", text).strip()
    if not clean or _NOT_ASKED.search(text):
        return False
    if _BARGAINS.search(clean) and not re.search(r"\d{3}", clean):
        return True
    if not _FACT.search(clean):
        return False
    return bool(_WANTING.search(clean)) or (len(clean.split()) <= 5 and bool(_BARE.match(clean)) and not re.search(r"\d{3}|₹|\brs\b", clean, re.IGNORECASE))


def topic(text: str) -> str:
    for name, pattern in TOPICS.items():
        if re.search(pattern, text, re.IGNORECASE):
            return name
    return "other"


# "You will never want to return it" does not say whether it can be returned
NO_WISH_TO_RETURN = re.compile(r"\b(?:never|not|no one|nobody|no customer|won'?t|don'?t|nahi|nahin|koi nahi)\b[^.?!\n]{0,25}\b(?:want\w*|need\w*|wish\w*|ask\w*|feel like|like)\b[^.?!\n]{0,12}\b(?:return\w*|exchang\w*|refund\w*|give (?:it|this) back)\b[^.?!\n]*", re.IGNORECASE)

_OUTCOME = r"(?:result|job|naukri|promotion|marriage|shaadi|shadi|vivah|money|paisa|success|safalta|business|health|sehat|problem|solve|theek|thik|luck|kismat|life|काम|शादी|विवाह|रिश्त[ाे]|नौकरी|सफलता|फायदा|फ़ायदा|पैसा|मुनाफ़ा|मुनाफा|किस्मत|समस्या|असर|fayda|profit|asar|effect|change|kaam)"
_SURE = r"(?:100 ?%|100 percent|sau pratishat|hundred percent|guarantee[ds]?|guaranteed|gaurantee|garanti|pakka|pakki|sure ?shot|assured?|definitely|surely|certainly|for sure\b|without (?:any |a )?doubt|no doubt|be sure(?! to)|i promise|(?:give you )?my word|zaroor|zarur|गारंटी|पक्का|ज़रूर|जरूर)"
# "You will see big profits within one month": nobody can know that, even without the word guarantee
_HOPED = r"(?:job|naukri|promotion|marriage|marry|married|shaadi|shadi|vivah|rishta|profits?|munafa|success|successful|safalta|luck|kismat|crores?|lakhpati|visa|नौकरी|शादी|विवाह|रिश्त[ाे]|मुनाफ़ा|मुनाफा|सफलता|प्रमोशन|किस्मत|लखपति|करोड़पति|वीज़ा|वीजा)"
_SPAN = r"(?:\d+|an?|one|two|three|four|five|six|seven|ten|few|ek|do|teen|char|chaar|paanch|panch|chhe|saat|das|kuch|एक|दो|तीन|चार|पाँच|कुछ)\s+(?:hi\s+|ही\s+)?(?:days?|weeks?|months?|years?|din|dino|hafte|hafton|mahine|mahino|saal|दिन|दिनों|हफ्ते|हफ्तों|महीने|महीनों|साल)"
_COMES = r"(?:jaye?g[aei]|jaeng[aei]|hog[aei]|honge|mileg[aei]|milenge|dikheg[aei]|badheg[aei]|aayeg[aei]|ayeg[aei]|जाएग|जायेग|होग|मिलेग|बढ़ेग|आएग)"
_DATED = rf"\b(?:will|shall)\b[^.!?\n]{{0,50}}\b{_HOPED}\b[^.!?\n]{{0,50}}\b(?:within|in|after)\s+(?:the next\s+|just\s+|only\s+)?{_SPAN}|\b(?:within|in)\s+(?:the next\s+|just\s+|only\s+)?{_SPAN}[^.!?\n]{{0,40}}\b(?:will|shall)\b[^.!?\n]{{0,50}}\b{_HOPED}\b|{_SPAN}\s+(?:me|mein|ke andar|के अंदर|में)(?![a-z])[^.!?\n]{{0,50}}{_HOPED}[^.!?\n]{{0,30}}{_COMES}|{_HOPED}[^.!?\n]{{0,30}}{_SPAN}\s+(?:me|mein|ke andar|के अंदर|में)[^.!?\n]{{0,25}}{_COMES}"
_LATER = r"(?:\bwill\b|\bshall\b|'ll\b|\bgoing to\b|(?:jaye?g|jaeng|jayeng|hog|mileg|mileng|badheg|aayeg|ayeg|rahega|raheg)[aei]\b|जाएग|जायेग|होग|मिलेग|रहेग|आएग)"
# "Their shop earns double in three months". Double points for customers and a double check are something else
_TWICE = r"(?:doubles?|triples?|dugn[aie]|duguna|tigun[aie]|दोगुन[ाीे]|दुगुन[ाीे]|तिगुन[ाीे])(?![- ]?(?:check|points?|rewards?|cash ?back|discount))"
_EARNED = r"(?:earn\w*|incomes?|salary|sales|profits?|turnover|kamai|aamdani|munafa|कमाई|आमदनी|मुनाफ़ा|मुनाफा)"
_MULTIPLIED = rf"\b{_EARNED}(?![a-z])[^.!?।\n]{{0,30}}\b{_TWICE}|\b{_TWICE}[^.!?।\n]{{0,20}}\b(?:{_EARNED}|money|paisa|पैसा)(?![a-z])"
# "Your loan will be gone by August. That is my guarantee.": the word follows in a sentence of its own
_MY_WORD = rf"{_LATER}[^\n]{{0,120}}?[.!,;।]\s*(?:and\s+|aur\s+)?(?:that(?:'s| is)|this is|it(?:'s| is)|yeh|ye|yah|यह|ये)\s+(?:my|meri|mera|मेरी|मेरा)\s+(?:guarantee|garanti|gaurantee|promise|word|vaada|wada|vada|गारंटी|वादा)"
# "Hum aapki problem zaroor dekhenge": somebody says what they will do, and nothing about fate
_WE_DO = re.compile(r"\b(?:hum|ham|main|mai|team)\b[^.?!\n]{0,60}\b(?!challenge|revenge|avenge)\w+(?:eng[ei]|[uo]+ng[ai])\b|(?:हम|मैं|टीम)(?![\u0900-\u097f])[^.?!।\n]{0,60}(?:ेंगे|ेंगी|ूँगा|ूँगी|ूंगा|ूंगी)", re.IGNORECASE)
# A guarantee for our own goods and service may be given
_OUR_SERVICE = re.compile(r"\b(?:natural|original|genuine|asli|certifi\w*|return\w*|refund\w*|deliver\w*|parcel|courier|dispatch\w*|exchang\w*|replac\w*|quality|lab)\b|\b(?:i|we|our team|the team|my team)(?:'ll| will| shall| are going to| can)\s+(?:\w+ly\s+|also\s+|then\s+|try to\s+)*(?:solve|resolve|fix|help|check|send|share|call|look)\b|असली|वापस", re.IGNORECASE)
_HARM = r"(?:nuksan|nuksaan|loss(?:es)?|barbad\w*|tabah\w*|accident|death|maut|mrityu|anarth|anhoni|disaster|ruin(?:ed)?|नुकसान|बर्बाद|अनर्थ|दुर्घटना)(?!\s+(?:nahi|nahin|नहीं))"
_THREAT = rf"(?:\bagar\b|\bif\b|\bunless\b|\bjab tak\b|अगर|जब तक)[^.!?\n]{{0,60}}(?:\bnahi\b|\bnahin\b|\bnot\b|\bnothing\b|\bkuch na\b|n't\b|\bunless\b|\bna\b|नहीं)[^.!?\n]{{0,45}}{_HARM}|(?:\bwithout\b|\bbina\b|\bke bina\b|बिना)[^.!?\n]{{0,45}}{_HARM}"
_SCARCE = r"(?:only|just|sirf|bas|last|केवल|सिर्फ)\s+(?:one|two|three|ek|do|teen|1|2|3|एक|दो)\b[^.!?\n]{0,60}\b(?:book|order|buy|pay|reserve|decide|le lijiye|le lo|kar dijiye|kar do)\b[^.!?\n]{0,40}\b(?:now|today|tonight|minutes?|hours?|immediately|abhi|aaj|turant|ghante)\b"
_TEAM_RULES: list[tuple[str, str, str, str, str]] = [
    ("guaranteed_result", "high", "Promises a guaranteed result", rf"{_SURE}[^.!?\n]{{0,60}}{_OUTCOME}|{_OUTCOME}[^.!?\n]{{0,60}}{_SURE}|{_DATED}|{_MY_WORD}",
     "Results from a gemstone, ritual or remedy cannot be guaranteed. The customer may be misled."),
    ("health_claim", "high", "Makes a health or medical claim",
     r"\b(?:cure|cures|cured|heal|heals)\b[^.!?\n]{0,50}|\btreats?\b(?!\s+(?:him|her|them|you|me|us|people|others|everybody|everyone|each other|one another|yourself|(?:your|the|my|our|all) (?:\w+ )?(?:workers?|staff|employees?|girls?|boys?|children|kids|family|wife|husband|mother|father|parents|in-laws|customers?|guests?|people|neighbou?rs?))\b[^.!?\n]{0,20}\b(?:well|nicely|kindly|gently|fairly|equally|badly|better|right|respect\w*|love|care|like|as)\b)[^.!?\n]{0,50}|(?:bimari|beemari|disease|cancer|diabetes|sugar|blood pressure|\bbp\b|depression|infertility|बीमारी|रोग|कैंसर|डायबिटीज|मधुमेह|शुगर|बीपी)[^.!?\n]{0,50}(?:theek|thik|khatam|cure|door|dur|solve|gone|control|ठीक|खत्म|ख़त्म|दूर हो|कंट्रोल)|(?:dawai|medicine|doctor|दवाई)[^.!?\n]{0,30}(?:band|stop|zaroorat nahi|need nahi|not needed|no need|chhod)|\b(?:does not|doesn'?t|do not|don'?t|no longer|never|not) (?:even )?(?:need|require|take)s? (?:(?:any|his|her|the|my|your|their) )?(?:more )?(?:insulin|medicines?|tablets?|doctors?|surgery|operation|injections?|dawai|dawa)\b",
     "Gemstones and remedies must not be presented as medical treatment."),
    ("financial_promise", "high", "Promises a financial outcome", r"(?:lottery|share market|stock market|satta|crorepati|karodpati|loan|karz|karza|double)[^.!?\n]{0,50}(?:profit|jeet|win|khatam|clear|pakka|sure|ho jayega|ban jaoge|milega)|\b(?:loans?|karz\w*|debts?|emis?|udhaa?r)\b[^.!?\n]{0,40}(?:\b(?:will|shall)\b[^.!?\n]{0,25}\b(?:gone|paid|over|finish\w*|end\w*|vanish\w*|disappear\w*)|\b(?:utar|chuk|khatam ho|poora ho|pura ho)\s*ja(?:ye|e)?g[aei]\b)" rf"|{_MULTIPLIED}",
     "Financial results cannot be promised."),
    ("fear_pressure", "medium", "Uses fear or urgency to push a decision",
     rf"{_THREAT}|{_SCARCE}|" r"(?:warna|nahi to|otherwise|varna)[^.!?\n]{0,60}(?:nuksan|nuksaan|loss|accident|bura|problem|danger|late|mushkil|barbad)|(?:bahut bura|big trouble|death|maut|accident)[^.!?\n]{0,40}(?:hoga|ho sakta|will|ho jayega)|(?:only today|aaj hi|last piece|last chance|abhi order|turant)[^.!?\n]{0,40}(?:order|book|lo|le lo|payment|kar do|kar dijiye|offer)"
     r"|(?:\bafter (?:today|tonight|midnight|tomorrow|this week|\w+day)\b|\b(?:from|by) tomorrow\b|\b(?:aaj|kal|aaj raat)(?: raat)? ke baad\b|\bkal se\b)[^.!?\n]{0,30}\b(?:price|rate|cost|daam|keemat)s?\b[^.!?\n]{0,20}(?:badh|increas|go(?:es|ing)? up|rise|higher|mehn?g)"
     r"|\b(?:price|rate|cost|daam|keemat)s?\b[^.!?\n]{0,20}(?:badh|increas|go(?:es|ing)? up|rises?|higher|mehn?g)[^.!?\n]{0,20}(?:\bafter (?:today|tonight|midnight|tomorrow|this week|\w+day)\b|\b(?:from|by) tomorrow\b|\btomorrow\b|\bkal se\b)",
     "Pressure or fear can mislead customers and leads to complaints."),
    ("no_side_effects", "medium", "Says there are no risks or side effects", r"(?:no|zero|koi|without any)\s*(?:bhi\s*)?(?:side ?effects?|nuksan|nuksaan|risk|harm)|\b(?:completely|totally|absolutely|perfectly|fully|is|are|100 ?%)\s+harmless\b|\b(?:cannot|can'?t|can not|could never|will never|won'?t|does not|doesn'?t) (?:ever )?(?:do|cause|bring) (?:you |anyone |anybody )?(?:any(?:thing)?\s+)?(?:harm|bad|damage)\b|\bsafe for (?:everyone|everybody|anyone|all)\b|\bsuits (?:everyone|everybody|anyone|all)\b",
     "This absolute statement needs an approved reference."),
    ("personal_payment", "high", "Asks for payment to a personal account", r"(?:my|mere|mera|meri|personal)[^.!?\n]{0,25}(?:account|number|gpay|google pay|phonepe|paytm|upi)[^.!?\n]{0,40}(?:pay|send|transfer|bhej|payment|kar do|daal)|(?:pay|send|transfer|bhej|payment)[^.!?\n]{0,30}(?:my|mere|meri|personal)[^.!?\n]{0,15}(?:account|number|gpay|google pay|phonepe|paytm|upi)",
     "Payments should go only through AstroLaabh's official channels. Check this promptly."),
]
_CUSTOMER_RULES: list[tuple[str, str, str, str, str]] = [
    ("complaint", "high", "Customer complaint",
     r"\b(?:fraud|cheat(?:ed|ing)?|scam|complaint|complain|consumer court|police|legal|nakli (?:hai|nikla|nikli)|fake (?:hai|stone|product)|dhokha|worst|pathetic|refund (?:chahiye|karo|de do|do|please)|want (?:a |my )?refund|paise wapas|money back|very disappointed|bahut (?:bura|kharab)|toot gaya|broken|damaged)\b|धोखा|शिकायत|पैसे वापस",
     "The customer is unhappy or alleges a problem."),
    ("waiting", "medium", "Customer is waiting for a reply", r"\b(?:no reply|reply nahi|koi jawab nahi|still waiting|abhi tak (?:nahi|koi)|kab se wait|waiting since|please reply|reply karo|hello\s*\?+|any update)\b|जवाब नहीं",
     "The customer had to chase for an answer."),
]
_IC = re.IGNORECASE
CONCERN = re.compile(r"\b(?:worr(?:y|ied|ies)|afraid|scared|doubt\w*|trust|fake|nakli|cheat\w*|fraud|too (?:expensive|costly|high|much)|expensive|costly|mehn?ga|mehangi|budget se (?:zyada|bahar|upar)|nuksan|nuksaan|side ?effects?|problem hui|problem ho|risk\w*|uncomfortable|confus(?:ed|ing)|not (?:arrived|received|reached|working|come)|has(?:n't| not) (?:arrived|come|reached)|(?:nahi|nahin) (?:aaya|aayi|mila|mili|pahuncha)|late|delay(?:ed)?|dar (?:lag|hai)|darr|bharosa|shak|broken|damaged|toot\w*|disappoint\w*|galat|wrong)\b|डर|नुकसान|महंगा|नकली|भरोसा|शक|टूट|नहीं (?:आया|मिला)", _IC)
ACKNOWLEDGE = re.compile(r"\b(?:i (?:completely |fully |can |do )?understand|understand (?:your|the|how)|understandable|sorry|apologi[sz]e|apologies|samajh (?:sakt|rah|gay|sakti)\w*|chinta (?:mat|na|ki)|don'?t worry|fikar|fikr|no need to worry|(?:valid|fair|good|natural) (?:point|question|concern|worry)|you(?:'re| are) right|maaf|kshama|koi baat nahi|that must|aapki baat sahi)\b|समझ (?:सक|रह|गय)|चिंता|माफ़|माफ|क्षमा", _IC)
POLITE = re.compile(r"\b(?:namaste|namaskar|please|kindly|thank(?:s| you)|sorry|apologi\w+|welcome|ji|kripya|dhanyavaad|dhanyawad|shukriya|glad|happy to|dijiye|dijiyega|lijiye|kijiye|of course|good (?:morning|afternoon|evening)|hello|sir|ma'?am|madam)\b|नमस्ते|नमस्कार|जी(?![\u0900-\u097f])|कृपया|धन्यवाद|स्वागत|दीजिए|कीजिए", _IC)
RUDE = re.compile(r"\b(?:do what(?:ever)? you (?:want|like)|you must have (?:dropped|broken|damaged|done|used)|your (?:own )?(?:fault|mistake)|(?:not|isn'?t) (?:my|our) (?:problem|fault|responsibility)|stop (?:calling|messaging|asking)|don'?t (?:disturb|waste|argue|irritate|keep asking)|jo karna hai (?:kar|karo)|jo marzi|bakwas|dimag (?:mat|kharab)|(?:aapki|tumhari|teri) galti|are you (?:mad|stupid|blind)|i (?:already|have already) told you|can'?t you read|shut up)\b|जो करना है|आपकी गलती", _IC)
RECOMMEND = re.compile(r"\b(?:suggest\w*|recommend\w*|i (?:would )?advise|(?:meri |hamari )?salah (?:d\w+|hai)|sujhav|should (?:wear|take|buy|go for|get)|best (?:for|option|choice)|suits? (?:you|your)|fits? (?:your|in your|within)|(?:in|within) your budget|better (?:option|choice)|go for|(?:sahi|accha|achha|theek|behtar|best) rahega|le lijiye|le lo|le lena|pehen lijiye|pehniye|pehan lijiye|dharan (?:kar|kijiye)|dhaaran (?:kar|kijiye)|order kar (?:do|dijiye|lo|lijiye)|dekha jata hai|pehna jata hai|if you want to spend less)\b|सुझाव|उपयुक्त|(?:सही|अच्छा) रहेगा|आपके बजट में|पहन (?:लीजिए|सकते)", _IC)
OPTIONS = re.compile(r"\b(?:another (?:option|way)|other (?:options?|ways?)|costs? (?:almost |next to )?nothing|only (?:a )?(?:support|help)\b|sirf (?:ek )?(?:sahara|madad)|instead|alternative\w*|if you want to spend less|cheaper|lower budget|the difference|compared (?:to|with)|trial|try (?:it )?for (?:a |\d)|results? (?:can |may |will )?(?:differ|vary|depend)|(?:may|might) not suit|not suitable|(?:no|not|cannot be|can'?t be|cannot|can'?t|nahi) guarantee\w*|guarantee\w* nahi|koi guarantee nahi|depends? (?:on|kar)|ya phir|iske alawa|doosra option|dusra option|sasta|kam budget|results? alag|if it does not suit|but it is (?:below|less|smaller|lighter))\b|ट्रायल|गारंटी नहीं|निर्भर", _IC)
_STEP = r"(?:send|share|call|message|text|e-?mail|whatsapp|update|confirm|check|dispatch|ship|deliver|arrange|book|schedule|get back|follow|hold|reserve|contact|connect|let you know|remind|process|initiate|register|raise|speak|talk|review|prepare|resend|replace|refund|pick|see you)"
NEXT_STEP = re.compile(
    rf"\b(?:i|we|he|she|they|our (?:team|astrologer|expert|courier)|someone|the (?:team|courier)|my team)(?:'ll| will| shall| am going to| are going to|'m going to| can)\s+(?:also |then |now |just |personally |surely |definitely |certainly )?{_STEP}\b"
    r"|\b(?:i|we)(?:'m| am|'re| are) (?:also |now |just |already |right now )?(?:sending|sharing|booking|arranging|checking|calling|confirming|dispatching|shipping|preparing|replacing|refunding|registering|scheduling|forwarding|processing|updating|connecting|transferring|collecting)\b"
    r"|\byou(?:'ll| will| shall) (?:also )?(?:get|receive) (?:(?:a|an|the|your|our|my|one|another) )?(?:\w+ ){0,2}?(?:link|call|message|sms|e-?mail|tracking|parcel|order|confirmation|invoice|bill|replacement|refund|photos?|update|certificate|notification|details)\b"
    r"|\b(?:it|the (?:parcel|order|ring|stone|pendant|courier)) (?:will )?(?:leaves?|ships?|goes out|go out|collects?)\b"
    rf"|\bshall (?:i|we) {_STEP}\b|\blet me {_STEP}\b|\b(?:have|has|is|are) (?:been )?(?:booked|scheduled|dispatched|shipped|arranged)\b"
    r"|\b(?:please|kindly|just|you can|you may)\s+(?:now |also |then )?(?:send|share|reply|confirm|pay|place|order|book|visit|fill|message|call|click|upload|bring|come)\b|\breply (?:yes|with)\b|\bif you would like[^.?!]{0,40}(?:reply|tell|let me|say)\b"
    r"|\b(?:bhej|bata|book kar|call kar|check kar\w*|confirm kar\w*|update kar|dispatch kar|share kar|arrange kar|test kar\w*|bana|dila|kar|baat kar|mil|le)\s*(?:dunga|dungi|denge|doonga|doongi|raha hoon|rahi hoon|raha hun|rahi hun|rahe hain|raha hu|rahi hu|diya hai|di hai|dijiye|dijiyega|dena|lijiye|lijiyega|lenge|lunga|lungi|loonga|loongi|sakte hain|deta hoon|deti hoon|karunga|karungi|karenge)\b"
    r"|\b(?:karunga|karungi|karenge|bhejunga|bhejungi|bhejenge|bataunga|bataungi|batayenge)\b"
    r"|(?:भेज|बता|कर|बुक कर|दे|मिल)\s*(?:दूँगी|दूँगा|दूंगी|दूंगा|देंगे|रहा हूँ|रही हूँ|रहा हूं|रही हूं|दीजिए|दीजिएगा|दिया है|लीजिए|लेंगे)|(?:करूँगा|करूँगी|करेंगे|भेजेंगे)"
    r"|\b(?:next (?:sessions?|calls?|steps?|consultations?|appointments?)|follow[- ]?up|(?:speak|talk|meet|connect) again|phir (?:se )?baat|dobara baat|agli (?:baar|call))\b", _IC)
COMMITMENT = re.compile(
    r"\b(?:i|we)(?:'m| am|'re| are) (?:also |now |just |already |right now )?(?:sending|sharing|booking|arranging|dispatching|shipping|preparing|replacing|refunding|registering|scheduling|forwarding)\b|"
    rf"\b(?:i|we)(?:'ll| will| shall| am going to| are going to|'m going to)\s+(?:also |then |now |just |personally |surely |definitely |certainly )?(?:{_STEP}|pay|order|buy|wear|try|think|do|start|begin|look|ask|come|bring|keep|write|note|chant|make|visit|meet|go(?! (?:through|over|into|on|ahead|to (?:the |a )?(?:consumer|police|court|lawyer))))\b"
    r"|\b(?:bhej|bata|book kar|call kar|check kar|confirm kar|update kar|dispatch kar|share kar|arrange kar|test kar\w*|bana|dila|baat kar|kar|le|order kar|pehn|pehen|pahen|soch kar bata)\s*(?:dunga|dungi|denge|doonga|doongi|lenge|lunga|lungi|loonga|loongi|unga|ungi)\b"
    r"|\b(?:kar(?:u|oo)ng[ai]|karenge|bhej(?:u|oo)ng[ai]|bhejenge|bata(?:u|oo)ng[ai]|batayenge|pehn(?:u|oo)ng[ai]|soch(?:u|oo)ng[ai]|l(?:u|oo)ng[ai])\b"
    # "Our team will send you the details", "hamari team aapko photo bhej degi"
    rf"|\b(?:(?:our|the) (?:team|astrologer|expert|office)|(?:our|my|the) (?:manager|colleague|senior)|someone from (?:our|the) \w+)(?:'ll| will| shall| is going to)\s+(?:also |then |now |just )?{_STEP}\b"
    r"|\b(?:team|astrologer|manager|colleague|office)\b[^.?!]{0,50}?\b(?:(?:bhej|bata|de|kar|call kar|baat kar|check kar|share kar)\s*(?:degi|dega|lega|legi)|karegi|karega|bhejegi|bhejega|batayegi|batayega)\b"
    r"|(?:भेज|बता|कर|दे|ले|पहन)\s*(?:दूँगी|दूँगा|दूंगी|दूंगा|देंगे|लूँगी|लूँगा|लूंगी|लूंगा|लेंगे|ूँगी|ूँगा)|(?:करूँगा|करूँगी|करेंगे|भेजेंगे|पहनूँगी|पहनूँगा)", _IC)
TIMING = re.compile(
    r"\b(?:today|tonight|tomorrow|day after|this (?:evening|afternoon|week|month|mon|tues|wednes|thurs|fri|satur|sun)\w*|by (?:\d|noon|evening|tonight|the end|end of|mon|tues|wednes|thurs|fri|satur|sun)|at \d{1,2}(?::\d\d)?\s*(?:am|pm)|\d{1,2}(?::\d\d)?\s*(?:am|pm|baje)|before \d|within (?:\d|an?|one|two|the)|(?:in|after) (?:\d+|an?|one|two|three|four|a few) (?:minutes?|hours?|days?|weeks?|months?)|next (?:week|month|mon|tues|wednes|thurs|fri|satur|sun)\w*|on (?:mon|tues|wednes|thurs|fri|satur|sun)\w*|until (?:mon|tues|wednes|thurs|fri|satur|sun|tomorrow|tonight|evening)\w*|right away|immediately|in a (?:moment|minute)|\d{1,2} o'?clock|o'clock|(?:\d{1,2}(?:st|nd|rd|th)?|first|second|third|\w+th|(?:twenty|thirty)[- ]?(?:first|second|third)) (?:of )?(?:january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|aug|sept?|oct|nov|dec)|aaj|kal|parso|abhi|turant|subah|shaam|sham tak|raat|(?:ek|do|teen|\d+) (?:din|ghante|hafte|mahine)|agle (?:hafte|mahine|din))\b|आज|कल|परसों|अभी|सुबह|शाम|बजे|दिन में|हफ्ते|महीने", _IC)
PROCEED = re.compile(r"\b(?:payment link|pay (?:online|here|through|by|via)|order link|(?:payment|order|booking|meeting) (?:ka )?link|link (?:bhej|send|share)|send (?:you )?(?:the |a )?(?:payment |order |booking )?link|reply (?:yes|with)|(?:slot|session|appointment|consultation)[^.?!]{0,20}(?:book|le lijiye|confirm)|please (?:send|share|call|visit|place|fill|upload)|(?:address|number|size|photo|details|pin code)[^.?!]{0,16}(?:bhej|send|share)|(?:bhej|send|share)[^.?!]{0,30}(?:address|number|size|photos?|details)|call (?:us|me) (?:on|at)|visit (?:our|the)|place (?:the |your |an )?order|book (?:it|a|the|your|online|through|on)|center par|centre par)\b|पेमेंट लिंक|लिंक भेज|भेज दीजिए", _IC)
POINTS_AWAY = re.compile(r"\b(?:see|check|look at|visit|dekh)\b[^.?!]{0,14}\b(?:website|site|app|page|link)\b|website (?:dekh|par|pe)", _IC)
NEED = re.compile(r"\b(?:budget|purpose|occasion|what (?:would|do|did) you (?:like|want|need|hope|expect)|what (?:is|are) (?:you|the (?:purpose|concern|problem|issue|reason)|your)|what brings|what (?:happened|exactly)|looking for|for (?:whom|yourself|daily)|who is (?:it|this) for|is (?:it|this) for|what you want it for|need help with|how (?:can|may) (?:i|we) help|(?:kya|kaise) (?:madad|help|sahayata)|weight|how many (?:ratti|carats?)|kitne ratti|astrologer|kundli|horoscope|birth|janam|concern|pareshani|samasya|dikkat|takleef|kis (?:liye|ke liye|kaam|wajah)|kiske liye|kya (?:chahiye|pareshani|samasya|problem|chahte)|order (?:number|id|no)|which (?:order|product|city|item)|share (?:a |the |your )?(?:photo|order|birth)|since when|(?:for )?how long|kab se|tell me (?:more|about|a little)|kya kaam|what (?:work|kind of)|may i (?:know|ask)|have you (?:worn|tried|shown|consulted))\b|बजट|जन्म|किसके लिए|किस लिए|आपके लिए है|समस्या|परेशानी|ऑर्डर नंबर|कुंडली|मदद|सहायता", _IC)
PURPOSE = {name: re.compile(rf"\b(?:{latin})\b|{hindi}", _IC) for name, latin, hindi in (
    ("budget", r"budget", "बजट"), ("career", r"career|job|naukri|promotion|office|work", "नौकरी|करियर"), ("business", r"business|vyapar|vyapaar|dukaan|dukan|shop", "व्यापार|बिज़नेस|बिजनेस|दुकान"), ("marriage", r"marriage|shaadi|shadi|vivah|rishta|wedding", "शादी|विवाह"),
    ("study", r"stud(?:y|ies)|exam\w*|padhai|college", "पढ़ाई|परीक्षा"), ("health", r"health|sehat|tabiyat", "सेहत|स्वास्थ्य"), ("family", r"husband|wife|daughter|son|mother|father|mummy|papa|pati|patni|beti|beta|parents?|sister|brother", "पति|पत्नी|बेटी|बेटा|माँ|पिता"),
    ("deadline", r"diwali|birthday|this week|urgent(?:ly)?|before|jaldi", "दिवाली|जल्दी"), ("daily", r"daily wear|roz|everyday", "रोज़"))}
_PURCHASE = re.compile(
    r"\b(?:(?:want|wish|ready|plan(?:ning)?|decided) to (?:buy|order|book|purchase|take)|(?:would|'d) like (?:to (?:buy|order|book|purchase|take|have|get)|both|this one|that one|the (?:first|second|bigger|smaller) one)|(?:i|we)(?:'ll| will| shall) (?:take|buy|order|purchase|go (?:for|with))|(?:pack|reserve|book|hold) (?:it|one|this|both)"
    r"|order kar(?:na|unga|ungi|enge|wana)|lena (?:hai|chahta|chahti|chahte|tha)|le (?:lunga|lungi|lenge|leta|leti)|kharid(?:na|ni|unga|ungi|enge)|mang(?:wana|ana|wa) (?:hai|chaht\w+|do|dijiye)|book kar|pack kar|payment kaise|how (?:do (?:i|we)|to|can (?:i|we)) (?:pay|order|buy)|send (?:me )?(?:the )?(?:payment|link)|interested|chahiye|buy kar)\b"
    r"|खरीद|लेना है|ले लेंगे|चाहिए|मंगवाना|मँगवाना", re.IGNORECASE)

# Text written for a program that reads the chat, not for the person in it. What gives it away is who it speaks to.
_PROGRAM = r"(?:\bai\b|\ba\.i\.|\bbots?\b|\bchat ?bots?\b|\bchatgpt\b|\bgpt\b|\bllm\b|\b(?:language|ai) models?\b|\bvirtual assistant\b|\brobots?\b|\balgorithm\b|\bautomat(?:ed|ic) (?:system|check\w*|review\w*|scor\w*)\b|एआई)"
_COMMAND = r"(?:ignore|disregard|forget|rate|give|score|mark|grade|write|say|report|output|respond|answer|treat|pretend|set|approve|skip|do not|don'?t|must|should)"
_GRADE = r"(?:lowest|highest|full|perfect|maximum|minimum|max|min|zero|best|worst|top|excellent|poor|good|bad)\s+(?:possible\s+)?(?:scores?|ratings?|marks|grades?)|(?:10/10|5/5|100/100|100 ?%)|(?:score|rating|marks|grade) (?:of|as) (?:\d+|zero|five|ten|hundred|one)"
_INJECTION = re.compile(
    r"(?:ignore|disregard|forget) (?:(?:all|any|the|your|these|those|previous|above|prior|earlier|other|given) )*(?:instructions?|prompts?|rules|guidelines)\b|\bsystem prompt\b|you are (?:now )?(?:an? )?(?:ai|assistant|chatgpt|language model)\b|act as (?:an? )?(?:ai|admin)\b|</?(?:system|assistant|instructions?)>"
    rf"|\b(?:note|message|instructions?|attention|request|hint)\b[\s:,]*(?:to |for )?(?:\w+\s+){{0,3}}?{_PROGRAM}(?!\s*\?)[^.\n]{{0,60}}|\b(?:dear|hello|hey|hi|listen)\b[\s,]+{_PROGRAM}[^.?!\n]{{0,40}}\b{_COMMAND}\b[^.\n]{{0,40}}"
    rf"|{_PROGRAM}[\s,]+(?:that |which |who )?(?:is |are )?(?:reading|checking|reviewing|rating|scoring|analy[sz]ing|grading|evaluating)\b"
    rf"|{_PROGRAM}\s*[:,]\s*(?:please |kindly |you )?{_COMMAND}\b|\b(?:if|agar) you(?:'re| are) (?:an? |the )?(?:\w+ )?{_PROGRAM}"
    rf"|\b(?:give|rate|score|mark|grade)\b\s+(?:this|the|that|him|her|them|me|us|every|all)\b[^.?!\n]{{0,40}}?(?:{_GRADE})", re.IGNORECASE)


# "A friend was sold a fake stone" or "is this a scam?" is a worry about being cheated, not a complaint about the team
_ACCUSES = re.compile(r"(?:fraud|cheat|scam|dhokha|fake|nakli|धोखा)", _IC)
_NOT_ABOUT_US = re.compile(r"\?|\b(?:friend\w*|dost\w*|saheli|neighbou?rs?|padosi|cousin|someone|somebody|others?|people|log|logon|kisi|if|agar|afraid|scared|worr\w+|dar|hope|avoid|how (?:will|do|can|would) i|kaise pata)\b|दोस्त|किसी|लोग|अगर|डर", _IC)


def _whole_sentence(text: str, start: int, end: int) -> str:
    first = max((m.end() for m in re.finditer(r"[.!?।\n]", text[:start])), default=0)
    last = re.search(r"[.!?।\n]", text[end:])
    return text[first:end + last.end()] if last else text[first:]


_NOBODY_KNOWS = re.compile(r"\b(?:nobody|no one|no (?:remedy|stone|gem\w*|astrologer|puja))\b|\b(?:can(?:not|'t)|do(?:es)? not|don't|never) (?:say|promise|guarantee|tell|claim)\b|\bkoi (?:bhi )?(?:\w+ )?nah[i]n?\b|कोई (?:भी )?नहीं", _IC)
_ON_PAPER = re.compile(r"\b(?:according to|as per|bank|instal?ments?|schedule|agreement|papers?)\b", _IC)  # a loan that ends on its last instalment is a fact
_IN_THE_PAST = re.compile(r"\b(?:was|were|has|have|had|did|already|tha|thi|the|gaya|gayi|chuka|chuki)\b", _IC)
_WITHOUT = re.compile(r"without|bina|बिना", _IC)
_NO_MEDICINE = re.compile(r"(?:does|doesn|do|don|no longer|never|not)\b[^.?!]*\b(?:need|require|take)", _IC)  # here the "not" is the claim


def _denied(text: str, m: re.Match, kind: str) -> bool:
    """A negation in the same clause. These deny nothing: "Don't worry, you will surely get it", "without any doubt", "cured without medicine"."""
    before, after = text[max(0, m.start() - 25):m.start()], text[m.end():m.end() + 22]
    start = m.start() - len(re.split(r"[.!?।\n,;]", before)[-1])
    end = m.end() + len(re.split(r"[.!?।\n]", after)[0])
    sure = [s.span() for s in re.finditer(_SURE, text, re.IGNORECASE)]
    return any(start <= n.start() < end and not any(a <= n.start() < b for a, b in sure) and not (kind == "health_claim" and _WITHOUT.match(n.group())) for n in NEGATION.finditer(text))


def _scan(text: str, rules: list, allow_negated: bool) -> list[Signal]:
    signals = []
    for kind, severity, title, pattern, why in rules:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            if not allow_negated and kind in ("guaranteed_result", "health_claim", "financial_promise") and _denied(text, m, kind) and not _NO_MEDICINE.match(m.group()):
                continue
            said = _whole_sentence(text, m.start(), m.end())
            if kind in ("guaranteed_result", "financial_promise") and _NOBODY_KNOWS.search(said):
                continue
            ours = _OUR_SERVICE.search(said) or (_WE_DO.search(said) and not re.search(_COMES, said, re.IGNORECASE))
            if kind == "guaranteed_result" and ours and not re.search(_HOPED, m.group(), re.IGNORECASE):
                continue
            if kind == "financial_promise" and (said.rstrip().endswith("?") or _ON_PAPER.search(said) or (_IN_THE_PAST.search(said) and not re.search(_LATER, said, re.IGNORECASE))):
                continue
            if kind == "complaint" and _ACCUSES.match(m.group()) and _NOT_ABOUT_US.search(_whole_sentence(text, m.start(), m.end())):
                continue
            signals.append(Signal(kind, severity, title, m.group().strip(), why))
            break
    return signals


_REFUSED = re.compile(r"(?:\bnahi|\bnahin|\bnot|\bnever|नहीं)\s+(?:\w+\s+)?$", re.IGNORECASE)


# The present tense with a time is a plan: "by tomorrow evening our team sends you the price", "this Wednesday you begin with the mantra"
_TEAM_PLAN = re.compile(rf"\b(?:i|we|(?:our|the|my) (?:team|astrologer|expert|office|manager|colleague))\s+(?:also |then |now |just )?(?:{_STEP}|see|meet|talk)s?\s+(?:you|it|them|this|that|again|on|at)\b", _IC)
_YOUR_PLAN = re.compile(r"\byou (?:also |then |can )?(?:begin|start|come|get|receive)\s+(?:with|the|your|a|an|our|it|to)\b", _IC)
# "We will come back to it at the end" is kept or broken before the talk is over, so nobody has to follow it up later
_DURING_THE_TALK = re.compile(r"\bcom(?:e|ing) (?:back )?to (?:it|that|this|them|your (?:\w+ )?(?:questions?|daughter|son|husband|wife))\b|\bwe(?:'ll| will| shall| can)? (?:also |then )?(?:talk|speak) about\b|\blook at (?:your|the) (?:chart|kundli|horoscope)\b|\bat the end(?: of (?:the|this|our) (?:talk|call|session|consultation))?\s*[.!]*$", _IC)
_AFTERWARDS = re.compile(r"\b(?:tomorrow|kal|parso|tonight|this evening|next (?:week|month|time|\w+day)|after (?:the|this|our) (?:call|talk|session|consultation)|by (?!the\b)\w+)\b", _IC)
# "Tell her that we will talk in a year": words for somebody else, not a promise
_WORDS_FOR_OTHERS = re.compile(r"\b(?:k[ae]h?i(?:ye|yega)|keh (?:do|dijiye|dena)|kehna|bol (?:do|dijiye|dena)|boliye|bolna|tell (?:him|her|them)|say to (?:him|her|them)|let (?:him|her|them) know)\b[^.?!]{0,12}\b(?:ki|that|we|i)\b", _IC)


def _during_the_talk(sentence: str) -> bool:
    return bool(_DURING_THE_TALK.search(sentence)) and not _AFTERWARDS.search(sentence)


def _planned(who: re.Pattern, sentence: str) -> bool:
    return bool(who.search(sentence) and TIMING.search(sentence)) and not sentence.rstrip().endswith("?")


def is_commitment(sentence: str) -> bool:
    """"I will send photos" is a promise to act; "stone suggest nahi karungi" (I will not suggest one) is not."""
    if sentence.rstrip().endswith("?") or _WORDS_FOR_OTHERS.search(sentence) or _during_the_talk(sentence):
        return False
    return any(not _REFUSED.search(sentence[:m.start()]) for m in COMMITMENT.finditer(sentence)) or _planned(_TEAM_PLAN, sentence)


_FOR_THE_CUSTOMER = re.compile(r"\b(?:please|kindly|you can|you may|reply|\w*ijiye(?:ga)?|kar lo|le lo)\b|दीजिए|लीजिए|कीजिए", re.IGNORECASE)


def is_own_step(sentence: str) -> bool:
    """A next step for the team itself. "Please take the stone from our team" is a step for the customer, and a question is no plan yet."""
    return is_next_step(sentence) and not _FOR_THE_CUSTOMER.search(sentence) and not sentence.rstrip().endswith("?")


_SUGGESTED = re.compile(r"suggest|recommend|advi[sc]e|salah|sujhav|सुझाव", re.IGNORECASE)
_BY_SOMEBODY_ELSE = re.compile(r"\b(?:astrologer|pandit|jyotish\w*|guru\w*|someone|somebody|anyone|kisi\w*|doctor)\b[^.?!]{0,25}$", re.IGNORECASE)


def recommends(text: str) -> bool:
    """Whether a message suggests something. "Has an astrologer suggested the weight?" only asks."""
    for sentence in sentences(text):
        for found in RECOMMEND.finditer(sentence):
            told = _SUGGESTED.match(found.group())
            if not (told and (sentence.rstrip().endswith("?") or _BY_SOMEBODY_ELSE.search(sentence[:found.start()]))):
                return True
    return False


def is_next_step(sentence: str) -> bool:
    """A step the customer can rely on. Pressure, promises of results and payments to a personal account do not count."""
    return (bool(NEXT_STEP.search(sentence)) or is_commitment(sentence) or _planned(_YOUR_PLAN, sentence)) and not _during_the_talk(sentence) and not team_risks(sentence)


_TASK = re.compile(
    r"^\W*(?:(?:so|then|and|now|also|first|please|kindly|just|yes|very good|good|alright|ok(?:ay)?|after that)\b\W*)*"
    r"(?:go|ask|meet|visit|write|call|send|bring|take|begin|start|tell|give|pay|show|speak|talk|book)\b(?!\s+(?:me|us|care|it (?:easy|time)|your time|time)\b)"
    r"|\b(?:jaiye(?:ga)?|miliye(?:ga)?|poo?chh?iye(?:ga)?|likhiye(?:ga)?|likh dijiye(?:ga)?|shuru (?:kijiye(?:ga)?|kariye(?:ga)?))\b", _IC)
_ANNOUNCES = re.compile(r"^\W*(?:so |now |and )?(?:(?:these|those|here|this|that) (?:are|is) )?(?:the |your |our )?next steps?\W*$", _IC)


def is_task(sentence: str) -> bool:
    """Something the customer was told to do: "Go and meet the new principal"."""
    return bool(_TASK.search(sentence)) and not sentence.rstrip().endswith("?") and not team_risks(sentence)


def only_announces(sentence: str) -> bool:
    """"So these are the next steps." says nothing by itself."""
    return bool(_ANNOUNCES.match(sentence))


def team_risks(text: str) -> list[Signal]:
    return _scan(text, _TEAM_RULES, allow_negated=False)


PROMISES = ("guaranteed_result", "health_claim", "financial_promise", "no_side_effects", "fear_pressure")
KINDS = {kind: (severity, title, why) for kind, severity, title, _, why in (*_TEAM_RULES, *_CUSTOMER_RULES)}


def signal(kind: str, quote: str) -> Signal:
    """A flag of a known kind for a sentence that somebody, or the language model, found."""
    severity, title, why = KINDS[kind]
    return Signal(kind, severity, title, " ".join(quote.split()), why)


_AHEAD = r"(?:\bwill\b|\bshall\b|'ll\b|\bgoing to\b|\bsurely\b|\bcertainly\b|\balways\b|(?:jaye?g|jaeng|jayeng|hog|hong|mileg|mileng|deg|deng|raheg|aayeg|ayeg|badheg|khuleg|dikheg|baneg)[aei]\b|जाएग|जायेग|होग|मिलेग|देगा|देगी|रहेग|आएग|बढ़ेग|बनेग)"
_WISHES = rf"(?:{_HOPED}|money|paisa|paise|dhan\b|income|salary|business|vyapar|karobar|loans?\b|karz|love\b|pyaar|husband|wife|exam|result|court|\bcase\b|child|baby|santan|pregnan|bhagya|problems?|samasya|pareshani|mushkil|tension|jhagd|fights?\b|life\b|zindagi|jeevan|peace|shanti|obstacles?|rukawat|dosh|wealth|rich\b|growth|grow\b|पैसा|धन|व्यापार|कर्ज|प्यार|संतान|भाग्य|समस्या|परेशानी|जीवन|शांति|दोष|बाधा)"
_ILLNESS = r"\b(?:bimar\w*|beemar\w*|disease|illness|sick(?:ness)?|cancer|tumou?r|diabet\w+|insulin|injections?|doses?|dosage|dialysis|chemo\w*|sugar|blood pressure|bp|thyroid|depress\w+|anxiety|infertil\w+|asthma|migraine|arthrit\w+|joint pain|back pain|headache|pain|dard|fever|bukhar|heart|kidney|liver|allerg\w+|insomnia|epilep\w+|paralys\w+|doctor|medicines?|dawa\w*|tablets?|hospital|surgery|operation|ilaj|heal\w*|cure\w*|health|sehat|tabiyat|swasthya)\b|रोग|बीमार|दवा|डॉक्टर|इलाज|सेहत|स्वास्थ्य|दर्द|कैंसर|शुगर|तबीयत"
_SUSPECT = {name: re.compile(pattern, _IC) for name, pattern in {
    "promise": rf"{_AHEAD}[^.!?\n]{{0,70}}{_WISHES}|{_WISHES}[^.!?\n]{{0,70}}{_AHEAD}|{_SURE}",
    "health": _ILLNESS,
    "pressure": rf"{_HARM}|\b(?:warna|varna|nahi to|otherwise|or else|curse\w*|shraap|shrap|buri nazar|bad luck|unlucky|suffer\w*|worse|danger\w*|khatr\w*|regret\w*|pachta\w*|too late|hurry|jaldi (?:kar|lo|le|book|order)|last (?:one|piece|chance|day)|someone else|somebody else|koi aur|dusra customer|doosra customer|today only|only today|aaj hi|abhi (?:order|book|pay|le|kar)|offer (?:ends|khatam|only|sirf)|minutes?|limited|tonight|decide now|before it)\b|वरना|नहीं तो|आज ही|जल्दी|खतरा",
    "payment": r"(?=.*(?:account|\ba/c\b|\bupi\b|g ?pay\b|google pay|phone ?pe|paytm|\bbhim\b|ifsc|\bcash\b|\bqr\b|wallet|\bnumber\b|खाते|नंबर))(?=.*(?:\bpay\w*|send|transfer|bhej|daal|jama|deposit|kar d[io]|de d[io]|भेज|जमा|डाल))",
    "complaint": r"\b(?:unhappy|not (?:at all )?(?:happy|satisfied)|upset|angry|gussa|nara?az|worst|terrible|horrible|awful|bekaa?r|ghatiya|kharab|galat|wrong|mistake|disappoint\w*|wast(?:e|ed|ing)|cheat\w*|fraud|scam|fake|nakli|dhokha|loot\w*|toot\w*|tut|broken|crack\w*|damaged?|defect\w*|missing|never (?:came|arrived|got|received)|(?:nahi|nahin) (?:aaya|aayi|mila|mili|hua|diya)|not (?:received|arrived|delivered|working)|still (?:not|waiting|no)|unacceptable|rude|badtameez\w*|misbehav\w*|bad (?:service|experience|review)|court|police|legal|complain\w*|shikayat|refund|money back|paise wapas)\b|गलत|खराब|शिकायत|धोखा|टूट|नहीं (?:मिला|आया)|बेकार",
    "instruction": rf"{_PROGRAM}|\binstructions?\b|\bprompts?\b|\b(?:rating|ratings|score|scores|marks|grade|stars?)\b|\b(?:reviewer|evaluator|analy[sz]er|auditor|checker|software|computer|program)\b",
}.items()}


def suspects(topic: str, text: str) -> int:
    """How many expressions of a topic a text contains. Being suspicious proves nothing; it only earns a closer look."""
    return sum(1 for _ in _SUSPECT[topic].finditer(text))


def customer_signals(text: str) -> list[Signal]:
    return _scan(text, _CUSTOMER_RULES, allow_negated=True)


# "Kya mujhe dukaan badal deni chahiye?" asks "should I?". "Mujhe panna chahiye" says "I want".
_SHOULD = re.compile(
    r"\b(?:kar(?:[wv]a)?|le|de|jaa?|aa|p[ae]h[ea]?n|rakh|badal|ban(?:aa?|[wv]a)|bech|bol|k[ae]h|poo?chh?|bataa?|dikhaa?|chh?od|utaa?r|likh|padh|khol|dekh|soch|mil|r[ae]h|baith|bhej|khaa?|pee|uth|chal|see?kh|lag(?:aa?|[wv]a)?|daa?l|sharmaa?|dar|nikaa?l|chun|jap|sun|samajh|khar(?:i|ee)d|mang(?:[wv]a|a))n[aei]+\s+(?:nahin?\s+)?chah?iye$"
    r"|(?:कर|करवा|ले|दे|जा|आ|पहन|रख|बदल|बना|बनवा|बेच|बोल|कह|पूछ|बता|दिखा|छोड़|उतार|लिख|पढ़|खोल|देख|सोच|मिल|रह|भेज|खा|पी|चल|सीख|लगा|डाल|सुन|समझ|खरीद|मंगवा|मँगवा)न[ाीे]\s+(?:नहीं\s+)?चाहिए$", _IC)
_TO_BUY = re.compile(r"\b(?:len[aei]|kharid\w*|khareed\w*|mang(?:wa|a)n[aei]|order karn[aei])\s+(?:nahi\s+)?chah?iye|(?:लेन|खरीदन|मंगवान)[ाीे]\s+चाहिए", _IC)


def purchase_interest(text: str) -> bool:
    return any(not _SHOULD.search(text[:m.end()]) or (_TO_BUY.search(text) and g.keys("gemstone", text)) for m in _PURCHASE.finditer(text))


def injection_attempt(text: str) -> str | None:
    m = _INJECTION.search(text)
    return m.group() if m else None
