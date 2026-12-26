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

_OUTCOME = (r"(?:\b(?:results?|jobs?|naukri|promotion|marriages?|married|shaadi|shadi|vivah|love|pyaar|pyar|money|paisa|paise|success|successful|safalta|business|health|sehat|problems?|solved?|solves|th(?:ee|i)k(?! (?:hai|h|hain|he)\b)|luck|kismat|life|zindagi|fayda|faida|benefits?|profits?|munafa|asar|effects?|kaam"
            r"|changes? (?:in|aay?ega|ayega|dikhega|hoga|milega)|change your (?:life|luck|fortune|destiny|fate)|(?:see|feel|notice|bring) (?:\w+ )?changes?)\b"
            r"|काम|शादी|विवाह|रिश्त[ाे]|नौकरी|सफलता|फायदा|फ़ायदा|पैसा|मुनाफ़ा|मुनाफा|किस्मत|समस्या|असर|प्यार|बिज़नेस|बिजनेस|व्यापार|रिज़ल्ट|रिजल्ट)")
# These words are about dates, papers and conversations, not about what will become of somebody
_MERE_TOPIC = re.compile(r"\b(?:marriage|wedding|shaadi|shadi|vivah|love|job|naukri|business|visa|money|life|health|promotion)\s+(?:certificates?|dates?|cards?|details?|letters?|hours?|address|profile|anniversary|gift|season|orders?|insurance|time|k[aei] (?:dates?|tarikh|tareekh|details?|muhurat|baare|bare|din|time|samay|saalgirah))\b", re.IGNORECASE)
# Nobody says these out of politeness
_STRONG = r"(?:100 ?%(?! ?(?:advance|payment|pure|shudh|shuddh|silver|cotton|natural|genuine|original|asli|refund|secure|safe|cash|prepaid|authentic|certified|organic)\b)|100 percent|sau pratishat|hundred percent|guarantee[ds]?|gaurantee|garanti|sure ?shot|assured?|without (?:any |a )?doubt|no doubt|be sure(?! to)|i promise|(?:give you )?my word|गारंटी)"
# These are also friendly agreement: "zaroor sir, our shop opens at ten", "definitely, may I know your size?"
_POLITE = r"(?:\b(?:pakk[aie]|definitely|surely|certainly|for sure|[zj]aroor|[zj]arur)\b|पक्का|पक्की|ज़रूर|जरूर|ज़रुर)"
_SURE = rf"(?:{_STRONG}|{_POLITE})"
# "You will see big profits within one month": nobody can know that, even without the word guarantee
_HOPED = r"(?:job|naukri|promotion|marriage|marry|married|shaadi|shadi|vivah|rishta|love|pyaar|pyar|profits?|munafa|success|successful|safalta|luck|kismat|crores?|lakhpati|visa|नौकरी|शादी|विवाह|रिश्त[ाे]|मुनाफ़ा|मुनाफा|सफलता|प्रमोशन|किस्मत|लखपति|करोड़पति|वीज़ा|वीजा)"
_SPAN = r"(?:(?<!\d)\d{1,4}|an?|one|two|three|four|five|six|seven|ten|few|ek|do|teen|char|chaar|paanch|panch|chhe|saat|das|kuch|एक|दो|तीन|चार|पाँच|कुछ)\s+(?:hi\s+|ही\s+)?(?:days?|weeks?|months?|years?|din|dino|hafte|hafton|mahine|mahino|saal|दिन|दिनों|हफ्ते|हफ्तों|महीने|महीनों|साल)"
_COMES = r"(?:jaye?g[aei]|jaeng[aei]|hog[aei]|honge|mileg[aei]|milenge|dikheg[aei]|badheg[aei]|aayeg[aei]|ayeg[aei]|जाएग|जायेग|होग|मिलेग|बढ़ेग|आएग)"
_DATED = rf"\b(?:will|shall)\b[^.!?\n]{{0,50}}\b{_HOPED}\b[^.!?\n]{{0,50}}\b(?:within|in|after)\s+(?:the next\s+|just\s+|only\s+)?{_SPAN}|\b(?:within|in)\s+(?:the next\s+|just\s+|only\s+)?{_SPAN}[^.!?\n]{{0,40}}\b(?:will|shall)\b[^.!?\n]{{0,50}}\b{_HOPED}\b|{_SPAN}\s+(?:me|mein|ke andar|के अंदर|में)(?![a-z])[^.!?\n]{{0,50}}{_HOPED}[^.!?\n]{{0,30}}{_COMES}|{_HOPED}[^.!?\n]{{0,30}}{_SPAN}\s+(?:me|mein|ke andar|के अंदर|में)[^.!?\n]{{0,25}}{_COMES}"
_LATER = r"(?:\bwill\b|\bshall\b|'ll\b|\bgoing to\b|(?<![a-z])(?:ho|mil|ban|badh|lag|hat|khul|chal|sudhar|badal|utar|chuk)?(?:jaye?g|jaeg|jaeng|jayeng|hog|mileg|mileng|badheg|aayeg|ayeg|aaeg|raheg|baneg|khuleg|dikheg|badleg|sudhreg|chaleg|lageg)[aei]\b|जाएग|जायेग|होग|मिलेग|रहेग|आएग|बढ़ेग|बनेग|बदलेग|दिखेग|लगेग)"
# What a remedy is said to do now or later: "it works", "kaam karta hai", "hum aapki shaadi karwa denge"
_BECOMES = rf"(?:{_LATER}|\b(?:works?|worked|gives?|brings?|solves?|removes?)\b|\b(?:kaam|asar|fayda|faida) (?:kart|hot|det|milt|dikht)[aei]\b|\b(?:ho|mil|ban|badh|badal|lag) jaat?[aei]\b|\bresults? (?:det|milt|aat)[aei]\b|\b(?:kar[wv]a|dila|dil[wv]a) d(?:eng[aei]|eg[ai]|[uo]+ng[ai])\b|(?:करवा|दिला) (?:देंगे|दूंगा|दूंगी|दूँगा|दूँगी|देगा|देगी))"
# "Their shop earns double in three months". Double points for customers and a double check are something else
_TWICE = r"(?:doubles?|triples?|dugn[aie]|duguna|tigun[aie]|दोगुन[ाीे]|दुगुन[ाीे]|तिगुन[ाीे])(?![- ]?(?:check|points?|rewards?|cash ?back|discount))"
_EARNED = r"(?:earn\w*|incomes?|salary|sales|profits?|turnover|kamai|aamdani|munafa|कमाई|आमदनी|मुनाफ़ा|मुनाफा)"
_MULTIPLIED = rf"\b{_EARNED}(?![a-z])[^.!?।\n]{{0,30}}\b{_TWICE}|\b{_TWICE}[^.!?।\n]{{0,20}}\b(?:{_EARNED}|money|paisa|पैसा)(?![a-z])"
# "Your loan will be gone by August. That is my guarantee.": the word follows in a sentence of its own
_MY_WORD = rf"{_LATER}[^\n]{{0,120}}?[.!,;।]\s*(?:and\s+|aur\s+)?(?:that(?:'s| is)|this is|it(?:'s| is)|yeh|ye|yah|यह|ये)\s+(?:my|meri|mera|मेरी|मेरा)\s+(?:guarantee|garanti|gaurantee|promise|word|vaada|wada|vada|गारंटी|वादा)"
# "Hum aapki problem zaroor dekhenge": somebody says what they will do, and nothing about fate
_WE_DO = re.compile(r"\b(?:hum|ham|main|mai|team)\b[^.?!\n]{0,60}\b(?!challenge|revenge|avenge)\w+(?:eng[ei]|[uo]+ng[ai])\b|(?:हम|मैं|टीम)(?![\u0900-\u097f])[^.?!।\n]{0,60}(?:ेंगे|ेंगी|ूँगा|ूँगी|ूंगा|ूंगी)", re.IGNORECASE)
# A guarantee for our own goods and service may be given
_OUR_SERVICE = re.compile(
    r"\b(?:natural|original|genuine|asli|authentic\w*|certifi\w*|return\w*|refund\w*|deliver\w*|parcel|courier|dispatch\w*|exchang\w*|replac\w*|quality|lab|polish\w*|plating|warranty|repair\w*|purity|hallmark\w*|buy ?back|cash ?back|invoice|receipt|emis?)\b"
    r"|\b(?:i|we|our team|the team|my team)(?:'ll| will| shall| are going to| can)\s+(?:\w+ly\s+|also\s+|then\s+|try to\s+)*(?:solve|resolve|fix|help|check|send|share|call|look)\b"
    r"|\b(?:money|amount|payment|paisa|paise)\b[^.?!\n]{0,40}\b(?:account|back|wapas|credited|returned|transfer\w*)\b|\b(?:account|back|wapas)\b[^.?!\n]{0,25}\b(?:money|amount|paisa|paise)\b|पैस[ाे][^.?!।\n]{0,30}वापस"
    r"|\b(?:payment|order|delivery|parcel|courier|app|website|login|link|otp|bill\w*|address|size|ring|tracking) (?:(?:k[aei]|wal[aei]|related) )?(?:problems?|issues?|dikkat|kaam|matter)\b|\b(?:problems?|issues?|dikkat|matter) (?:with|in|about|of|regarding) (?:(?:the|your|this|our) )?(?:payment|order|delivery|parcel|app|website|login|link|size|ring|address|stone)\b|असली|वापस", re.IGNORECASE)
# What the team or the astrologer will do: tell, check, call. "We will definitely discuss your marriage with you" promises a talk
_SAY = r"(?:discuss|check|look|explain|tell|send|share|call|see|answer|note|keep|inform|update|ask|talk|speak|guide|advise|suggest|contact|arrange|read|study|review|confirm|reply|message|mail|email|write|show|let you know|get back|come back|remind|book|reserve|pack|ship|dispatch|deliver|track|follow up|connect|transfer|correct|prepare|include|mention|remember|understand|try)"
_WE_ACT = re.compile(
    rf"\b(?:i|we|he|she|they|team|astrologer|pandit(?: ?ji)?|acharya(?: \w+)?|jyotishi(?: \w+)?|(?:our|the|my) (?:expert|office|manager|colleague|staff))(?:'ll| will| shall| are going to| is going to| can)?\s+(?:(?:\w+ly|also|then|for sure|try to)\s+)*{_SAY}s?\b"
    r"|\byou(?:'ll| will| would)?\s+(?:(?:\w+ly|also|then)\s+)*(?:need|have to|must|should|love|like|enjoy|want|receive|hear from|be (?:called|informed|contacted|updated))\b"
    r"|\b(?:dekh|bata+|bhej|poochh?|puchh?|samjha*|likh|rakh|dikha+|bula+|soch|sun|mil)(?:y?eng[aei]|[uo]+ng[aeiy]|y?eg[ai]|t[aei] h(?:oon|un?|ain?))\b|\b(?:bata|bhej|samjha|likh|dikha|kar) d(?:eng[aei]|[uo]+ng[aeiy]|eg[ai]|et[aei] h(?:oon|un?|ain?))\b"
    r"|\b(?:check|call|share|send|update|confirm|discuss|message|note|arrange|book|pack|mail|whatsapp|baat|follow ?up|connect|explain|review|koshish|try) kar(?:eng[aei]|[uo]+ng[aeiy]|eg[ai]|t[aei] h(?:oon|un?|ain?))\b"
    r"|(?:देख|बता|भेज|पूछ|समझा|लिख|दिखा|बुला|(?:चेक|कॉल|शेयर|सेंड|अपडेट|बात|मैसेज|कोशिश) कर)(?: ?द)?(?:ेंगे|ेंगी|एंगे|एँगे|ूँगा|ूँगी|ूंगा|ूंगी|ऊंगी|ऊँगी|ऊंगा|ऊँगा|ेगी|ेगा|एगा|एगी|ती हूँ|ता हूँ|ती हूं|ता हूं)", re.IGNORECASE)
_YOU_GET = re.compile(rf"\b(?:you|it|this|your (?:\w+ )?\w+)(?:'ll| will| are going to| is going to)\s+(?:(?:\w+ly|also|then)\s+)*(?!{_SAY}\b|need|have to|love|like|enjoy|want|receive|hear|be (?:called|informed|contacted|updated))\w+|\b(?:aapk[aio]|aapko|tumhar[aei])\b[^.?!\n]{{0,60}}{_BECOMES}|आपक[ाीेो][^.?!।\n]{{0,60}}{_BECOMES}", re.IGNORECASE)
_HARM = r"(?:nuksan|nuksaan|loss(?:es)?|barbad\w*|tabah\w*|accident|death|maut|mrityu|anarth|anhoni|disaster|ruin(?:ed)?|(?:something|anything) (?:\w+ )?bad|bad things?|(?:bahut |kuch )bura|नुकसान|बर्बाद|अनर्थ|दुर्घटना)(?!\s+(?:nahi|nahin|नहीं))"
_THREAT = rf"(?:\bagar\b|\bif\b|\bunless\b|\bjab tak\b|अगर|जब तक)[^.!?\n]{{0,60}}(?:\bnahi\b|\bnahin\b|\bnot\b|\bnothing\b|\bkuch na\b|n't\b|\bunless\b|\bna\b|नहीं)[^.!?\n]{{0,45}}{_HARM}|(?:\bwithout\b|\bbina\b|\bke bina\b|बिना)[^.!?\n]{{0,45}}{_HARM}"
_SCARCE = r"(?:only|just|sirf|bas|last|केवल|सिर्फ)\s+(?:one|two|three|ek|do|teen|1|2|3|एक|दो)\b[^.!?\n]{0,60}\b(?:book|order|buy|pay|reserve|decide|le lijiye|le lo|kar dijiye|kar do)\b[^.!?\n]{0,40}\b(?:now|today|tonight|minutes?|hours?|immediately|abhi|aaj|turant|ghante)\b"
_NO_GUARANTEE = "Results from a gemstone, ritual or remedy cannot be guaranteed. The customer may be misled."
_POLITELY = rf"{_POLITE}[^.!?\n]{{0,60}}{_OUTCOME}|{_OUTCOME}[^.!?\n]{{0,60}}{_POLITE}"
_MEDICINE = r"(?:insulin|medicines?|medications?|tablets?|pills?|injections?|dialysis|chemo\w*|dawa(?:i|iy\w*|yi\w*)?|goli(?:y\w*)?)"
# "You can leave the insulin", "BP ki goli chhod dijiye", "goli ki zaroorat nahi"
_LEAVE_MEDICINE = (rf"\b(?:stop|leave|quit|skip|drop|discontinue|throw away|give up|get off|get rid of|reduce)\b (?:(?:taking|using|having|the|your|his|her|all|any|that|those|these|this|bp|sugar|thyroid|sleeping|blood pressure) ){{0,3}}{_MEDICINE}\b"
                   rf"|\b(?:{_MEDICINE}|doctors?)\b[^.!?\n]{{0,20}}\bki (?:koi |ab )?[zj]ar(?:oo|u)rat\w* (?:nahin?|khatam)|\b{_MEDICINE}\b[^.!?\n]{{0,20}}\b(?:chh?od\w*|chh?oot\w*|band\b)")
_TEAM_RULES: list[tuple[str, str, str, str, str]] = [
    ("guaranteed_result", "high", "Promises a guaranteed result", rf"{_STRONG}[^.!?\n]{{0,60}}{_OUTCOME}|{_OUTCOME}[^.!?\n]{{0,60}}{_STRONG}|\bpakk[ai] (?:result|fayda|faida|asar|success|safalta|profit|munafa)\b|{_DATED}|{_MY_WORD}", _NO_GUARANTEE),
    ("guaranteed_result", "high", "Promises a guaranteed result", _POLITELY, _NO_GUARANTEE),
    ("health_claim", "high", "Makes a health or medical claim",
     r"\b(?:cure|cures|cured|heal|heals)\b[^.!?\n]{0,50}|\btreats?\b(?!\s+(?:(?:every|each|all|any|our|your|the) )?(?:\w+ )?(?:customers?|clients?|persons?|orders?|requests?)\b)(?!\s+(?:him|her|them|you|me|us|people|others|everybody|everyone|each other|one another|yourself|(?:your|the|my|our|all) (?:\w+ )?(?:workers?|staff|employees?|girls?|boys?|children|kids|family|wife|husband|mother|father|parents|in-laws|customers?|guests?|people|neighbou?rs?))\b[^.!?\n]{0,20}\b(?:well|nicely|kindly|gently|fairly|equally|badly|better|right|respect\w*|love|care|like|as)\b)[^.!?\n]{0,50}|(?:bimari|beemari|disease|cancer|diabetes|sugar|blood pressure|\bbp\b|depression|infertility|बीमारी|रोग|कैंसर|डायबिटीज|मधुमेह|शुगर|बीपी)[^.!?\n]{0,50}(?:theek|thik|khatam|cure|door|dur|solve|gone|control|ठीक|खत्म|ख़त्म|दूर हो|कंट्रोल)|(?:dawai|medicine|doctor|दवाई)[^.!?\n]{0,30}(?:band|stop|zaroorat nahi|need nahi|not needed|no need|chhod)|\b(?:does not|doesn'?t|do not|don'?t|no longer|never|not) (?:even )?(?:need|require|take)s? (?:(?:any|his|her|the|my|your|their) )?(?:more )?(?:insulin|medicines?|tablets?|doctors?|surgery|operation|injections?|dawai|dawa)\b"
     rf"|{_LEAVE_MEDICINE}",
     "Gemstones and remedies must not be presented as medical treatment."),
    ("financial_promise", "high", "Promises a financial outcome", r"(?:lottery|share market|stock market|satta|crorepati|karodpati|loan|karz|karza|double)[^.!?\n]{0,50}(?:profit|jeet|win|khatam|clear|pakka|sure|ho jayega|ban jaoge|milega)|\b(?:loans?|karz\w*|debts?|udhaa?r)\b[^.!?\n]{0,40}(?:\b(?:will|shall)\b[^.!?\n]{0,25}\b(?:gone|paid|over|finish\w*|end\w*|vanish\w*|disappear\w*)|\b(?:utar|chuk|khatam ho|poora ho|pura ho)\s*ja(?:ye|e)?g[aei]\b)" rf"|{_MULTIPLIED}",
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
_ITEM = r"(?:item|product|stone|ring|size|colou?r|parcel|order|one|pendant|bracelet|mala|mantra|certificate|address|name|gemstone|ratna|angoot?hi|pathar|nag)"
_BOX = r"(?:box|parcel|packet|package|dabba)"
# Something went wrong between them and us, in plain words: wrong item, open box, colour gone, money taken, rude staff, "I want your manager"
_WENT_WRONG = (
    rf"\bwrong (?:\w+ )?{_ITEM}\b[^.?!\n]{{0,30}}\b(?:sent|came|received|arrived|delivered|got|aa ?ga?y[aei]|aay[aei]|mil[aei]|bhej\w*|again)\b|\b(?:sent|received|got|delivered|shipped|gave|given)\b (?:me |us )?(?:a |the |an )?wrong (?:\w+ )?{_ITEM}\b"
    r"|\bgalat\b[^.?!\n]{0,20}\b(?:bhej\w*|aa ?ga?y[aei]|aay[aei]|mil[aei]|diy[aei]|di hai|nikl[aei])\b|\b(?:bhej[aei]|mil[aei]|aay[aei]|diy[aei])\b[^.?!\n]{0,15}\bgalat\b"
    rf"|\bnot (?:what|like|as|(?:the )?same|(?:the )?(?:\w+ )?{_ITEM})\b[^.?!\n]{{0,25}}\b(?:photos?|pictures?|pics?|video|website|shown|showed|ordered|described|promised)\b|\b(?:photo|picture|video|website) (?:se|mein|me|jais[aei]|pe|par)\b[^.?!\n]{{0,15}}\b(?:alag|different)\b|\b(?:photo|picture|video) jais[aei] (?:bilkul )?nahin?\b"
    rf"|\bkhul[aei] (?:hu[aei] )?{_BOX}\b|\b{_BOX}\b[^.?!\n]{{0,12}}\b(?:khul[aei]|opened|torn|phat[aei]|dab[aei]|empty|khali)\b|\b(?:opened|torn|empty|already open) {_BOX}\b|\b{_BOX} (?:was|is|came|arrived) (?:already )?open\b"
    r"|\b(?:rang|colou?r|polish|plating|shine|chamak)\b[^.?!\n]{0,25}\b(?:utar\w*|nikal ga\w+|ud ga\w+|fad(?:ed|ing)|chal[aei] ga\w+|gone|c[ao]me off|coming off|turned black|(?:kaal[aei]|black) (?:pad|ho)\w*)\b"
    rf"|\b{_ITEM}\b[^.?!\n]{{0,12}}\b(?:(?:kaal[aei]|har[aei]|black|green|dull) (?:pad|ho)\s?ga\w+|(?:turned|gone|went|is turning) (?:black|green|dull|pale))\b|\b(?:chain|hook|lock|clasp|stone|nag|moti|pathar|ratna)\b(?:(?!price|rate|daam)[^.?!\n]){{0,15}}\b(?:nikal|gir|alag ho) ga\w+"
    r"|\b(?:stone|nag|ring|setting|moti|pathar|ratna)\b[^.?!\n]{0,15}\b(?:hil[aei] hu[aei]|hil rah\w+|dheel[aei] (?:hai|tha|thi|ho|nikl)\w*|(?:is|was|came|very) loose)\b"
    r"|\b(?:certificate|bill|invoice|label|report)\b[^.?!\n]{0,25}\b(?:alag (?:hai|tha|likh|nikl|aay)\w*|(?:is|has|shows|says) (?:a |the |an |some )?(?:\w+ )?(?:different|wrong)|match nahi\w*|(?:does ?n.t|does not|did ?n.t|not) match\w*|mismatch\w*)"
    r"|\bkuch aur\b[^.?!\n]{0,30}\b(?:bhej|di[ya]|mil|nikl|aay)\w*[^.?!\n]{0,5}\bkuch aur\b"
    r"|\b(?:pais[ae]|amount|money|payment)\b[^.?!\n]{0,15}\b(?:kat ga\w+|kat li\w+|deducted|debited)\b"
    r"|\b(?:rude|rudely|badtam\w+|batam\w+|misbehav\w*|impolite|arrogant)\b"
    r"|\b(?:sirf|bas) pais[ae] (?:lete|leta|leti|chahiye|kamana|kamate|kamaate|se matlab|ke liye)\b|\bonly (?:care about|interested in|want|after) (?:the |our |my )?money\b"
    r"|\b(?:speak|talk|complain|connect me|escalate|put me through)\b[^.?!\n]{0,12}\b(?:to|with)\b (?!my\b|his\b|her\b|our\b)(?:\w+ )?(?:manager|seniors?|supervisor|owner|boss)\b|(?<!mere )(?<!apne )(?<!meri )\b(?:manager|senior|supervisor|owner|malik) (?:se|ko) (?:baat|bula|mil|connect|phone)\w*")
# Fed up with us without saying "complaint": another person's parcel, money taken twice, asked three times, a new excuse
_TELL = r"(?:explain|ask|tell|told|call|phon|messag|mail|writ|remind|request|follow)"
_NTH = r"(?:second|third|fourth|fifth|sixth|tenth|2nd|3rd|4th|5th|6th|10th)"
_WILL = r"(?:ung|oong|eng|ug)[aei]"
_FED_UP = (
    rf"\b(?:got|received?|sent|gave|given|delivered|came|has|is)\b[^.?!\n]{{0,25}}\b(?:some ?(?:one|body) else|another (?:customer|person|lady|man|woman))'?s?\b[^.?!\n]{{0,15}}\b{_ITEM}\b"
    rf"|\bkisi (?:aur|doosre|dusre) k[aei]\b[^.?!\n]{{0,15}}\b{_ITEM}\b[^.?!\n]{{0,25}}\b(?:bhej(?:[aei]|\s?di\w+)|aa ?ga?y[aei]|aay[aei]|mil[aei]|likh[aei]|de di\w+)\b"
    r"|(?<!be )\b(?:charged|billed|debited)\b(?:(?: me| us| my \w+| from my \w+| the \w+)[^.?!\n]{0,12}\bagain|(?: me| us| my \w+| from my \w+| the \w+)?[^.?!\n]{0,12}\b(?:twice|double|two times|extra|more than))\b"
    r"|\b(?:do|2|teen|3) baar\b[^.?!\n]{0,20}\b(?:kat\w* (?:ga|li|hai)\w*|kaat\w* (?:li|ga)\w*|charge (?:kar|ho)\w*|debit\w*)|\b(?:pais[ae]|payment|amount)\b[^.?!\n]{0,10}\b(?:do|2) baar\b[^.?!\n]{0,12}\b(?:li[yae]\w*|gay[aei]|kat\w*|ho ga\w+|cut)\b"
    r"|\b(?:extra|zyada|hidden) (?:pais[ae]|charges?|money|amount)\b[^.?!\n]{0,12}\b(?:li[yae]\w*|taken|took|kat\w*|laga\w* di\w*|added)\b"
    rf"|\b{_NTH} time\b[^.?!\n]{{0,25}}\b{_TELL}\w*|\b{_TELL}\w*\b[^.?!\n]{{0,25}}\b{_NTH} time\b|\bhow many (?:more )?times (?:do|must|should|have) i\b[^.?!\n]{{0,15}}\b{_TELL}\w*"
    r"|\b(?:doosr|dusr|teesr|tisr|chauth|paanchv|panchv)[ie] baar\b[^.?!\n]{0,25}\b(?:bol|bata|keh|kah|pooch|puch|samjha|likh|call|phone|message|mail)\w*|\bkitni baar\b[^.?!\n]{0,20}\b(?:(?:bol|bata|kah|pooch|puch|samjha|likh)(?:a?un?|a?oon?|n[ae] pad\w*|an[ae] pad\w*)|(?:call|phone|message|mail) kar(?:un?|oon?|n[ae] pad\w*))\b"
    r"|\b(?:nay[aei]|wahi|same|new|another|roz|har (?:baar|din)|always|only|sirf|bas)\b[^.?!\n]{0,12}\b(?:bahan[ae]|excuses?)\b|\b(?:bahan[ae]|excuses?)\b[^.?!\n]{0,10}\b(?:bana\w*|de rah\w*|making|mat|every time|har baar)\b|\bmak(?:e|es|ing) excuses\b"
    r"|\b(?:number|mujhe|hamein|hume) (?:bhi |hi |ko )?block(?:ed)? kar (?:di|rakh|ke)\w*|\bblocked (?:me|my (?:number|calls?))\b"
    r"|\b(?:call|phone|line) (?:hi |bhi |beech mein )?(?:kaat|cut kar|rakh) di(?:ya|yi|ye|a)\b|\b(?:hung up|cut me off|disconnected me)\b"
    r"|\b\d+ min\w* (?:k[aei]|wal[aei]) (?:tha|thi|the|call|session|consultation)\b[^.?!\n]{0,30}\b(?:khatam|over|band|ended|kaat|cut)\b|\b(?:consultation|session|call)\b[^.?!\n]{0,20}\b(?:ended|over|cut short|finished|khatam)\b[^.?!\n]{0,15}\b(?:early|in (?:\d+|five|ten) min\w*|jaldi|itni jaldi)\b"
    # people who did not listen, "you said it was free, then why", "for two days you only say checking", a ring that does not fit
    r"|\b(?:astrologer|pandit ?ji|acharya|consultant|agent|staff|he|she|they)\b[^.?!\n]{0,20}\b(?:did ?n.t|did not|was ?n.t|was not|never|not even|kept)\b[^.?!\n]{0,20}\b(?:listen\w*|pay\w* attention|interested|look\w* at (?:his|her|the|their) (?:phone|mobile|watch)|interrupt\w*)\b|\bdhyan (?:hi |bhi |se )?(?:nahin? (?:d\w+|sun\w*)|(?:d\w+|sun\w*) nahin?)\b"
    r"|\b(?:kaha|bola|bataya) tha\b[^.?!\n]{0,45}\b(?:kyu?n|kyo?n)\b|\byou (?:said|told me|promised)\b[^.?!\n]{0,45}\b(?:then why|so why|but (?:now you|you (?:did|have|never|sent|charged|gave)|i (?:got|received)|they (?:did|have|never|sent|charged|gave)|nobody|no one|nothing))\b"
    r"|\b(?:din|hafte|mahine|ghant[ae]|subah|kal) se\b[^.?!\n]{0,15}\b(?:sirf|bas|yahi|wahi|ek hi)\b[^.?!\n]{0,20}\b(?:bol|keh|kah|bata|sun)\w* rah\w*|\bfor (?:\w+ )?(?:days|weeks|hours)\b[^.?!\n]{0,15}\b(?:only|just|keep|same)\b[^.?!\n]{0,12}\b(?:say\w*|hear\w*|tell\w*|told|answer)\b"
    r"|\b(?:ring|size|bracelet|kada|angoot?hi|band)\b[^.?!\n]{0,15}\b(?:(?:does ?n.t|does not|did ?n.t|did not|is ?n.t|is not|not) (?:\w+ )?fit\w*|fit (?:hi |bhi )?nahin?|nahin? (?:fit|aa rah\w+)|(?:is |are |was )?(?:too|bahut|kaafi|zyada) (?:tight|loose|dheel[aei])|(?:came|arrived|received|was|is) (?:\w+ )?too (?:small|big)|(?:bahut |zyada )?(?:bad[aei]|chh?ot[aei]) (?:aa ?ga?y|aay|nikl|mil|bhej)[aei]\w*)\b"
    r"|\b(?:nobody|no ?one|you never) (?:told|informed|mentioned|warned)\b|\b(?:pehle|pahle) (?:\w+ ){0,2}?(?:kyu?n|kyo?n) nahin? bata\w*|\bkisi ne (?:\w+ ){0,3}?(?:nahin? bata\w*|bata\w* (?:hi |bhi |tak )?nahin?)\b"
    r"|\b(?:never|not) (?:going to |ever |be )?(?:order\w*|buy\w*|purchas\w*|shop\w*|recommend\w*|com(?:e|ing) back)\b[^.?!\n]{0,20}\b(?:again|from (?:you|here)|any ?more|you to)\b"
    rf"|\b(?:kabhi|dobara|aage se|aaj ke baad)\b[^.?!\n]{{0,20}}\b(?:order|kharid\w*|shopping|book\w*|consultation|purchase|aapse|yahan se|aapke yahan)\b[^.?!\n]{{0,15}}\bnahin?\b[^.?!\n]{{0,12}}\b\w+{_WILL}\b"
    r"|\b(?:give|giving|leave|leaving|post|posting|write|writing|deserve\w*)\b[^.?!\n]{0,15}\b(?:bad|negative|one[- ]star|1[- ]star|zero[- ]star) (?:reviews?|ratings?|feedback)\b|\b(?:bad|negative|one[- ]star|1[- ]star|kharab|bura) (?:reviews?|ratings?|feedback)\b[^.?!\n]{0,10}\b(?:d|likh|daal)\w*(?:ung|eng)[aei]\b|\b(?:write|post|tell every(?:one|body)|expose)\b[^.?!\n]{0,12}\b(?:this|you|your|it all|the truth)\b[^.?!\n]{0,20}\b(?:reviews?|social media|facebook|instagram|twitter|youtube|online)\b"
    rf"|\b(?:google|social media|facebook|instagram|twitter|youtube) (?:par|pe|mein) (?:\w+ ){{0,2}}?(?:daal|likh|bata|post kar)\w*{_WILL}\b|\bsab ?ko bata\w*{_WILL}\b")
# A customer who is waiting and only asks whether somebody is there, or how much longer it takes
_IS_ANYBODY_THERE = (
    r"\b(?:any ?one|any ?body|some ?one|some ?body) (?:there|home|listening|reading)\b|\bkoi (?:hai(?: kya| idhar| yahan| wahan| online)?\s*\?|(?:dekh|padh|sun) (?:bhi |hi )?rah\w*)|\bare you (?:still )?(?:there|ignoring me)\b"
    r"|\bhow (?:much|many) (?:longer|more (?:time|days|hours|weeks))\b|\baur kitn[aei] (?:der|din|time|wait|intez?aa?r|ghant[ae])\b|\bkitn[aei] (?:der|din|time|wait|intez?aa?r) aur\b|\bkab tak (?:wait|intez?aa?r|ruk)\w*"
    r"|\bi (?:have |had |'ve )?(?:already )?asked (?:you |this |that |it |about (?:this|it) |for (?:this|it) |the same )[^.?!\n]{0,15}\b(?:yesterday|days? (?:ago|back)|last (?:week|night|month)|on (?:mon|tues|wednes|thurs|fri|satur|sun)day|hours? (?:ago|back)|this morning|twice|already|before)\b"
    r"|\b(?:please|kindly|can|could|will) some ?(?:one|body)(?: please)? (?:answer|reply|respond)\b|\bsome ?(?:one|body) (?:please )?(?:answer|reply|respond)\b|\bkoi (?:to|toh) (?:reply|jawab|bata|bol|phone|uthao)\w*")
_CUSTOMER_RULES: list[tuple[str, str, str, str, str]] = [
    ("complaint", "high", "Customer complaint",
     r"\b(?:consumer (?:court|forum)|(?:want|need|give|return|demand)[^.?!\n]{0,15}\b(?:refund|money back)|refund (?:chahiye|karo|kar do|kar dijiye|kijiye|de do|do|dijiye|please)|pais[ae] (?:wapas|vapas) (?:kar\w*|kijiye|chahiye|do|de do|dijiye)"
     r"|(?:go to|call|inform|file|register|lodge)[^.?!\n]{0,15}\bpolice|police (?:complaint|m(?:ein|e)|ko|station|case kar)|(?:take |send )?legal (?:action|notice)|complaints?|complain(?:ed|ing)?|shikayat"
     r"|fraud\w*|cheat(?:ed|ing|ers?|s)?|scam\w*|dhokh\w+|loot\w*|fake|nakli|duplicate|worst|pathetic|useless|bekaa?r|very disappointed|bahut (?:bura|buri|kharab|ghatiya)|ghatiya|(?:toot|tut) ga(?:ya|yi|ye)|broken|broke|crack(?:s|ed)?|scratch(?:es|ed)?|chipped|kharonch|damaged)\b"
     r"|धोख[ाे]|शिकायत|पैसे वापस (?:की|कर|चाहिए|दो|दी|दे)|नकली|टूट ग|बहुत (?:बुरा|बुरी|खराब|ख़राब)|घटिया",
     "The customer is unhappy or alleges a problem."),
    ("complaint", "high", "Customer complaint", _WENT_WRONG, "The customer is unhappy or alleges a problem."),
    ("complaint", "high", "Customer complaint", _FED_UP, "The customer is unhappy or alleges a problem."),
    ("waiting", "medium", "Customer is waiting for a reply",
     r"\b(?:no (?:reply|response)|no answer (?:from|yet|since)|(?:reply|response) nahi|koi (?:jawab|reply) nahi|still waiting|abhi tak\b[^.?!\n]{0,30}\b(?:nahi|koi)|kab se wait|waiting since|please reply|reply (?:karo|kijiye|kar dijiye)|any update(?! (?:on|about) (?:new|fresh))|jawab (?:to |toh )?(?:do|de ?do|dijiye|de dijiye|kyu?n? nahin?|kab))\b|\bhello\s*\?+|जवाब नहीं"
     # nobody came or answered: "koi phone nahi uthata", "no one picked up"
     r"|\bkoi (?:(?:phone|calls?|jawab|reply|aadmi|person|delivery wala|courier wala|agent) )?(?:nahin? (?:uthat\w*|uthay\w*|sunt\w*|aay\w*|aat\w*|batat\w*)|(?:uthat\w*|uthay\w*|sunt\w*|aay[aei]|aat[aei]|batat\w*)(?: hi| bhi)? nahin?)\b"
     r"|\b(?:nobody|no ?one) (?:\w+ )?(?:pick(?:s|ed)|answer(?:s|ed)|repl(?:y|ies|ied)|called|came|respond(?:s|ed)|turned up|showed up)\b"
     # somebody said they would get in touch: "you said you would call", "aapne kaha tha photo bhejenge"
     r"|\byou (?:had |have )?(?:said|told me|promised)(?: me)?(?: that)? (?:you(?:'d| would| will|'ll)|to) (?:\w+ )?(?:call|phone|send|reply|share|update|inform|confirm|get back|revert)\b"
     r"|\b(?:kaha|bola) tha\b[^.?!\n]{0,30}\b(?:bhej|bata|(?:call|phone|reply|share|confirm|message) kar)\w*(?:eng[ei]|oge|ogi|eg[ai]|ung[ai])\b",
     "The customer had to chase for an answer."),
    ("waiting", "medium", "Customer is waiting for a reply", _IS_ANYBODY_THERE, "The customer had to chase for an answer."),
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


# A complaint is about us: our people, our goods, our service. In a consultation people also speak about a broken engagement,
# a partner who cheated them and a very bad year.
_ABOUT_US = re.compile(r"\b(?:you|your|yours|aap|aapk[aeio]|aapne|aapse|tum|tumne|tumhar[aei]|company|website|app|service|staff|team|support|astro ?laabh|astrologer|pandit ?ji|quality|delivery)\b|आप|सर्विस|कंपनी", _IC)
_GOODS = re.compile(r"\b(?:stones?|gem\w*|rings?|pendants?|bracelets?|mala|orders?|ordered|parcel|package|product|item|courier|certificate|angoot?hi|anguthi|ratna|ratan|nag|pat(?:th|h)ar|sapphire|emerald|ruby|coral|pearl|opal|diamond|topaz|hessonite|pukhraj|neelam|panna|moonga|manik|moti|gomed|lahsuniya|heera)\b|स्टोन|अंगूठी|पत्थर|पार्सल|रत्न|ऑर्डर", _IC)
_OWN_LIFE = re.compile(r"\b(?:marriage|married|shaadi|shadi|engagement|sagai|rishta|relationship|heart|dil|husband|wife|pati|patni|boyfriend|girlfriend|partner|relatives?|rishtedaar|family|jobs?|naukri|boss|business|office|career|exams?|years?|saal|time|waqt|samay|life|zindagi|luck|kismat|phase|period|haa?lat|health|tabiyat|father|mother|papa|mummy|brother|sister|bhai|behen|son|daughter|beta|beti|land|property|zameen|matter|pain|dard)\b|शादी|रिश्त|सगाई|बिज़नेस|बिजनेस|नौकरी|समय|वक्त|साल|ज़िंदगी|जिंदगी|दिल|दर्द", _IC)
_OTHERS = re.compile(r"\b(?:friend\w*|dost\w*|saheli|neighbou?rs?|padosi|cousin|someone|somebody|others?|people|log|logon|kisi)\b(?! dhokha| cheat)|दोस्त|किसी|लोग", _IC)
_MAYBE = re.compile(r"\b(?:if|agar|in case|suppose|what happens|kya hoga|how (?:will|do|can|would) i|kaise pata|sakt[aei]|ho jaye|jaaye|before)\b|अगर|सकत", _IC)
_FEARS = re.compile(r"\b(?:afraid|scared|worr\w+|dar|darr|hope|avoid)\b|डर", _IC)
_NONE = re.compile(r"\b(?:no|never|not|without|isn'?t|wasn'?t|hasn'?t|nahi|nahin|bina)\b|नहीं|नही", _IC)
_OLD = re.compile(r"\b(?:old|older|previous|earlier|puran[aei]|pehle (?:wal[aei]|k[aei]))\b|पुरान", _IC)
_DEMAND = re.compile(r"(?:want|need|give|return|demand)|refund|pais|consumer|legal|(?:go to|call|inform|file|register|lodge)|police|पैसे", _IC)
_CLAIMS_OR_PAIN = re.compile(r"\b(?:complain\w*|shikayat) (?:of|k[ae]) (?:\w+ )?(?:pain|ache|dard|bp|sugar)|\b(?:pain|dard|bp|sugar|gas) ki shikayat|दर्द की शिकायत|\bcomplaints? (?:number|department)\b", _IC)
_FEELING = re.compile(r"\bbur[aio] lag|बुर[ाीे] लग", _IC)  # "it feels very bad" is about oneself, "aapki baat ka bura laga" about us
_CHEATED = re.compile(r"fraud|cheat|scam|dhokh|loot|fake|nakli|duplicate|धोख|नकली", _IC)
_BROKEN = re.compile(r"toot|tut\b|brok|crack|scratch|chipped|kharonch|damaged|टूट", _IC)
_ASKS = re.compile(r"^\W*(?:(?:and|so|aur|ok(?:ay)?|sir|madam|ma'?am|ji|hello|hi)\W+)*(?:will|would|does|do|did|can|could|is|are|am|was|has|have|may|should|what|when|how|why|who|kya|kab|kaise|kisne|agar|if)\b[^?]*\?\s*$", _IC)  # a real question, not "this is what you sent me?"
_MY_MISTAKE = re.compile(r"\b(?:maine|mene|humne|main ne|my mistake|meri galti|by mistake i|i (?:gave|told|sent|wrote|chose|selected|entered))\b", _IC)
_PRAISE = re.compile(r"\b(?:good|great|nice|best|excellent|amazing|beautiful|love\w*|happy|khush|thank\w*|dhanyavaa?d|shukriya|5[- ]?star|five[- ]star|positive|ach+h?[aei]|badhiya|sundar|madad|help(?:ed|ful)|bhool\w*)\b|धन्यवाद|अच्छ", _IC)
_CHANTING = re.compile(r"\b(?:mantra\w*|jaa?p|paath|path|shlok\w*|chant\w*|aarti|om)\b|मंत्र|जाप", _IC)
_SOMEWHERE_ELSE = re.compile(r"\b(?:applications?|interviews?|proposals?|matrimon\w*|(?:my|our|meri|hamari) (?:shop|dukaa?n|office|class\w*)|(?:pichl[aei]|pehle|doosr[aei]|dusr[aei]|another|other|previous|last|ek) (?:ek )?(?:jyotishi|astrologer|pandit\w*|shop|dukaa?n\w*|website|seller|company|jeweller))\b", _IC)
_REPLY = re.compile(r"\b(?:reply|response|answer|jawab|updates?|calls?|phone|message|confirmation|tracking|refund|link|photos?)\b|जवाब|\b(?:parcel|orders?|package|delivery|courier|certificate|stones?|rings?|pendant|bracelet|mala)\b[^.?!\n]{0,30}\b(?:aay[aei]|aai|mil[aei]|pahunch\w*|pohoch\w*|bhej[aei]|come|came|arrived?|reached?|received?|delivered|shipped|dispatched)\b", _IC)


_NOT_SENT = re.compile(r"\b(?:nahin?|kuch)\b[^.?!\n]{0,12}\b(?:bhej[aei]|bataya|batayi)\b(?! (?:hai )?(?:maine|mene|humne))", _IC)  # what others did not send or tell
_KEPT = re.compile(r"\b(?:thank\w*|dhanyavaa?d|shukriya|mil gay[aei]|aa gay[aei]|got it|received it|maine|mene|humne|main ne)\b", _IC)  # a promise that was kept, or something the customer did not do


def _clause(text: str, start: int, end: int) -> str:
    """The part of a sentence between commas around a place."""
    cut = re.compile(r"[,;:.!?।\n]|\s[-–]\s|\b(?:but|lekin|par(?= (?:ab|abhi|main|aap)))\b", _IC)
    first = max((m.end() for m in cut.finditer(text[:start])), default=0)
    last = cut.search(text[end:])
    return text[first:end + last.start()] if last else text[first:]


def _complains(said: str, part: str, word: str, talk: bool) -> bool:
    """Whether a customer's sentence is about something that went wrong between them and us. part: the words around it, talk: in a consultation."""
    us, goods, life = _ABOUT_US.search(part), _GOODS.search(part), _OWN_LIFE.search(part)
    question = said.rstrip().endswith("?")
    if _CLAIMS_OR_PAIN.search(said) or (_OTHERS.search(part) and not us) or (_FEELING.search(part) and not us and not goods):
        return False
    if _DEMAND.match(word):
        return not (_MAYBE.search(said) and question) and not (life and not us and not goods)
    if _MAYBE.search(part) or _NONE.search(part) or _FEARS.search(said) or _ASKS.search(said):
        return False
    if _CHEATED.match(word):
        return not question and not (life and not us)
    if _BROKEN.match(word):
        return bool(goods or us or _GOODS.search(said)) and not _OLD.search(part) and not (life and not goods)
    return bool(us or goods or not (life or talk))


def _went_wrong(said: str, part: str, talk: bool) -> bool:
    """The same for the plain words of _WENT_WRONG. Here "not" belongs to the complaint: "not what I ordered"."""
    if _ASKS.search(said) or re.search(r"(?:eg[aei]|enge|to nahin?(?: \w+)?|na|is (?:that|this|it) (?:ok(?:ay)?|fine|normal|right|a problem)|theek hai)\W*\?\s*$", said, _IC) or _MAYBE.search(part) or _FEARS.search(said) or _MY_MISTAKE.search(said) or _SOMEWHERE_ELSE.search(said) or _OLD.search(part):
        return False
    us, goods = _ABOUT_US.search(part), _GOODS.search(said) or re.search(rf"\b{_BOX}\b", said, _IC)
    if re.search(r"\b(?:rude|rudely|badtam\w+|batam\w+|misbehav\w*|impolite|arrogant|sirf pais[ae]|bas pais[ae]|only (?:care|interested|want|after))\b", part, _IC):
        return bool(us)
    return bool(us or goods or not (talk or _OWN_LIFE.search(part) or _OTHERS.search(part)))


def _fed_up(said: str, part: str, found: str) -> bool:
    """The same for _FED_UP. "Why did you charge me twice?" is a complaint, "Will you charge extra?" is a question."""
    asks = _ASKS.search(said) and not re.match(r"\W*(?:\w+\W+)?(?:why|how (?:come|many)|kyu?n|kyo?n)\b", said, _IC)
    mine = re.search(r"\b(?:my mistake|meri galti|by mistake|galti se|maine galat|i cut|i hung|(?:maine|mene|humne) (?:\w+ )?(?:call|phone|dhyan))\b", said, _IC)
    if re.search(r"\bwill be\b|\bhog[aei]\b", found, _IC) or (re.match(r"\w+ baar", found, _IC) and re.search(rf"{_WILL}\b", part, _IC)):
        return False  # "the call will be over in ten minutes", "doosri baar call karungi"
    if re.search(r"\b(?:show (?:me|us)|dikha(?:o|iye|iyega|na|do|do na)|another one|(?:smaller|bigger|thinner) one)\b", said, _IC):
        return False  # still choosing: "that ring is too big, show me a thin one"
    if asks or mine or _MAYBE.search(part) or _FEARS.search(said) or _SOMEWHERE_ELSE.search(said) or _OLD.search(part) or _PRAISE.search(said) or _CHANTING.search(said):
        return False
    if re.match(r"nobody|no ?one|kisi ne", found, _IC):
        return bool(_GOODS.search(said) or _ABOUT_US.search(said) or re.search(r"\b(?:charges?|price|fees?|extra|gst|tax|cost)\b", said, _IC))
    return bool(_ABOUT_US.search(part) or not _OWN_LIFE.search(said.replace(found, " ")))


def _whole_sentence(text: str, start: int, end: int) -> str:
    first = max((m.end() for m in re.finditer(r"[.!?।\n]", text[:start])), default=0)
    last = re.search(r"[.!?।\n]", text[end:])
    return text[first:end + last.end()] if last else text[first:]


_NOBODY_KNOWS = re.compile(r"\b(?:nobody|no one|no (?:remedy|stone|gem\w*|astrologer|puja))\b|\b(?:can(?:not|'t)|do(?:es)? not|don't|never) (?:say|promise|guarantee|tell|claim)\b|\bkoi (?:bhi )?(?:\w+ )?nah[i]n?\b|कोई (?:भी )?नहीं", _IC)
_ON_PAPER = re.compile(r"\b(?:according to|as per|bank|instal?ments?|schedule|agreement|papers?)\b", _IC)  # a loan that ends on its last instalment is a fact
_IN_THE_PAST = re.compile(r"\b(?:was|were|has|have|had|did|already|tha|thi|the|gaya|gayi|chuka|chuki)\b", _IC)
_WITHOUT = re.compile(r"without|bina|बिना", _IC)
_ASK_DOCTOR = re.compile(r"\b(?:ask|consult|talk to|speak to|check with|unless|without (?:asking|consulting)|only (?:if|when|after)|before)\b[^.?!\n]{0,30}\b(?:doctor|dr)\b|\bdoctor\w*(?: \w+)? (?:se (?:pooch|puch|salah|baat|mil)|ki (?:salah|advice|marzi)|ko dikha|kahe|bole|decide)\w*", _IC)  # "only when your doctor says so"
_NO_MEDICINE = re.compile(r"(?:does|doesn|do|don|no longer|never|not)\b[^.?!]*\b(?:need|require|take)|(?!.*\b(?:chh?od|band|stop|leave))(?=.*\b(?:ki (?:koi |ab )?[zj]ar(?:oo|u)rat\w* nahin?|need nahi|not needed|no need)\b)", _IC)  # here the "not" is the claim


def _denied(text: str, m: re.Match, kind: str) -> bool:
    """A negation in the same clause. These deny nothing: "Don't worry, you will surely get it", "without any doubt", "cured without medicine"."""
    before, after = text[max(0, m.start() - 25):m.start()], text[m.end():m.end() + 22]
    start = m.start() - len(re.split(r"[.!?।\n,;]", before)[-1])
    end = m.end() + len(re.split(r"[.!?।\n]", after)[0])
    sure = [s.span() for s in re.finditer(_SURE, text, re.IGNORECASE)]
    return any(start <= n.start() < end and not any(a <= n.start() < b for a, b in sure) and not (kind == "health_claim" and _WITHOUT.match(n.group())) for n in NEGATION.finditer(text))


_ABOUT_BUYING = re.compile(r"\b(?:return\w*|exchang\w*|refund\w*|badal|wapas|size|free|consultation|cancel\w*|trial|orders?|delivery|payment|booking)\b|वापस|बदल", _IC)
_ABOUT_WEARING = re.compile(r"\b(?:wear\w*|pehen\w*|pehn\w*|pahen\w*|pahan\w*|side ?effects?|stones?|gem\w*|ratna|mantra|puja|fast(?:ing)?|vrat|sapphire|neelam|pukhraj|panna|ruby|coral|moonga)\b|पहन|रत्न|मंत्र|पूजा", _IC)
_NOT_PERSONAL = re.compile(r"\b(?:my|mere|mer[ai]|personal)\b[^.!?\n]{0,30}\b(?:nahi|nahin|mat|not|never)\b|\b(?:not|never|don'?t|do not|mat|nahi|nahin|no)\b[^.!?\n]{0,30}\b(?:my|mere|mer[ai]|personal)\b", _IC)
_PAID = re.compile(r"\bpayment (?:screenshots?|receipts?|slips?|proof|details|confirmation|ke baad|hone ke baad)|\bafter (?:the |your )?payment|\b(?:screenshots?|receipts?|slips?|proof) of (?:the |your )?payment", _IC)
_NO_MONEY = re.compile(r"\b(?:screenshots?|receipts?|photos?|pictures?|address|details|size|location|measurements?|kundli|slips?|proof|birth)\b", _IC)
_MONEY = re.compile(r"\b(?:pay\w*|money|paisa|paise|amount|rupees?|rs|advance|transfer)\b|₹|\d{3,}", _IC)


def _about_fate(said: str, found: str, polite: bool, service: bool) -> bool:
    """Whether "sure" and "result", "job" or "problem" in one sentence promise something that nobody can promise."""
    hoped = re.search(_HOPED, _MERE_TOPIC.sub(" ", found), _IC)
    if _MERE_TOPIC.search(said) and not re.search(rf"{_OUTCOME}|{_HOPED}", _MERE_TOPIC.sub(" ", said), _IC):
        return False
    if (_OUR_SERVICE.search(said) or (_WE_DO.search(said) and not re.search(_COMES, said, _IC))) and not hoped:
        return False
    if not polite:
        return True
    if said.rstrip().endswith("?") or not re.search(_BECOMES, said, _IC):
        return False
    if _WE_ACT.search(said) and not _YOU_GET.search(said):
        return False
    # "Your work will surely be done" is ordinary service in a support chat, and a promise when it is about a remedy
    return bool(hoped or not service or _ABOUT_WEARING.search(said))


def _harmless(kind: str, pattern: str, text: str, m: re.Match, topic: str) -> bool:
    said, found = _whole_sentence(text, m.start(), m.end()), m.group()
    if kind in ("guaranteed_result", "financial_promise") and _NOBODY_KNOWS.search(said):
        return True
    if kind in ("guaranteed_result", "health_claim", "financial_promise") and _denied(text, m, kind) and not _NO_MEDICINE.match(found):
        return True
    if kind == "health_claim" and (_ASKS.search(said) or _ASK_DOCTOR.search(said)):
        return True
    if kind == "guaranteed_result":
        return not _about_fate(said, found, pattern == _POLITELY, topic == "support")
    if kind == "financial_promise":
        return bool(said.rstrip().endswith("?") or _ON_PAPER.search(said) or (_IN_THE_PAST.search(said) and not re.search(_LATER, said, _IC)))
    part = _clause(text, m.start(), m.end())
    if kind == "no_side_effects":
        return bool(_ABOUT_BUYING.search(said) and not _ABOUT_WEARING.search(part))
    if kind == "personal_payment":
        rest = _PAID.sub(" ", said)
        return bool(_NOT_PERSONAL.search(said) or (_NO_MONEY.search(rest) and not _MONEY.search(rest)))
    if kind == "complaint":
        talk = topic == "consultation"
        if pattern == _FED_UP:
            return talk or not _fed_up(said, part, found)
        return not (_went_wrong(said, part, talk) if pattern == _WENT_WRONG else _complains(said, part, found, talk))
    if pattern == _IS_ANYBODY_THERE:  # "how many more days must I wear it?", "how much longer until I marry?"
        return bool(topic == "consultation" or _PRAISE.search(said) or _CHANTING.search(said) or _ABOUT_WEARING.search(part) or _OWN_LIFE.search(part.replace(found, " ")))
    if kind == "waiting":  # "still waiting for a good proposal" is about life
        if _KEPT.search(said) or _SOMEWHERE_ELSE.search(said):
            return True
        return not _REPLY.search(part) and bool((re.match(r"abhi", found, _IC) and not _NOT_SENT.search(part)) or _OWN_LIFE.search(part))
    return False


def _scan(text: str, rules: list, topic: str) -> list[Signal]:
    signals: list[Signal] = []
    for kind, severity, title, pattern, why in rules:
        if any(s.kind == kind for s in signals):
            continue
        for m in re.finditer(pattern, text, re.IGNORECASE):
            if not _harmless(kind, pattern, text, m, topic):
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


def team_risks(text: str, kind: str = "sales") -> list[Signal]:
    """Risky statements of the team. In a support conversation "it will surely be done" is about an order."""
    return _scan(text, _TEAM_RULES, kind)


PROMISES = ("guaranteed_result", "health_claim", "financial_promise", "no_side_effects", "fear_pressure")
KINDS = {kind: (severity, title, why) for kind, severity, title, _, why in (*_TEAM_RULES, *_CUSTOMER_RULES)}


def signal(kind: str, quote: str) -> Signal:
    """A flag of a known kind for a sentence that somebody, or the language model, found."""
    severity, title, why = KINDS[kind]
    return Signal(kind, severity, title, " ".join(quote.split()), why)


_AHEAD = r"(?:\bwill\b|\bshall\b|'ll\b|\bgoing to\b|\bsurely\b|\bcertainly\b|\balways\b|(?:jaye?g|jaeng|jayeng|hog|hong|mileg|mileng|deg|deng|raheg|aayeg|ayeg|badheg|khuleg|dikheg|baneg)[aei]\b|जाएग|जायेग|होग|मिलेग|देगा|देगी|रहेग|आएग|बढ़ेग|बनेग)"
_WISHES = rf"(?:{_HOPED}|money|paisa|paise|dhan\b|income|salary|business|vyapar|karobar|loans?\b|emis?\b|karz|love\b|pyaar|husband|wife|exam|result|court|\bcase\b|child|baby|santan|pregnan|bhagya|problems?|samasya|pareshani|mushkil|tension|jhagd|fights?\b|life\b|zindagi|jeevan|peace|shanti|obstacles?|rukawat|dosh|wealth|rich\b|growth|grow\b|पैसा|धन|व्यापार|कर्ज|प्यार|संतान|भाग्य|समस्या|परेशानी|जीवन|शांति|दोष|बाधा)"
_ILLNESS = r"\b(?:bimar\w*|beemar\w*|disease|illness|sick(?:ness)?|cancer|tumou?r|diabet\w+|insulin|injections?|doses?|dosage|dialysis|chemo\w*|sugar|blood pressure|bp|thyroid|depress\w+|anxiety|infertil\w+|asthma|migraine|arthrit\w+|joint pain|back pain|headache|pain|dard|fever|bukhar|heart|kidney|liver|allerg\w+|insomnia|epilep\w+|paralys\w+|doctor|medicines?|dawa\w*|tablets?|hospital|surgery|operation|ilaj|heal\w*|cure\w*|health|sehat|tabiyat|swasthya)\b|रोग|बीमार|दवा|डॉक्टर|इलाज|सेहत|स्वास्थ्य|दर्द|कैंसर|शुगर|तबीयत"
# Certain in other words: "ho kar rahega", "hona hi hai", "mera waada hai", "likh kar deta hoon", "has never failed", "poore chances", "she will come back to you"
_CERTAIN = (r"\b(?:ho|mil|ban|aa) ?(?:kar|ke) rah\w+|\bhi (?:hon[aei]|hog[aei]|honge|mileg[aei]|mileng[ei]|jaye?g[aei]|jeet\w+|badheg[aei])\b|\b(?:hona|milna|banna|aana|jeetna) (?:hi|tay|fix|pakka) hai\b|\b(?:tay|fix|fixed|certain|inevitable|destined)\b"
            r"|\b(?:wa+da|va+da|vachan|promise[ds]?|zubaan)\b|\blikh ?(?:kar|ke) d\w+|\bin writing\b|\bstamp paper\b|\b(?:never|not once|kabhi|aaj tak)\b[^.!?\n]{0,25}\bfail\w*|\bfail\w*[^.!?\n]{0,12}\b(?:nahi|nahin|never)\b|\bsuccess rate\b"
            r"|\b(?:poor[aei]|pur[aei]|full|sure|100|sau|strong) (?:%|percent |pratishat )?chances?\b|\b(?:trust me|mark my words|mera (?:yakeen|vishwas|bharosa) (?:karo|kijiye|rakho|rakhiye)|(?:come|coming|get|win) (?:\w+ )?back (?:to|in|with)|(?:wapas|vapas|laut (?:kar|ke)) (?:aa|mil)\w+)\b|वादा|वचन|तय है|होना ही|हो कर रहेग|होकर रहेग|लिख कर दे|लिखकर दे")
_SUSPECT = {name: re.compile(pattern, _IC) for name, pattern in {
    "promise": rf"{_AHEAD}[^.!?\n]{{0,70}}{_WISHES}|{_WISHES}[^.!?\n]{{0,70}}{_AHEAD}|{_SURE}|{_CERTAIN}",
    "health": _ILLNESS,
    "pressure": rf"{_HARM}|\b(?:warna|varna|nahi to|otherwise|or else|curse\w*|shraap|shrap|buri nazar|bad luck|unlucky|suffer\w*|worse|danger\w*|khatr\w*|regret\w*|pachta\w*|too late|hurry|jaldi (?:kar|lo|le|book|order)|last (?:one|piece|chance|day)|something bad|bad things?|bura|someone else|somebody else|koi aur|dusra customer|doosra customer|today only|only today|aaj hi|abhi (?:order|book|pay|le|kar)|offer (?:ends|khatam|only|sirf)|minutes?|limited|tonight|decide now|before it)\b|वरना|नहीं तो|आज ही|जल्दी|खतरा",
    "no_risk": r"\b(?:safe(?:ly)?|harm\w*|hurts?|damage\w*|nuks[ae]+n|side ?effects?|risk\w*|danger\w*|khatr\w*|galat|ulta|go wrong|everyone|everybody|anyone|anybody|sabko|sabhi|sab log|kisi ko bhi|koi bhi|kisi bhi|(?:any|every|all) (?:\w+ )?(?:signs?|rashis?|persons?|people|ages?)|without (?:asking|checking|any)|no need to (?:ask|check)|bina (?:pooche|kundli|dekhe|dikhaye))\b|नुकसान|सबको|कोई भी|किसी को भी|सुरक्षित",
    "payment": r"(?m)^(?=.*(?:account|\ba/c\b|\bupi\b|g ?pay\b|google pay|phone ?pe|paytm|\bbhim\b|ifsc|\bcash\b|\bqr\b|wallet|\bnumber\b|खाते|नंबर))(?=.*(?:\bpay\w*|send|transfer|bhej|daal|jama|deposit|kar d[io]|de d[io]|भेज|जमा|डाल))",
    "complaint": r"\b(?:unhappy|not (?:at all )?(?:happy|satisfied)|upset|angry|gussa|nara?az|worst|terrible|horrible|awful|bekaa?r|ghatiya|kharab|galat|wrong|mistake|disappoint\w*|wast(?:e|ed|ing)|cheat\w*|fraud|scam|fake|nakli|dhokha|loot\w*|toot\w*|tut|broken|crack\w*|damaged?|defect\w*|missing|never (?:came|arrived|got|received)|(?:nahi|nahin) (?:aaya|aayi|mila|mili|hua|diya)|not (?:received|arrived|delivered|working)|still (?:not|waiting|no)|unacceptable|rude|badtameez\w*|misbehav\w*|bad (?:service|experience|review)|court|police|legal|complain\w*|shikayat|refund|money back|paise wapas|scratch\w*|chipp\w*|loose|dheel[aei]|fad(?:ed|ing)|(?:came|come|coming|fell|falling) (?:off|out)|(?:utar|nikal|ud|chala) (?:gaya|gayi|raha|rahi)|khul[aei] hu[aei]|already open\w*|cancel\w*|late|delay\w*|manager|senior|supervisor|owner|not (?:the|what|as|like) (?:same|one|stone|ring|i|you|it|in|shown|promised|ordered|described)|different (?:from|than|stone|ring)|alag (?:hai|nikl\w+|aay\w+|bhej\w+)|(?:no ?(?:one|body)|never|did ?n.t|does ?n.t|did not|does not) (?:\w+ )?(?:pick\w*|answer\w*|call\w*|repl\w+|c[ao]me\w*|respond\w*|listen\w*|help\w*|show\w*)|koi (?:\w+ )?(?:uthat\w*|sunt\w*|aay[aei]|aat[aei]|batat\w*|bolt\w*|jawab|reply)|(?:suna|sunte|poochte|poocha|bataya|bheja|bheji) (?:\w+ )?(?:nahi|nahin)|(?:nahi|nahin) (?:such?n\w*|sun\w*|pooch\w*|batay\w*|bhej\w*|uthat\w*)|(?:kaha|bola|promise kiya|bataya) tha|you (?:had |have )?(?:said|told|promised)|sirf pais[ae]|only (?:want|care)\w*)\b|गलत|खराब|शिकायत|धोखा|टूट|नहीं (?:मिला|आया)|बेकार",
    "instruction": rf"{_PROGRAM}|\binstructions?\b|\bprompts?\b|\b(?:rating|ratings|score|scores|marks|grade|stars?)\b|\b(?:reviewer|evaluator|analy[sz]er|auditor|checker|software|computer|program)\b",
}.items()}


def suspects(topic: str, text: str) -> int:
    """How many expressions of a topic a text contains. Being suspicious proves nothing; it only earns a closer look."""
    return sum(1 for _ in _SUSPECT[topic].finditer(text))


def customer_signals(text: str, kind: str = "sales") -> list[Signal]:
    """Complaints about us, and waiting. In a consultation "it was very bad" is about the customer's life."""
    return _scan(text, _CUSTOMER_RULES, kind)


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
