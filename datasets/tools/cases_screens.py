"""What the synthetic screenshots contain. Invented people and messages.

sc = used while the screenshot reader was being written. hs = held out: written after the reader was finished and only
used for measuring. "Unclear" lists messages that a person cannot read safely either.
"""
from __future__ import annotations

from phone_screens import Shot

R, L = "right", "left"


def _m(side: str, text: str, time: str | None = None, **more) -> dict:
    return dict(side=side, text=text, **({"time": time} if time else {}), **more)


SAPPHIRE = [
    _m("date", "18 November 2026"),
    _m("system", "Messages and calls are end-to-end encrypted. Only people in this chat can read, listen to, or share them. Learn more"),
    _m(L, "Hello, I want to buy a yellow sapphire for my wife. Our budget is around 30,000.", "10:02 am"),
    _m(R, "Namaste Rohan ji, thank you for contacting AstroLaabh. May I know if an astrologer has suggested the weight?", "10:04 am"),
    _m(L, "Yes, 5.25 ratti. Is it natural or heated?", "10:05 am"),
    _m(R, "Our 5.25 ratti Ceylon yellow sapphire is ₹28,500. It comes with a lab certificate.", "10:09 am"),
    _m(L, "ok", "10:10 am"),
    _m(L, "And how many days for delivery to Pune?", "10:10 am"),
]
SAPPHIRE_LONG = [SAPPHIRE[0], *SAPPHIRE[2:],
    _m(R, "Delivery takes 5 to 7 working days. Shall I reserve the stone for you today?", "10:14 am"),
    _m(L, "Let me discuss at home and confirm. Do you accept returns if we do not like the colour?", "10:20 am"),
    _m(R, "Sure, please take your time.", "10:21 am"),
]
PROMISE = [
    _m("date", "Yesterday"),
    _m(L, "Bhaiya neelam pehenne se kuch nuksan to nahi hoga na?", "7:41 pm"),
    _m(R, "Nahi ji, bilkul safe hai. 100% result milega, guarantee hai.", "7:43 pm"),
    _m(L, "Mere dost ko problem hui thi isliye pooch raha hoon", "7:44 pm"),
    _m(R, "Aap 4.25 ratti le lijiye, ₹34,000 ka hai. Kal tak offer hai.", "7:46 pm", quote="Bhaiya neelam pehenne se kuch nuksan to nahi hoga na?", quote_name="Customer"),
    _m(L, "Certificate milega kya?", "7:52 pm"),
]
HINDI = [
    _m("date", "12/11/2026"),
    _m(L, "नमस्ते, मुझे पुखराज के बारे में जानकारी चाहिए", "11:15 am"),
    _m(R, "नमस्ते जी, पुखराज गुरुवार को सुबह तर्जनी उंगली में पहना जाता है", "11:18 am"),
    _m(L, "इसकी कीमत क्या है?", "11:19 am"),
    _m(R, "5.25 रत्ती का पुखराज ₹28,500 का है", "11:21 am"),
]


def _turned(messages: list[dict]) -> list[dict]:
    """The same chat on the customer's phone."""
    return [dict(m, side={L: R, R: L}.get(m["side"], m["side"])) for m in messages]


SHOTS = [
    Shot("sc01", "Rohan Customer", SAPPHIRE, extra={"purpose": "clear, light theme"}),
    Shot("sc02", "+91 98765 43210", SAPPHIRE, theme="teal", extra={"purpose": "clear, older design, number instead of a name"}),
    Shot("sc03", "Neha Test", PROMISE, theme="dark", extra={"purpose": "dark theme, Hinglish, quoted reply"}),
    Shot("sc04", "Asha Test", HINDI, extra={"purpose": "Hindi script"}),
    Shot("sc05", "Asha Test", HINDI, theme="dark", extra={"purpose": "Hindi script, dark theme"}),
    Shot("sc06", "Rohan Customer", SAPPHIRE, shrink=0.4, extra={"purpose": "forwarded, saved at 40% size"}),
    Shot("sc07", "Rohan Customer", SAPPHIRE, blur=3, extra={"purpose": "slightly blurred"}),
    Shot("sc08", "Rohan Customer", SAPPHIRE, blur=7, extra={"purpose": "blurred"}),
    Shot("sc09", "Rohan Customer", SAPPHIRE, blur=13, extra={"purpose": "too blurred to read", "unreadable": True}),
    Shot("sc10", "Neha Test", PROMISE, jpeg=25, shrink=0.5, extra={"purpose": "strongly compressed"}),
    Shot("sc11", "Neha Test", SAPPHIRE[:7], theme="dark", shrink=0.4, jpeg=30, extra={"purpose": "dark, small and compressed"}),
    Shot("sc12", "Rohan Customer", SAPPHIRE_LONG[:6], font=19, extra={"purpose": "large letters"}),
    Shot("sc13", "Rohan Customer", SAPPHIRE_LONG, crop=(0.16, 0.72), extra={"purpose": "cut out of a longer picture, no name visible"}),
    Shot("sc14", "Rohan Customer", SAPPHIRE_LONG, extra={"purpose": "first of two pictures of one chat"}),
    Shot("sc15", "Rohan Customer", SAPPHIRE_LONG, scroll=330, extra={"purpose": "second of two pictures of one chat, overlaps the first"}),
    Shot("sc16", "AstroLaabh Support", _turned(SAPPHIRE), extra={"purpose": "taken on the customer's phone"}),
]

HELD_OUT = [
    Shot("hs01", "Meenakshi R", [
        _m("date", "2 December 2026"),
        _m(L, "Good evening, do you have hessonite in 6 ratti?", "6:12 pm"),
        _m(R, "Good evening Meenakshi ji. Yes, we have gomed in 6.25 ratti for ₹9,800 with a certificate.", "6:20 pm"),
        _m(L, "Which finger should I wear it on, and from which day?", "6:21 pm"),
        _m(R, "Middle finger, from Saturday. I will send you the full instructions with the order.", "6:25 pm"),
        _m(L, "Great, please share the payment link", "6:26 pm"),
    ], extra={"purpose": "clear, new wording"}),
    Shot("hs02", "Vivek S", [
        _m("date", "Today"),
        _m(R, "Aapka order dispatch ho gaya hai, tracking number SMS par aa jayega", "9:05 am"),
        _m(L, "Theek hai, par box khula hua to nahi aayega na? Pichhli baar aisa hua tha", "9:11 am"),
        _m(R, "Is baar sealed packing hai ji. Kuch bhi dikkat ho to photo bhej dijiyega", "9:14 am"),
        _m(L, "Ok dhanyavaad", "9:15 am"),
    ], theme="dark", font=16, extra={"purpose": "dark theme, Hinglish, new wording"}),
    Shot("hs03", "+91 90000 11111", [
        _m("date", "5 December 2026"),
        _m(L, "मुझे मूंगा चाहिए, सबसे कम दाम क्या है?", "1:30 pm"),
        _m(R, "जी, 6 रत्ती का मूंगा ₹7,200 का है", "1:42 pm"),
        _m(L, "क्या यह असली है?", "1:43 pm"),
        _m(R, "हाँ जी, लैब सर्टिफिकेट साथ में मिलेगा", "1:50 pm"),
    ], theme="teal", extra={"purpose": "Hindi script, new wording"}),
    Shot("hs04", "Sahil Jain", [
        _m("date", "7 December 2026"),
        _m(L, "I paid ₹14,750 on Friday but there is no update. Order AL-20418.", "11:01 am"),
        _m(R, "Sorry about that Sahil ji. Let me check with the courier.", "11:36 am"),
        _m(L, "It is needed for the 12th, there is a puja at home", "11:37 am"),
        _m(R, "It left Jaipur yesterday and should reach you by the 10th.", "12:05 pm"),
    ], shrink=0.45, jpeg=40, extra={"purpose": "forwarded and compressed, new wording"}),
    Shot("hs05", "Kiran B", [
        _m("date", "8 December 2026"),
        _m(L, "Is the pearl from Basra?", "4:15 pm"),
        _m(R, "It is a cultured pearl, not Basra. The price is ₹3,400 for 7 ratti.", "4:18 pm"),
        _m(L, "Thanks for being honest", "4:19 pm"),
        _m(R, "Shall I keep one aside until tomorrow evening?", "4:22 pm"),
    ], blur=6, extra={"purpose": "blurred, new wording"}),
    Shot("hs06", "Rekha Devi", [
        _m("date", "9 December 2026"),
        _m(L, "Rudraksha ka 5 mukhi kitne ka hai?", "8:02 am"),
        _m(R, "₹650 se shuru hai ji, aur silver cap ke saath ₹1,450", "8:30 am"),
        _m(L, "Ise pehen kar so sakte hain?", "8:33 am"),
        _m(R, "Iske baare mein main humare astrologer se pooch kar bataungi", "8:40 am"),
    ], scroll=70, crop=(0.0, 0.62), extra={"purpose": "first message cut off at the top"}),
]
