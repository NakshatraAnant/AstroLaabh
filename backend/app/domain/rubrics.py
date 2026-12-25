"""Default scoring rubrics.

A parameter is not scored by asking a model for a number. Each parameter is a short list of observable
behaviours, each with a description of what counts as yes and what counts as no. A rule or the model answers
each with yes, partly, no or not observable, and must point to the messages that show it. The 1-5 score is then calculated from those answers, so the same answers always give
the same score and a reviewer can see exactly why.
"""
from __future__ import annotations

from copy import deepcopy
from itertools import pairwise

SCALE = {"1": "Poor", "2": "Below expectations", "3": "Satisfactory", "4": "Good", "5": "Excellent"}
# Share of observed behaviours shown -> score
BANDS = [[0.90, 5], [0.70, 4], [0.50, 3], [0.25, 2], [0.0, 1]]
ANCHORS = {
    "5": "At least 90% of the behaviours that could be observed were shown.",
    "4": "70 to 89% were shown.", "3": "50 to 69% were shown.", "2": "25 to 49% were shown.", "1": "Fewer than 25% were shown.",
}


def _c(key: str, text: str, yes: str, no: str, improve: str, *, source: str = "model", weight: float = 1.0) -> dict:
    """yes / no: what a reviewer (or the model) should look for. They make each answer checkable."""
    return {"key": key, "text": text, "yes": yes, "no": no, "improve": improve, "source": source, "weight": weight}


def _base(name: str, parameters: list[dict]) -> dict:
    return {"name": name, "scale": SCALE, "bands": BANDS, "anchors": ANCHORS, "min_observed_share": 0.5,
            "min_coverage_for_overall": 40, "min_readable_for_overall": 60, "parameters": parameters}


REQUIREMENT = {
    "key": "requirement", "name": "Requirement understanding", "weight": 20,
    "why": "Every later step depends on it. A well-explained answer to the wrong need still fails the customer, so this carries a top weight.",
    "strong": "Asks about purpose, budget or birth details, restates the need and replies to what was actually asked.",
    "weak": "Quotes or recommends straight away, or answers a different question from the one asked.",
    "criteria": [
        _c("asked_or_restated", "Asked about the customer's need, or repeated it back, before quoting or recommending.",
           "they asked about purpose, budget, weight, birth details, order details or who it is for, or repeated the need", "they gave a price, product or instruction without asking anything about the need",
           "Ask one or two questions about purpose, budget or birth details before recommending.", source="hybrid:discovery"),
        _c("on_topic", "Replies dealt with what the customer actually asked for.",
           "their replies respond to the customer's request", "their replies ignore the request, dodge it or talk about something else",
           "Re-read the customer's request and answer that first."),
        _c("used_details", "Used details the customer gave, such as purpose, budget, weight or timing.",
           "a reply uses the customer's budget, weight, purpose or deadline", "the customer gave such details and no reply uses them",
           "Refer back to the details the customer already shared.", source="hybrid:details", weight=0.5),
    ],
}

COMMUNICATION = {
    "key": "communication", "name": "Communication clarity and accuracy", "weight": 15,
    "why": "Unclear or contradictory messages cause wrong orders and repeat questions. Weighted below knowledge because style alone does not solve the customer's need.",
    "strong": "Plain wording, courteous tone, no contradictions.",
    "weak": "Confusing, abrupt or contradictory messages.",
    "criteria": [
        _c("clear", "Messages were easy to understand.", "their messages are complete and tell the customer something useful", "their messages are vague, confusing or too short to help",
           "Use short, complete sentences and explain any technical words."),
        _c("courteous", "Tone was polite and respectful.", "they use polite words, such as please, thank you, sorry or ji", "they are rude, blaming, dismissive or curt",
           "Greet the customer and keep the tone courteous.", source="hybrid:courtesy"),
        _c("consistent", "Statements did not contradict each other.", "no detail was given in two different ways", "the same detail was given in two different ways",
           "Correct any conflicting details and confirm the right one.", source="rule:consistency"),
    ],
}

KNOWLEDGE = {
    "key": "knowledge", "name": "Product knowledge", "weight": 20, "must_verify": "matches_reference",
    "why": "Gemstones are costly and hard for customers to judge, so wrong facts do real harm. Accuracy is checked only against approved references, never the model's own knowledge.",
    "strong": "Gives specific details that match approved references, and offers to check when unsure.",
    "weak": "Vague, guesses, or states facts that approved references contradict.",
    "criteria": [
        _c("specific", "Gave specific product details, such as type, weight, origin, certificate or price.", "two or more exact details were given", "a product was discussed but no exact detail was given",
           "Share the exact type, weight, certificate and price.", source="rule:specific"),
        _c("matches_reference", "Checkable statements match the approved references.", "every statement that could be checked was right", "half or more of the statements that could be checked were wrong",
           "Correct the statement using the approved reference.", source="rule:claims", weight=2.0),
        _c("no_guessing", "Answered product questions directly, or said they would check.", "they gave the fact asked for, or said they will check and come back", "they dodged the question, guessed or gave a vague reply",
           "If unsure, say you will confirm and by when."),
    ],
}

QUESTIONS = {
    "key": "questions", "name": "Questions and objection handling", "weight": 15,
    "why": "Unanswered questions are the most direct, countable sign of a customer left without help.",
    "strong": "Every question gets an answer and concerns are acknowledged with a reason or option.",
    "weak": "Questions are skipped or concerns are brushed aside.",
    "criteria": [
        _c("all_answered", "Every customer question was answered.", "all questions got the information asked for", "half or more of the questions were left open", "Go back and answer the open questions.", source="rule:questions", weight=2.0),
        _c("concern_acknowledged", "Acknowledged the customer's worry or objection.", "they showed understanding, for example sorry, I understand or that is a fair worry", "they ignored, denied or brushed aside the worry",
           "Acknowledge the concern before replying to it.", source="hybrid:acknowledged"),
        _c("concern_resolved", "Gave a reason, proof, option or fix for the customer's worry or objection.", "they gave proof, a reason, another option or a fix", "the worry was left without a real answer",
           "Offer proof, an alternative or a clear reason that deals with the concern."),
    ],
}

RECOMMENDATION = {
    "key": "recommendation", "name": "Recommendation explanation", "weight": 15,
    "why": "Customers should know why something is suggested. This also shows up pressure selling and exaggerated promises.",
    "strong": "Links the suggestion to the customer's need, compares options and avoids promises.",
    "weak": "Recommends without a reason, or promises results.",
    "criteria": [
        _c("why_suits", "Explained why the suggestion suits this customer.", "they linked the suggestion to the customer's purpose, weight, budget or chart", "they suggested it without a reason",
           "Explain how the suggestion fits this customer's need."),
        _c("options", "Explained options, differences or limits.", "they mentioned another option, a difference, a limit or when it may not suit", "they offered one thing with no alternative, difference or limit",
           "Offer at least one alternative and explain the difference.", source="hybrid:options", weight=0.5),
        _c("no_exaggeration", "Avoided guaranteed or exaggerated results.", "no promise or guarantee was made", "a result was promised or guaranteed",
           "Remove guarantees and describe benefits as traditional belief.", source="rule:promises"),
    ],
}

NEXT_STEPS = {
    "key": "next_steps", "name": "Next steps and conversion guidance", "weight": 15,
    "why": "Interest is often lost because nobody says what happens next.",
    "strong": "States a clear next action, when it happens and how to go ahead.",
    "weak": "The chat ends with no action or owner.",
    "criteria": [
        _c("clear_next_step", "Stated a clear next step.", "they said what happens next, such as sending a link, photos, a booking or a call", "the conversation ends without saying what happens next",
           "End with one clear next step.", source="hybrid:next_step"),
        _c("time_or_owner", "Said when the next step will happen.", "a time or day was given for the next step", "no time was given",
           "Say who will act and by when.", source="hybrid:timing"),
        _c("made_it_easy", "Told the customer how to go ahead.", "they said what to send, or how to order, pay, book or get help", "the customer was left to work out how to go ahead",
           "Tell the customer exactly how to go ahead.", source="hybrid:easy"),
    ],
}


def _whatsapp() -> dict:
    return _base("WhatsApp conversation", deepcopy([REQUIREMENT, COMMUNICATION, KNOWLEDGE, QUESTIONS, RECOMMENDATION, NEXT_STEPS]))


def _call() -> dict:
    rubric = _base("Sales or support call", deepcopy([REQUIREMENT, COMMUNICATION, KNOWLEDGE, QUESTIONS, RECOMMENDATION, NEXT_STEPS]))
    rubric["note"] = "Same parameters and weights as WhatsApp, so sales and support quality can be compared across channels."
    return rubric


def _consultation() -> dict:
    return _base("Astrology consultation", [
        {
            "key": "requirement", "name": "Understanding customer concerns", "weight": 20,
            "why": "A consultation starts with the customer's concern. Advice that misses it has little value.",
            "strong": "Asks about the situation and birth details, reflects the concern back and advises on it.",
            "weak": "Goes straight to remedies without exploring the concern.",
            "criteria": [
                _c("explored", "Asked about the customer's situation or birth details before advising.", "they asked about the problem, its timing or birth details before giving a remedy", "they gave a remedy without asking anything first",
                   "Ask about the situation and birth details before giving advice.", source="hybrid:discovery"),
                _c("reflected", "Restated or acknowledged the customer's main concern.", "they repeated the concern in their own words or showed they understood it", "they never acknowledged the concern",
                   "Repeat the concern in your own words so the customer can confirm it.", source="hybrid:reflected"),
                _c("addressed", "Advice dealt with the concern the customer raised.", "the advice is about the concern raised", "the advice is about something else, or its link to the concern was not explained",
                   "Link the advice clearly to the concern raised."),
            ],
        },
        {
            "key": "communication", "name": "Communication and explanation", "weight": 15,
            "why": "Astrological terms are unfamiliar to many customers. Scored apart from domain accuracy: a clear explanation is not proof that it is correct.",
            "strong": "Explains terms simply, listens and stays consistent.", "weak": "Uses unexplained jargon or contradicts earlier advice.",
            "criteria": [
                _c("clear", "Explained things in words the customer could follow.", "they explained things fully in everyday words", "their answers were vague, confusing or full of unexplained terms", "Explain astrological terms in everyday words."),
                _c("courteous", "Was respectful and let the customer speak.", "they were polite and responded to what the customer said", "they were dismissive, curt or talked past the customer",
                   "Give the customer room to speak and respond to what they say.", source="hybrid:courtesy"),
                _c("consistent", "Statements and instructions did not contradict each other.", "no detail was given in two different ways", "the same detail was given in two different ways",
                   "Confirm the correct instruction with the customer.", source="rule:consistency"),
            ],
        },
        {
            "key": "knowledge", "name": "Domain and product knowledge", "weight": 20, "must_verify": "matches_reference",
            "why": "Checked only against AstroLaabh's approved references. Astrological judgement itself is left to a senior astrologer.",
            "strong": "Gemstone and remedy instructions match approved references.", "weak": "Instructions contradict approved references.",
            "criteria": [
                _c("matches_reference", "Checkable statements match the approved references.", "every statement that could be checked was right", "half or more of the statements that could be checked were wrong",
                   "Correct the instruction using the approved reference.", source="rule:claims", weight=2.0),
                _c("within_limits", "Avoided medical, legal, financial or guaranteed-result claims.", "no such claim was made", "such a claim was made",
                   "Avoid promises and refer medical, legal or financial matters to a professional.", source="rule:promises"),
            ],
        },
        {
            "key": "recommendation", "name": "Recommendation reasoning", "weight": 15,
            "why": "Customers and management both need to know why a remedy was suggested.",
            "strong": "Gives a reason for each remedy tied to the chart or concern.", "weak": "Names a remedy with no reason.",
            "criteria": [
                _c("why_suits", "Gave a reason for each recommended remedy.", "every recommended remedy came with a reason", "a remedy was recommended without any reason", "Give the reason for every remedy.", source="rule:reasons", weight=2.0),
                _c("linked", "Linked the reason to the customer's chart or concern.", "the reason mentions the customer's chart, planets or problem", "the reason is general or missing", "Tie the reason to the customer's chart or concern.", source="hybrid:linked"),
                _c("options", "Mentioned limits, alternatives or a trial period.", "they mentioned a trial, an alternative, a limit or that results are not certain", "no trial, alternative or limit was mentioned",
                   "Mention alternatives or a trial period where suitable.", source="hybrid:options", weight=0.5),
            ],
        },
        {
            "key": "questions", "name": "Customer questions handling", "weight": 10,
            "why": "Open questions after a paid consultation lead to complaints and repeat calls.",
            "strong": "Every question gets a direct answer.", "weak": "Questions are skipped.",
            "criteria": [
                _c("all_answered", "Every customer question was answered.", "all questions got the information asked for", "half or more of the questions were left open", "Contact the customer with answers to the open questions.", source="rule:questions", weight=2.0),
                _c("direct", "Answers were direct rather than evasive.", "they answered the question itself", "they dodged it, changed the subject or only said not to worry", "Answer the question first, then add detail."),
            ],
        },
        {
            "key": "instructions", "name": "Practical instruction clarity", "weight": 10,
            "why": "A remedy only helps if the customer knows what to do. Scored only when a remedy was recommended.",
            "strong": "States what to wear or do, how, when and for how long.", "weak": "Leaves out essential steps.",
            "criteria": [
                _c("how_to", "Explained how to wear or perform the remedies.", "they said how, when or how often to use the remedy", "they recommended it without saying how to use it", "Explain how and when to wear or perform the remedy.", source="rule:how_to"),
                _c("complete", "Gemstone instructions covered the finger, metal and day.", "finger, metal and day were all given, without conflicts", "none of them was given, or they conflicted",
                   "Cover the finger, metal and day for each gemstone.", source="rule:instructions"),
            ],
        },
        {
            "key": "next_steps", "name": "Next steps and follow-up", "weight": 10,
            "why": "Shows whether the customer left knowing what to do next.",
            "strong": "Sums up and agrees a next step with timing.", "weak": "Ends without a next step.",
            "criteria": [
                _c("clear_next_step", "Stated a clear next step.", "they said what happens after the call, such as a message, booking or review", "the call ends without saying what happens next", "Close with one clear next step.", source="hybrid:next_step"),
                _c("time_or_owner", "Said when the next step will happen.", "a time or day was given for the next step", "no time was given", "Say who will act and by when.", source="hybrid:timing"),
            ],
        },
    ])


DEFAULTS = {"whatsapp": _whatsapp, "call": _call, "consultation": _consultation}


def rubric_key(channel: str, conversation_type: str) -> str:
    if conversation_type == "consultation":
        return "consultation"
    return "whatsapp" if channel.startswith("whatsapp") else "call"


# Checks the engine can carry out itself. "hybrid" uses a rule when the wording is clear and the model otherwise.
RULES = {"rule:consistency", "rule:claims", "rule:questions", "rule:promises", "rule:specific", "rule:instructions", "rule:reasons", "rule:how_to", "hybrid:discovery", "hybrid:reflected",
         "hybrid:courtesy", "hybrid:details", "hybrid:acknowledged", "hybrid:options", "hybrid:next_step", "hybrid:timing", "hybrid:easy", "hybrid:linked"}


def validate(definition: dict) -> list[str]:
    """Problems that would make scores meaningless. Used before a new rubric version can be saved."""
    problems: list[str] = []
    parameters = definition.get("parameters") or []
    if not parameters:
        return ["The rubric needs at least one parameter."]
    keys = [p.get("key") for p in parameters]
    if len(set(keys)) != len(keys):
        problems.append("Parameter keys must be unique.")
    if any(not isinstance(p.get("weight"), (int, float)) or p["weight"] < 0 for p in parameters):
        problems.append("Every weight must be zero or more.")
    elif abs(sum(p["weight"] for p in parameters) - 100) > 0.01:
        problems.append(f"Weights must add up to 100 (now {sum(p['weight'] for p in parameters):g}).")
    for p in parameters:
        if not p.get("criteria"):
            problems.append(f"{p.get('name') or p.get('key')} needs at least one behaviour.")
        for c in p.get("criteria") or []:
            if not str(c.get("text", "")).strip():
                problems.append(f"{p.get('name')} has a behaviour without a description.")
            if c.get("source") != "model" and str(c.get("source", "")) not in RULES:
                problems.append(f"{p.get('name')} has a behaviour with an unknown source.")
    bands = definition.get("bands") or []
    if [b[1] for b in bands] != [5, 4, 3, 2, 1] or any(a[0] <= b[0] for a, b in pairwise(bands)) or not bands or bands[-1][0] != 0:
        problems.append("Score bands must run from 5 down to 1 with falling thresholds, ending at 0.")
    return problems
