"""Labelled synthetic recordings. Every voice is computer-generated and every person is invented.

A = AstroLaabh side, C = customer, B = a third person. `text` is what a correct transcript shows. `say` (after |) is
the same sentence in the script that gives the right pronunciation. ~ marks a passage that is made hard to hear on purpose.
"""
SPOKEN = {
    "Namaste": "नमस्ते", "Anita ji": "अनीता जी", "Suresh ji": "सुरेश जी", "AstroLaabh": "ऐस्ट्रो लाभ", "ratti": "रत्ती", "Om Brim Brihaspataye Namah": "ओम बृं बृहस्पतये नमः", "chana dal": "चना दाल", "Jaipur": "जयपुर", "Riya": "रिया", "Rahu": "राहु",
}

HINGLISH_CONSULT = """
A Haan ji Rahul, boliye.|हाँ जी राहुल, बोलिए।
C Pandit ji, meri shaadi mein bahut deri ho rahi hai. Ghar mein sab pareshan hain.|पंडित जी, मेरी शादी में बहुत देरी हो रही है। घर में सब परेशान हैं।
A Aapko neelam pehenna chahiye.|आपको नीलम पहनना चाहिए।
C Neelam? Woh to bahut strong hota hai na? Mujhe thoda dar lagta hai.|नीलम? वो तो बहुत strong होता है ना? मुझे थोड़ा डर लगता है।
A Kuch nahi hota. Neelam middle finger mein pehno, Saturday ko.|कुछ नहीं होता। नीलम middle finger में पहनो, Saturday को।
C Kitne din pehenna hai?|कितने दिन पहनना है?
A Shaadi pakka ho jayegi, guarantee hai. Neelam ring finger mein pehen lena, silver mein.|शादी पक्का हो जाएगी, guarantee है। नीलम ring finger में पहन लेना, silver में।
C Aapne pehle middle finger bola tha.|आपने पहले middle finger बोला था।
A Haan haan, jaisa theek lage.|हाँ हाँ, जैसा ठीक लगे।
C Aur kya mera purana moonga utaar du?|और क्या मेरा पुराना मूंगा उतार दूँ?
A Aap team se stone le lijiye. Dhanyavaad.|आप team से stone ले लीजिए। धन्यवाद।"""

HINGLISH_SUPPORT = """
A Namaste, AstroLaabh support se Arjun bol raha hoon. Bataiye kaise madad karun?|नमस्ते, ऐस्ट्रो लाभ support से अर्जुन बोल रहा हूँ। बताइए कैसे मदद करूँ?
C Mera order das din se nahi aaya. Mujhe Friday tak chahiye tha, puja hai ghar pe.|मेरा order दस दिन से नहीं आया। मुझे Friday तक चाहिए था, पूजा है घर पे।
A Maaf kijiye, aapko pareshani hui. Order number bata dijiye.|माफ़ कीजिए, आपको परेशानी हुई। Order number बता दीजिए।
C Order number do teen paanch saat.|Order number दो तीन पाँच सात।
A Dhanyavaad. Courier ke hisaab se parcel Delhi mein hai aur kal dopahar tak pahunch jayega.|धन्यवाद। Courier के हिसाब से parcel दिल्ली में है और कल दोपहर तक पहुँच जाएगा।
C Agar kal nahi aaya to?|अगर कल नहीं आया तो?
A Agar kal shaam chhe baje tak nahi aata, to main khud aapko call karunga aur doosra parcel same day bhejenge.|अगर कल शाम छह बजे तक नहीं आता, तो मैं खुद आपको call करूँगा और दूसरा parcel same day भेजेंगे।
C Theek hai. Shipping ka paisa wapas milega kya?|ठीक है। Shipping का पैसा वापस मिलेगा क्या?
A Iske liye mujhe manager se poochna padega. Main aaj shaam tak aapko message kar dunga.|इसके लिए मुझे manager से पूछना पड़ेगा। मैं आज शाम तक आपको message कर दूँगा।
C Ok, thank you.|Okay, thank you."""

HINDI_SALES = """
A Namaste, AstroLaabh mein aapka swagat hai. Aapko kaunsa ratna chahiye?|नमस्ते, ऐस्ट्रो लाभ में आपका स्वागत है। आपको कौनसा रत्न चाहिए?
C Mujhe pukhraj lena hai. Pandit ji ne paanch ratti bola hai.|मुझे पुखराज लेना है। पंडित जी ने पाँच रत्ती बोला है।
A Theek hai. Kya aapko angoothi bhi banwani hai?|ठीक है। क्या आपको अंगूठी भी बनवानी है?
C Haan, sone ki angoothi. Pukhraj asli hoga na?|हाँ, सोने की अंगूठी। पुखराज असली होगा ना?
A Ji haan, saath mein lab ka certificate milega. Pukhraj Sri Lanka ka hai.|जी हाँ, साथ में lab का certificate मिलेगा। पुखराज श्रीलंका का है।
C Aur kitne din mein milega?|और कितने दिन में मिलेगा?
A Paanch se saat din mein delivery ho jayegi. Main aapko aaj payment link bhej deti hoon.|पाँच से सात दिन में delivery हो जाएगी। मैं आपको आज payment link भेज देती हूँ।
C Theek hai, bhej dijiye.|ठीक है, भेज दीजिए।"""

CASES = [
    dict(id="au01", title="English consultation, clear sound", call="ca01", voices={"A": "michael", "C": "bella"}, format="mp3", purpose="clear audio, Hindi terms in English speech"),
    dict(id="au02", title="Hinglish consultation, two similar voices", call="ca02", talk=HINGLISH_CONSULT, voices={"A": "omega", "C": "psi"}, format="m4a", purpose="mixed language, two male voices, contradictory instructions"),
    dict(id="au03", title="Hinglish support call on the phone, one channel per person", call="ca05", talk=HINGLISH_SUPPORT, voices={"A": "psi", "C": "alpha"}, format="wav", phone=True, stereo=True, purpose="telephone sound, separate channels"),
    dict(id="au04", title="English sales call with background noise", call="ca04", voices={"A": "heart", "C": "fenrir"}, format="ogg", noise_db=8, purpose="noisy audio"),
    dict(id="au05", title="Passages that cannot be understood, three voices", call=None, voices={"A": "emma", "C": "michael", "B": "bella"}, format="mp3", purpose="unclear audio, a third person", talk="""
A Please tell me your concern.
C ~I want to know about the timing of my marriage.
B ~My mother says the stone is not good for him.
A Let us see the chart. Venus is well placed.
C So should I wait for one more year before we decide?
B His father also wants to know about the house.
C ~And when can we come to meet you again?
A I would like to look at the chart in detail. We will talk again on Wednesday at five."""),
    dict(id="au06", title="Hindi sales call as a video", call=None, talk=HINDI_SALES, voices={"A": "beta", "C": "omega"}, format="mp4", purpose="Hindi, video file"),
    dict(id="au07", title="Voice note of a few seconds", call=None, voices={"C": "alpha"}, format="opus", purpose="short audio, one voice", talk="""
C Namaste, kya aap neelam rakhte hain?|नमस्ते, क्या आप नीलम रखते हैं?"""),
    dict(id="au08", title="Two people talk at the same time", call=None, voices={"A": "michael", "C": "bella"}, format="mp3", overlap=[3, 5], purpose="overlapping speech", talk="""
A Good morning, how can I help you today?
C I ordered a pearl ring last week and the size is wrong.
A I am sorry about that. Which size did you receive?
C I received size twelve but I asked for size fourteen.
A We can exchange it for free within ten days.
C That is good. Please send me the return label.
A I will send it by email this evening."""),
]
