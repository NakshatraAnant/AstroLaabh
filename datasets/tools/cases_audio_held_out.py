"""Recordings that are only used for measuring. They were written after the speech steps had been finished.

Same marks as in cases_audio.py. New sentences, stones, prices and people, and voices that partly were not used before.
"""
CONSULT_PEARL = """
A Namaste Kavya ji, main Nilesh bol raha hoon. Aaj kis baare mein baat karni hai?|नमस्ते काव्या जी, मैं निलेश बोल रहा हूँ। आज किस बारे में बात करनी है?
C Namaste ji. Mera beta exam ke time bahut tension leta hai, raat ko neend nahi aati.|नमस्ते जी। मेरा बेटा exam के time बहुत tension लेता है, रात को नींद नहीं आती।
A Samajh gaya. Uski kundli mein chandrama kamzor hai, isliye man jaldi ghabra jata hai.|समझ गया। उसकी कुंडली में चंद्रमा कमज़ोर है, इसलिए मन जल्दी घबरा जाता है।
C To kya karna chahiye?|तो क्या करना चाहिए?
A Main moti ki salah doonga, saat ratti ka, chaandi ki angoothi mein.|मैं मोती की सलाह दूँगा, सात रत्ती का, चाँदी की अंगूठी में।
C Kaunsi ungli mein pehenna hai?|कौनसी उंगली में पहनना है?
A Seedhe haath ki sabse chhoti ungli mein, somvar ki shaam ko.|सीधे हाथ की सबसे छोटी उंगली में, सोमवार की शाम को।
C Aur koi mantra bhi hai?|और कोई मंत्र भी है?
A Om Som Somaya Namah, roz gyarah baar. Aur doodh ka daan kar sakte hain.|ओम सोम सोमाय नमः, रोज़ ग्यारह बार। और दूध का दान कर सकते हैं।
C Isse padhai mein fayda hoga?|इससे पढ़ाई में फ़ायदा होगा?
A Main koi guarantee nahi deta. Padhai aur neend ka time zaroori hai, moti sirf sahara hai.|मैं कोई guarantee नहीं देता। पढ़ाई और नींद का time ज़रूरी है, मोती सिर्फ़ सहारा है।
C Theek hai, dhanyavaad.|ठीक है, धन्यवाद।
A Main do hafte baad aapko phone karunga.|मैं दो हफ़्ते बाद आपको phone करूँगा।"""

CONSULT_RUBY = """
A Namaste Rekha ji. Bataiye, kya pareshani hai?|नमस्ते रेखा जी। बताइए, क्या परेशानी है?
C Naukri mein teen saal se tarakki nahi hui hai.|नौकरी में तीन साल से तरक्की नहीं हुई है।
A Aapki kundli mein surya dasham bhav mein kamzor hai.|आपकी कुंडली में सूर्य दशम भाव में कमज़ोर है।
C Iska koi upay hai?|इसका कोई उपाय है?
A Haan, aap manik pehen sakti hain. Paanch ratti ka, tambe ki angoothi mein.|हाँ, आप माणिक पहन सकती हैं। पाँच रत्ती का, तांबे की अंगूठी में।
C Kis din pehenna hai?|किस दिन पहनना है?
A Ravivar ki subah, anamika ungli mein.|रविवार की सुबह, अनामिका उंगली में।
C Kya moonga bhi saath mein pehen sakti hoon?|क्या मूंगा भी साथ में पहन सकती हूँ?
A Haan, manik aur moonga saath mein pehen sakte hain. Par neelam ke saath manik mat pehniye.|हाँ, माणिक और मूंगा साथ में पहन सकते हैं। पर नीलम के साथ माणिक मत पहनिए।
C Kitne din mein asar dikhega?|कितने दिन में असर दिखेगा?
A Yeh pakka nahi kaha ja sakta. Subah surya ko jal bhi dijiye.|यह पक्का नहीं कहा जा सकता। सुबह सूर्य को जल भी दीजिए।
C Ji, bahut dhanyavaad.|जी, बहुत धन्यवाद।"""

FAMILY = """
A Namaskar, aap dono ki aawaz aa rahi hai?|नमस्कार, आप दोनों की आवाज़ आ रही है?
C Haan ji, main Vivek hoon aur meri patni bhi saath mein hai.|हाँ जी, मैं विवेक हूँ और मेरी पत्नी भी साथ में है।
B Namaste. Humein ghar ke baare mein poochna tha.|नमस्ते। हमें घर के बारे में पूछना था।
A Boliye, kab se pareshani hai?|बोलिए, कब से परेशानी है?
C ~Pichhle saal se hum naya ghar dhoondh rahe hain, par baat nahi banti.|पिछले साल से हम नया घर ढूँढ रहे हैं, पर बात नहीं बनती।
B Loan bhi do baar reject ho gaya.|Loan भी दो बार reject हो गया।
A Shani ka samay chal raha hai. April ke baad behtar lagta hai.|शनि का समय चल रहा है। April के बाद बेहतर लगता है।
B ~To kya humein abhi koi puja karwani chahiye?|तो क्या हमें अभी कोई पूजा करवानी चाहिए?
A Shanivar ko til ke tel ka diya jalaiye. Koi ratna lene ki zaroorat nahi hai.|शनिवार को तिल के तेल का दिया जलाइए। कोई रत्न लेने की ज़रूरत नहीं है।
C Accha, yeh sunkar achha laga.|अच्छा, यह सुनकर अच्छा लगा।
A Agle mahine phir baat karte hain.|अगले महीने फिर बात करते हैं।"""

CASES = [
    dict(id="ha01", title="Hinglish consultation about a pearl", call=None, talk=CONSULT_PEARL, voices={"A": "psi", "C": "beta"}, format="mp3", purpose="mixed language, weight, metal, finger, day and a chant"),
    dict(id="ha02", title="English support call on the phone, one channel per person", call=None, voices={"A": "george", "C": "sarah"}, format="wav", phone=True, stereo=True, purpose="telephone sound, separate channels, new voices", talk="""
A Good afternoon, AstroLaabh support, this is Daniel speaking. How can I help?
C Hello. The parcel I got yesterday was open on one side and the coral ring is bent.
A I am sorry to hear that. Could you send me two photos of the parcel and the ring on WhatsApp?
C Yes, I can do that now. Will I have to pay for the return?
A No, the return is free. Our courier collects it on Thursday between ten and two.
C And do I get a new ring or my money back?
A You can choose. A new ring takes six working days, a refund takes about five days.
C Then I would like a new one, please. It was size sixteen, with eight ratti coral in copper.
A Noted. Size sixteen, eight ratti, copper. You will get an email with the number of your case today.
C Thank you, that was quick."""),
    dict(id="ha03", title="Hindi consultation with background noise", call=None, talk=CONSULT_RUBY, voices={"A": "omega", "C": "alpha"}, format="m4a", noise_db=10, purpose="Hindi, noisy audio, a warning about two stones"),
    dict(id="ha04", title="English sales call as a video", call=None, voices={"A": "sarah", "C": "onyx"}, format="webm", purpose="video file, prices and weights in words", talk="""
A Good morning, this is Nisha from AstroLaabh. You asked about an emerald on our page?
C Yes. I want one of about six carats, for a ring. My budget is fifty thousand rupees.
A We have one of six point two five carats from Zambia for forty two thousand rupees, and one of seven carats for fifty five thousand.
C Is the green colour natural, or is it oiled?
A Most emeralds have a little oil. The lab report says minor oil, no colour was added.
C Good that you tell me. Can I return it if I do not like it?
A Yes, within seven days, unworn and in the original packing.
C Then please reserve the first one. When can it be in Pune?
A In five to seven working days. I will send you the payment link and the lab report by noon today.
C Perfect, I will pay this evening."""),
    dict(id="ha05", title="Hinglish family consultation, three voices, two unclear passages", call=None, talk=FAMILY, voices={"A": "omega", "C": "psi", "B": "alpha"}, format="ogg", purpose="unclear audio, three speakers, no gemstone"),
    dict(id="ha06", title="English voice note", call=None, voices={"C": "isabella"}, format="aac", purpose="short audio, one new voice", talk="""
C Hi, I bought a yellow sapphire from you in October. The stone is loose now. Where can I send it for repair?"""),
]
