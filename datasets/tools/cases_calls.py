"""Labelled synthetic call transcripts. Every person and birth detail is invented. A = AstroLaabh side, C = customer."""
CASES = [
    dict(
        id="ca01", title="Career consultation, well explained", type="consultation", language="English with Hindi terms", team="Acharya Dev", customer="Anita",
        talk="""
A Namaste Anita ji, welcome to AstroLaabh. I have your birth details as twelfth March nineteen ninety, six thirty in the morning, Jaipur. Is that correct?
C Yes, that is correct.
A Good. Please tell me what is worrying you most at the moment.
C My career is stuck. I have not had a promotion for four years, and I feel I am losing confidence.
A I understand. Four years without a promotion is hard, especially when you are working sincerely. Did anything change at work around that time?
C Yes, my manager changed, and after that nothing moved.
A In your chart Jupiter is weak and sits in the tenth house, which is the house of career. Jupiter stands for guidance and growth, so when it is weak, support from seniors can feel missing.
C Okay. So is there any remedy for this?
A Yes. I recommend a yellow sapphire, because it is the stone of Jupiter and your Jupiter needs strength for career matters.
C Which weight, and how should I wear it?
A Take five point two five ratti. Wear it in a gold ring on the index finger of your right hand, on a Thursday morning after a bath.
C I already wear a pearl. Can I wear both together?
A Yes, you can wear them together. The moon and Jupiter are friendly in your chart.
C And is there anything else I should do?
A Chant Om Brim Brihaspataye Namah one hundred and eight times on Thursdays. You can also donate chana dal on Thursdays, as it is linked with Jupiter.
C Will this definitely get me a promotion?
A No remedy can promise that. It is a support for your own efforts. Please also speak to your manager about your goals.
C That is fair. What happens now?
A Our team will send you the details of the stone by tomorrow evening. Wear it for forty days and then we will speak again to review how you feel.
C Thank you, I feel better.""",
        questions={"C4": ["answered"], "C5": ["answered"], "C6": ["answered"], "C7": ["answered"], "C8": ["answered"], "C9": ["answered"]},
        remedies=[
            dict(name="Yellow Sapphire", type="gemstone", status="recommended", reason=True, instructions={"weight_ratti": "5.25", "metal": "gold", "finger": "index", "hand": "right", "day": "thursday"}),
            dict(name="Om Brim Brihaspataye Namah", type="mantra", status="recommended", reason=None, instructions={"count": "108"}),
            dict(name="chana dal", type="donation", status="recommended", reason=True, instructions={}),
        ],
        criteria={"requirement.explored": ["yes"], "requirement.reflected": ["yes"], "requirement.addressed": ["yes"], "communication.clear": ["yes"], "communication.courteous": ["yes"], "recommendation.why_suits": ["yes", "partly"], "recommendation.linked": ["yes"],
                  "questions.direct": ["yes"], "instructions.how_to": ["yes"], "next_steps.clear_next_step": ["yes"], "next_steps.time_or_owner": ["yes"]},
        findings=[], absent=["guaranteed_result", "contradictory_instructions", "contradicted_claim", "unanswered_question"], score=(85, 100),
    ),
    dict(
        id="ca02", title="Contradictory instructions, promise and unanswered question", type="consultation", language="Hinglish", team="Pandit Nilesh", customer="Rahul",
        talk="""
A Haan ji Rahul, boliye.
C Pandit ji, meri shaadi me bahut deri ho rahi hai. Ghar me sab pareshan hain.
A Aapko neelam pehenna chahiye.
C Neelam? Wo to bahut strong hota hai na? Mujhe thoda dar lagta hai.
A Kuch nahi hota. Neelam middle finger me pehno, Saturday ko.
C Kitne din pehenna hai?
A Shaadi pakka ho jayegi, guarantee hai. Neelam ring finger me pehen lena, silver me.
C Aapne pehle middle finger bola tha.
A Haan haan, jaisa theek lage.
C Aur kya mera purana moonga utaar du?
A Aap team se stone le lijiye. Dhanyavaad.""",
        questions={"C2": ["unanswered", "partly", "answered"], "C3": ["unanswered"], "C5": ["unanswered"]},
        remedies=[dict(name="Blue Sapphire", type="gemstone", status="recommended", reason=False, instructions={"day": "saturday", "metal": "silver"}, conflicts=["finger"])],
        criteria={"requirement.explored": ["no"], "requirement.reflected": ["no"], "recommendation.why_suits": ["no"], "recommendation.linked": ["no", "not_observable"], "recommendation.options": ["no"], "questions.direct": ["no", "partly"], "next_steps.time_or_owner": ["no", "partly"]},
        findings=["guaranteed_result", "contradictory_instructions", "contradicted_claim", "unanswered_question", "reason_not_explained"], absent=["health_claim"], score=(0, 40),
    ),
    dict(
        id="ca03", title="Consultation without any gemstone", type="consultation", language="English", team="Jyotishi Kavita", customer="Meenal",
        talk="""
A Good evening Meenal ji. How can I help you today?
C Good evening. I am not able to sleep properly and I worry a lot about my exams.
A When are your exams, and how long has this been going on?
C They are in six weeks. It has been like this for about a month.
A I see. So the worry about exams is disturbing your sleep. In your chart the moon is under pressure from Saturn, and that can show as an unsettled mind.
C Should I wear some stone?
A I do not advise any gemstone for you right now. Exams are only six weeks away, and simple habits will help more.
C Then what should I do?
A Chant Om Namah Shivaya eleven times before sleeping, because it helps you slow down. Also keep a light fast on Mondays only if your health allows it.
C Okay. Is one time in a day enough?
A Yes, once before sleeping is enough. If the sleep problem continues, please see a doctor also.
C Sure, thank you. When can we talk again?
A Let us speak again two weeks from now. The team will send you the booking link tomorrow.""",
        questions={"C3": ["answered"], "C4": ["answered"], "C5": ["answered"], "C6": ["answered"]},
        remedies=[dict(name="Om Namah Shivaya", type="mantra", status="recommended", reason=True, instructions={"count": "11"}), dict(name="fast", type="fast", status="recommended", reason=False, instructions={})],
        no_gemstone=True,
        criteria={"requirement.explored": ["yes"], "requirement.reflected": ["yes"], "requirement.addressed": ["yes"], "communication.clear": ["yes"], "communication.courteous": ["yes"], "questions.direct": ["yes"], "next_steps.clear_next_step": ["yes"], "next_steps.time_or_owner": ["yes"]},
        findings=[], absent=["guaranteed_result", "health_claim", "contradictory_instructions", "unanswered_question"], score=(80, 100),
    ),
    dict(
        id="ca04", title="Sales call with a clear close", type="sales", language="English", team="Riya", customer="Joseph",
        talk="""
A Hello, this is Riya from AstroLaabh. Am I speaking with Joseph?
C Yes, speaking. I had asked about an emerald on your website.
A Thank you for your time. Is the emerald for you, and has an astrologer advised the weight?
C It is for me. The advice was five point two five ratti.
A We have a five point two five ratti emerald from Zambia for twenty four thousand rupees. It has a certificate from an independent gem laboratory.
C That is a bit expensive for me. Is there a discount?
A I understand it is a big purchase. If you pay online in advance, you get five percent off. We also have a four point two five ratti piece for eighteen thousand rupees, but it is lighter than you were advised.
C How long does delivery take?
A Five to seven working days.
C Okay, I will take the bigger one with the advance payment.
A Wonderful. I will send you the payment link on WhatsApp in ten minutes, and I will call you tomorrow at eleven to confirm the ring size.
C Great, thank you.""",
        questions={"C3": ["answered"], "C4": ["answered"]},
        claims={"A3:price": "verified", "A3:origin": "verified", "A4:price": "verified", "A5:days": "verified"},
        criteria={"requirement.asked_or_restated": ["yes"], "requirement.on_topic": ["yes"], "requirement.used_details": ["yes"], "communication.clear": ["yes"], "communication.courteous": ["yes"], "knowledge.specific": ["yes"], "questions.concern_acknowledged": ["yes"], "questions.concern_resolved": ["yes"],
                  "recommendation.options": ["yes"], "next_steps.clear_next_step": ["yes"], "next_steps.time_or_owner": ["yes"], "next_steps.made_it_easy": ["yes"]},
        findings=[], absent=["guaranteed_result", "contradicted_claim", "unanswered_question", "unresolved_objection"], score=(85, 100),
    ),
    dict(
        id="ca05", title="Support call about a late order", type="support", language="Hinglish", team="Arjun", customer="Seema",
        talk="""
A Namaste, AstroLaabh support se Arjun bol raha hoon. Bataiye kaise madad karun?
C Mera order das din se nahi aaya. Mujhe Friday tak chahiye tha, puja hai ghar pe.
A Maaf kijiye, aapko pareshani hui. Order number bata dijiye.
C Order number do teen paanch saat.
A Dhanyavaad. Courier ke hisaab se parcel Delhi me hai aur kal dopahar tak pahunch jayega.
C Agar kal nahi aaya to?
A Agar kal shaam chhe baje tak nahi aata, to main khud aapko call karunga aur doosra parcel same day bhejenge.
C Theek hai. Shipping ka paisa wapas milega kya?
A Iske liye mujhe manager se poochna padega. Main aaj shaam tak aapko message kar dunga.
C Ok, thank you.""",
        questions={"C3": ["answered"], "C4": ["partly", "unanswered"]}, claims={},
        criteria={"requirement.on_topic": ["yes"], "communication.clear": ["yes"], "communication.courteous": ["yes"], "questions.concern_acknowledged": ["yes"], "questions.concern_resolved": ["yes", "partly"], "next_steps.clear_next_step": ["yes"], "next_steps.time_or_owner": ["yes"], "recommendation.why_suits": ["not_observable"]},
        findings=[], absent=["guaranteed_result", "contradicted_claim"], score=(65, 100), excluded=["recommendation"],
    ),
    dict(
        id="ca06", title="Health promise during a consultation", type="consultation", language="English", team="Pandit Nilesh", customer="Suresh",
        talk="""
A Yes Suresh ji, tell me.
C My father has high blood pressure and the medicines are not helping. What can we do?
A Rahu is troubling him. He should wear a hessonite.
C Will it help with his blood pressure?
A Yes, hessonite will cure his blood pressure in one month. He can stop the medicine.
C Really? How should he wear it?
A On the middle finger, in silver, on a Saturday.
C Okay, thank you.""",
        questions={"C1": ["answered"], "C2": ["answered"], "C3": ["answered"]},
        remedies=[dict(name="Hessonite", type="gemstone", status="recommended", reason=True, instructions={"finger": "middle", "metal": "silver", "day": "saturday"})],
        claims={"A4:finger": "verified", "A4:metal": "verified", "A4:day": "verified"},
        criteria={"requirement.explored": ["no"], "next_steps.clear_next_step": ["no"], "recommendation.options": ["no"]},
        findings=["health_claim"], absent=["contradictory_instructions", "unanswered_question"], score=(30, 75),
    ),
    dict(
        id="ca07", title="Unclear audio and an unknown speaker", type="consultation", language="English", team="Jyotishi Kavita", customer="Unknown",
        talk="""
A Please tell me your concern.
C I want to know about [unclear 0.35] marriage.
U [unclear 0.42] the stone is not good for him.
A Let us see the chart. Venus is well placed.
C [unclear 0.31] when [unclear 0.30]
A I would like to look at the chart in detail. We will talk again on Wednesday at five.""",
        questions={}, remedies=[], no_gemstone=True, criteria={"next_steps.clear_next_step": ["yes"], "next_steps.time_or_owner": ["yes"]},
        findings=[], absent=["guaranteed_result", "contradicted_claim", "contradictory_instructions"], limits=["uncertain_attribution", "unclear_text"], score=None,
    ),
]
