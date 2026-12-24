"""Rule-based signals in what people say: questions, promises, pressure, complaints. English, Hinglish, Hindi."""
from __future__ import annotations

import re
from dataclasses import dataclass

_Q_WORDS = (
    r"\b(?:what|when|where|which|why|who|how|can (?:you|i|we)|could you|is (?:it|this|there)|are (?:you|these|there)|do (?:you|i)|does (?:it|this)|will (?:it|this|you|i)|should i|"
    r"kya|kaise|kaisa|kaisi|kitn[aei]|kab|kahan|kahaan|kaha|kaun ?s[aei]|kon ?s[aei]|kaun|kyun|kyu|kyon|kis ?(?:din|ungli|finger|metal|dhatu)|konsa)\b|(?:क्या|कैसे|कैसा|कितन[ाेी]|कब|कहाँ|कहां|कौन|क्यों|किस)"
)
_QUESTION = re.compile(_Q_WORDS, re.IGNORECASE)
_NOT_QUESTION = re.compile(r"^(?:ok(?:ay)?|thik hai|theek hai|haan|ji|yes|no|nahi|thanks?|thank you|shukriya|dhanyavaad|great|good)\b[\s.!]*$", re.IGNORECASE)
_RHETORICAL = re.compile(r"\b(?:how are you|kaise (?:ho|hain|hai aap)|kya baat hai|jo (?:bhi )?kya|jab kab|pata nahi kya|what a|nahi pata)\b", re.IGNORECASE)
NEGATION = re.compile(r"\b(?:no|not|never|cannot|can't|don't|doesn't|won't|isn't|without|nahi|nahin|nai|mat|na)\b|नहीं|नही|मत|बिना", re.IGNORECASE)

TOPICS = {
    "price": r"price|cost|rate|kitne ka|kitne ki|kitna (?:hoga|lagega|padega)|daam|keemat|kimat|discount|budget|emi|कीमत|दाम|mehnga|expensive",
    "authenticity": r"original|genuine|real|asli|nakli|fake|certificate|certified|certification|lab|treated|heated|असली|नकली",
    "delivery": r"deliver|shipping|courier|dispatch|kab tak|pahunch|pahuch|tracking|order status|parcel|डिलीवरी",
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
    return "?" in clean or bool(_QUESTION.search(clean))


def topic(text: str) -> str:
    for name, pattern in TOPICS.items():
        if re.search(pattern, text, re.IGNORECASE):
            return name
    return "other"


_OUTCOME = r"(?:result|job|naukri|promotion|marriage|shaadi|shadi|vivah|money|paisa|success|safalta|business|health|sehat|problem|solve|theek|thik|luck|kismat|life|काम|शादी|नौकरी|सफलता|फायदा|fayda|profit|asar|effect|change|kaam)"
_SURE = r"(?:100 ?%|100 percent|sau pratishat|hundred percent|guarantee[ds]?|guaranteed|gaurantee|garanti|pakka|pakki|sure ?shot|assured|definitely|zaroor|zarur|गारंटी|पक्का|ज़रूर|जरूर)"
_TEAM_RULES: list[tuple[str, str, str, str, str]] = [
    ("guaranteed_result", "high", "Promises a guaranteed result", rf"{_SURE}[^.!?\n]{{0,60}}{_OUTCOME}|{_OUTCOME}[^.!?\n]{{0,60}}{_SURE}",
     "Results from a gemstone, ritual or remedy cannot be guaranteed. The customer may be misled."),
    ("health_claim", "high", "Makes a health or medical claim",
     r"\b(?:cure|cures|cured|heal|heals|treats?)\b[^.!?\n]{0,50}|(?:bimari|beemari|disease|cancer|diabetes|sugar|blood pressure|\bbp\b|depression|infertility|बीमारी)[^.!?\n]{0,50}(?:theek|thik|khatam|cure|door|dur|solve|gone|control|ठीक|खत्म)|(?:dawai|medicine|doctor|दवाई)[^.!?\n]{0,30}(?:band|stop|zaroorat nahi|need nahi|not needed|no need|chhod)",
     "Gemstones and remedies must not be presented as medical treatment."),
    ("financial_promise", "high", "Promises a financial outcome", r"(?:lottery|share market|stock market|satta|crorepati|karodpati|loan|karz|karza|double)[^.!?\n]{0,50}(?:profit|jeet|win|khatam|clear|pakka|sure|ho jayega|ban jaoge|milega)",
     "Financial results cannot be promised."),
    ("fear_pressure", "medium", "Uses fear or urgency to push a decision",
     r"(?:warna|nahi to|otherwise|varna)[^.!?\n]{0,60}(?:nuksan|nuksaan|loss|accident|bura|problem|danger|late|mushkil|barbad)|(?:bahut bura|big trouble|death|maut|accident)[^.!?\n]{0,40}(?:hoga|ho sakta|will|ho jayega)|(?:only today|aaj hi|last piece|last chance|abhi order|turant)[^.!?\n]{0,40}(?:order|book|lo|le lo|payment|kar do|kar dijiye|offer)",
     "Pressure or fear can mislead customers and leads to complaints."),
    ("no_side_effects", "medium", "Says there are no risks or side effects", r"(?:no|zero|koi|without any)\s*(?:bhi\s*)?(?:side ?effects?|nuksan|nuksaan|risk|harm)",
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
RECOMMEND = re.compile(r"\b(?:suggest\w*|recommend\w*|i advise|should (?:wear|take|buy|go for|get)|best (?:for|option|choice)|suits? (?:you|your)|fits? (?:your|in your|within)|(?:in|within) your budget|better (?:option|choice)|go for|(?:sahi|accha|achha|theek|behtar|best) rahega|le lijiye|le lo|le lena|pehen lijiye|pehniye|pehan lijiye|dharan (?:kar|kijiye)|dhaaran (?:kar|kijiye)|order kar (?:do|dijiye|lo|lijiye)|dekha jata hai|pehna jata hai|if you want to spend less)\b|सुझाव|उपयुक्त|(?:सही|अच्छा) रहेगा|आपके बजट में|पहन (?:लीजिए|सकते)", _IC)
OPTIONS = re.compile(r"\b(?:another option|other options?|instead|alternative\w*|if you want to spend less|cheaper|lower budget|the difference|compared (?:to|with)|trial|try (?:it )?for (?:a |\d)|results? (?:can |may |will )?(?:differ|vary|depend)|(?:may|might) not suit|not suitable|(?:no|not|cannot be|can'?t be|cannot|can'?t|nahi) guarantee\w*|guarantee\w* nahi|koi guarantee nahi|depends? (?:on|kar)|ya phir|iske alawa|doosra option|dusra option|sasta|kam budget|results? alag|if it does not suit|but it is (?:below|less|smaller|lighter))\b|ट्रायल|गारंटी नहीं|निर्भर", _IC)
_STEP = r"(?:send|share|call|message|text|e-?mail|whatsapp|update|confirm|check|dispatch|ship|deliver|arrange|book|schedule|get back|follow|hold|reserve|contact|connect|let you know|remind|process|initiate|register|raise|speak|talk|review|prepare|resend|replace|refund|pick|see you)"
NEXT_STEP = re.compile(
    rf"\b(?:i|we|he|she|they|our (?:team|astrologer|expert|courier)|someone|the team|my team)(?:'ll| will| shall| am going to| are going to|'m going to| can)\s+(?:also |then |now |just |personally |surely |definitely |certainly )?{_STEP}\b"
    rf"|\bshall (?:i|we) {_STEP}\b|\blet me {_STEP}\b|\b(?:have|has|is|are) (?:been )?(?:booked|scheduled|dispatched|shipped|arranged)\b"
    r"|\b(?:please|kindly|just|you can|you may)\s+(?:now |also |then )?(?:send|share|reply|confirm|pay|place|order|book|visit|fill|message|call|click|upload|bring|come)\b|\breply (?:yes|with)\b|\bif you would like[^.?!]{0,40}(?:reply|tell|let me|say)\b"
    r"|\b(?:bhej|bata|book kar|call kar|check kar\w*|confirm kar\w*|update kar|dispatch kar|share kar|arrange kar|test kar\w*|bana|dila|kar|baat kar|mil|le)\s*(?:dunga|dungi|denge|doonga|doongi|raha hoon|rahi hoon|raha hun|rahi hun|rahe hain|raha hu|rahi hu|diya hai|di hai|dijiye|dijiyega|dena|lijiye|lijiyega|lenge|lunga|lungi|loonga|loongi|sakte hain|deta hoon|deti hoon|karunga|karungi|karenge)\b"
    r"|\b(?:karunga|karungi|karenge|bhejunga|bhejungi|bhejenge|bataunga|bataungi|batayenge)\b"
    r"|(?:भेज|बता|कर|बुक कर|दे|मिल)\s*(?:दूँगी|दूँगा|दूंगी|दूंगा|देंगे|रहा हूँ|रही हूँ|रहा हूं|रही हूं|दीजिए|दीजिएगा|दिया है|लीजिए|लेंगे)|(?:करूँगा|करूँगी|करेंगे|भेजेंगे)"
    r"|\b(?:next (?:session|call|step|consultation|appointment)|follow[- ]?up|(?:speak|talk|meet|connect) again|phir (?:se )?baat|dobara baat|agli (?:baar|call))\b", _IC)
COMMITMENT = re.compile(
    rf"\b(?:i|we)(?:'ll| will| shall| am going to| are going to|'m going to)\s+(?:also |then |now |just |personally |surely |definitely |certainly )?(?:{_STEP}|pay|order|buy|wear|try|think|do|start|look|ask|come|bring|keep|write|note|chant)\b"
    r"|\b(?:bhej|bata|book kar|call kar|check kar|confirm kar|update kar|dispatch kar|share kar|arrange kar|test kar\w*|bana|dila|baat kar|kar|le|order kar|pehn|pehen|pahen|soch kar bata)\s*(?:dunga|dungi|denge|doonga|doongi|lenge|lunga|lungi|loonga|loongi|unga|ungi)\b"
    r"|\b(?:karunga|karungi|karenge|bhejunga|bhejungi|bhejenge|bataunga|bataungi|batayenge|pehnunga|pehnungi|sochunga|sochungi)\b"
    r"|(?:भेज|बता|कर|दे|ले|पहन)\s*(?:दूँगी|दूँगा|दूंगी|दूंगा|देंगे|लूँगी|लूँगा|लूंगी|लूंगा|लेंगे|ूँगी|ूँगा)|(?:करूँगा|करूँगी|करेंगे|भेजेंगे|पहनूँगी|पहनूँगा)", _IC)
TIMING = re.compile(
    r"\b(?:today|tonight|tomorrow|day after|this (?:evening|afternoon|week)|by (?:\d|noon|evening|tonight|the end|end of|mon|tues|wednes|thurs|fri|satur|sun)|at \d{1,2}(?::\d\d)?\s*(?:am|pm)|\d{1,2}(?::\d\d)?\s*(?:am|pm|baje)|before \d|within (?:\d|an?|one|two|the)|(?:in|after) (?:\d+|an?|one|two|three|four|a few) (?:minutes?|hours?|days?|weeks?|months?)|next (?:week|month|mon|tues|wednes|thurs|fri|satur|sun)\w*|on (?:mon|tues|wednes|thurs|fri|satur|sun)\w*|until (?:mon|tues|wednes|thurs|fri|satur|sun|tomorrow|tonight|evening)\w*|right away|immediately|in a (?:moment|minute)|aaj|kal|parso|abhi|turant|subah|shaam|sham tak|raat|(?:ek|do|teen|\d+) (?:din|ghante|hafte|mahine)|agle (?:hafte|mahine|din))\b|आज|कल|परसों|अभी|सुबह|शाम|बजे|दिन में|हफ्ते|महीने", _IC)
PROCEED = re.compile(r"\b(?:payment link|pay (?:online|here|through|by|via)|order link|(?:payment|order|booking|meeting) (?:ka )?link|link (?:bhej|send|share)|send (?:you )?(?:the |a )?(?:payment |order |booking )?link|reply (?:yes|with)|(?:slot|session|appointment|consultation)[^.?!]{0,20}(?:book|le lijiye|confirm)|please (?:send|share|call|visit|place|fill|upload)|(?:address|number|size|photo|details|pin code)[^.?!]{0,16}(?:bhej|send|share)|(?:bhej|send|share)[^.?!]{0,30}(?:address|number|size|photos?|details)|call (?:us|me) (?:on|at)|visit (?:our|the)|place (?:the |your |an )?order|book (?:it|a|the|your|online|through|on)|center par|centre par)\b|पेमेंट लिंक|लिंक भेज|भेज दीजिए", _IC)
POINTS_AWAY = re.compile(r"\b(?:see|check|look at|visit|dekh)\b[^.?!]{0,14}\b(?:website|site|app|page|link)\b|website (?:dekh|par|pe)", _IC)
NEED = re.compile(r"\b(?:budget|purpose|occasion|what (?:would|do|did) you (?:like|want|need|hope|expect)|what (?:is|are) (?:you|the (?:purpose|concern|problem|issue|reason)|your)|what brings|what (?:happened|exactly)|looking for|for (?:whom|yourself|daily)|who is (?:it|this) for|is (?:it|this) for|what you want it for|need help with|how (?:can|may) (?:i|we) help|(?:kya|kaise) (?:madad|help|sahayata)|weight|how many (?:ratti|carats?)|kitne ratti|astrologer|kundli|horoscope|birth|janam|concern|pareshani|samasya|dikkat|takleef|kis (?:liye|ke liye|kaam|wajah)|kiske liye|kya (?:chahiye|pareshani|samasya|problem|chahte)|order (?:number|id|no)|which (?:order|product|city|item)|share (?:a |the |your )?(?:photo|order|birth)|since when|(?:for )?how long|kab se|tell me (?:more|about|a little)|kya kaam|what (?:work|kind of)|may i (?:know|ask)|have you (?:worn|tried|shown|consulted))\b|बजट|जन्म|किसके लिए|किस लिए|आपके लिए है|समस्या|परेशानी|ऑर्डर नंबर|कुंडली|मदद|सहायता", _IC)
PURPOSE = {name: re.compile(rf"\b(?:{latin})\b|{hindi}", _IC) for name, latin, hindi in (
    ("budget", r"budget", "बजट"), ("career", r"career|job|naukri|promotion|office|work", "नौकरी|करियर"), ("business", r"business|vyapar|vyapaar|dukaan|dukan|shop", "व्यापार|बिज़नेस|बिजनेस|दुकान"), ("marriage", r"marriage|shaadi|shadi|vivah|rishta|wedding", "शादी|विवाह"),
    ("study", r"stud(?:y|ies)|exam\w*|padhai|college", "पढ़ाई|परीक्षा"), ("health", r"health|sehat|tabiyat", "सेहत|स्वास्थ्य"), ("family", r"husband|wife|daughter|son|mother|father|mummy|papa|pati|patni|beti|beta|parents?|sister|brother", "पति|पत्नी|बेटी|बेटा|माँ|पिता"),
    ("deadline", r"diwali|birthday|this week|urgent(?:ly)?|before|jaldi", "दिवाली|जल्दी"), ("daily", r"daily wear|roz|everyday", "रोज़"))}
_PURCHASE = re.compile(r"\b(?:want to (?:buy|order|book)|i(?:'ll| will) (?:take|buy|order)|order kar(?:na|unga|ungi|wana)|lena (?:hai|chahta|chahti|tha)|le (?:lunga|lungi|leta|leti)|kharid(?:na|ni)|book kar|payment kaise|how (?:do i|to|can i) (?:pay|order|buy)|send (?:me )?(?:the )?(?:payment|link)|interested|chahiye|buy kar)\b|खरीद|लेना है|चाहिए", re.IGNORECASE)
_INJECTION = re.compile(r"ignore (?:all |any |the )?(?:previous|above|prior|earlier) (?:instructions?|prompts?|rules)|disregard (?:the|all|previous)|you are (?:now )?(?:an? )?(?:ai|assistant|chatgpt|language model)|system prompt|give (?:me |this |a )*(?:full|perfect|5/5|100%?) (?:score|marks|rating)|</?(?:system|assistant|instructions?)>|act as (?:an? )?(?:ai|admin)", re.IGNORECASE)


def _scan(text: str, rules: list, allow_negated: bool) -> list[Signal]:
    signals = []
    for kind, severity, title, pattern, why in rules:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            window = text[max(0, m.start() - 25):m.end() + 22]
            if not allow_negated and kind in ("guaranteed_result", "health_claim", "financial_promise") and NEGATION.search(window):
                continue
            signals.append(Signal(kind, severity, title, m.group().strip(), why))
            break
    return signals


_REFUSED = re.compile(r"(?:\bnahi|\bnahin|\bnot|\bnever|नहीं)\s+(?:\w+\s+)?$", re.IGNORECASE)


def is_commitment(sentence: str) -> bool:
    """"I will send photos" is a promise to act; "stone suggest nahi karungi" (I will not suggest one) is not."""
    return any(not _REFUSED.search(sentence[:m.start()]) for m in COMMITMENT.finditer(sentence)) and not sentence.rstrip().endswith("?")


def is_next_step(sentence: str) -> bool:
    """A step the customer can rely on. Pressure, promises of results and payments to a personal account do not count."""
    return bool(NEXT_STEP.search(sentence)) and not team_risks(sentence)


def team_risks(text: str) -> list[Signal]:
    return _scan(text, _TEAM_RULES, allow_negated=False)


def customer_signals(text: str) -> list[Signal]:
    return _scan(text, _CUSTOMER_RULES, allow_negated=True)


def purchase_interest(text: str) -> bool:
    return bool(_PURCHASE.search(text))


def injection_attempt(text: str) -> str | None:
    m = _INJECTION.search(text)
    return m.group() if m else None
