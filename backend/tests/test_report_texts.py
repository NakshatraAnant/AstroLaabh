"""What people read in the reports. Every test here stands for a fault that was found by reading finished reports of the sample data."""
from __future__ import annotations

import io
import json
import re
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.core.clock import india
from app.core.config import PROJECT_ROOT
from app.domain import language, rubrics, scoring
from app.domain.wording import neutral, short
from app.quality.reference import sample_knowledge
from app.services import analysis, consultation, pdf, reports, speakers
from app.services.prompts import Line

NO_LINKS = SimpleNamespace(products={})


def talk(*said: tuple[str, str], spoken: bool = True) -> list[Line]:
    return [Line(f"M{n}", role, text, start_ms=n * 5000 if spoken else None) for n, (role, text) in enumerate(said, 1)]


def summary(lines: list[Line], mantras=None, **facts) -> dict:
    return consultation.customer_report(facts, consultation.find_remedies(lines, None, mantras), lines, NO_LINKS, [])


def printed(data: bytes) -> str:
    import pypdfium2 as pdfium

    return " ".join(" ".join(page.get_textpage().get_text_range() for page in pdfium.PdfDocument(io.BytesIO(data))).split())


@pytest.fixture(scope="module")
def approved() -> list[str]:
    return consultation.approved_mantras(sample_knowledge())


# ---------------------------------------------------------------- names

@pytest.mark.parametrize("label", ["Unknown", "Speaker 2", "SPEAKER_01", "Speaker B", "Customer", "Customer 1", "Guest", "Host", "You", "+91 98765 43210", "someone@example.com", "AstroLaabh Support", "", None])
def test_nobody_is_greeted_by_a_label(label):
    assert speakers.real_name(label) is None


@pytest.mark.parametrize(("label", "name"), [("Anita Verma", "Anita Verma"), ("  Acharya   Dev ", "Acharya Dev"), ("Riya AstroLaabh", "Riya"), ("अनीता", "अनीता"), ("Usha", "Usha"), ("Personal", "Personal")])
def test_real_names_stay(label, name):
    assert speakers.real_name(label) == name


# ---------------------------------------------------------------- the first sentence for the customer

SAID = ["My husband has a loan and his health worries me.", "I also want to know about my career."]


@pytest.mark.parametrize(("text", "fine"), [
    ("You came to talk about your husband's loan and his health.", True),
    ("You came to talk about whether your husband will get well.", True),
    ("You came to talk about your loan, which will be gone by next August.", False),  # a promise of the astrologer
    ("You came to talk about your career. You will surely be promoted.", False),
    ("You came to talk about an emerald for your health.", False),
    ("You came to talk about wearing a ring on the little finger.", False),
    ("You came to talk about your career since 12 years.", False),  # nobody said that
])
def test_the_overview_says_why_the_customer_came_and_nothing_else(text, fine):
    assert consultation.allowed_overview(text, SAID) is fine


def test_the_internal_summary_never_reaches_the_customer():
    lines = talk(("customer", "I worry about my job."), ("team", "You should wear a yellow sapphire in gold on the index finger."), ("team", "Then you will surely get the promotion by March."))
    r = summary(lines, summary="The astrologer promised a promotion by March.", overview="You came to talk about your job.", observations=[{"text": "Your Jupiter is weak.", "refs": ["M2"]}, {"text": "You will surely get the promotion by March.", "refs": ["M3"]}])
    assert r["overview"] == "You came to talk about your job. Your astrologer recommended Yellow Sapphire (Pukhraj). You find the details below."
    assert [o["text"] for o in r["observations"]] == ["Your Jupiter is weak."]
    assert not consultation.unsupported_details(r["overview"], [l.text for l in lines])


def test_the_overview_needs_no_change_when_a_remedy_is_taken_out():
    lines = talk(("team", "Wear a yellow sapphire. Chant Om Namah Shivaya eleven times. Donate chana dal on Thursdays."))
    assert summary(lines)["overview"] == "Your astrologer recommended Yellow Sapphire (Pukhraj) and other remedies. You find the details below."  # no number that could become wrong
    assert summary(talk(("team", "Chant Om Namah Shivaya eleven times.")))["overview"] == "Your astrologer recommended a remedy. You find the details below."


def test_a_promise_in_the_text_is_pointed_out_before_approval():
    lines = talk(("team", "You will surely get the promotion by March, I guarantee it."))
    checks = consultation.review_checks({"overview": "You will surely get the promotion by March, I guarantee it."}, lines, [])
    assert [c["code"] for c in checks if c["severity"] == "confirm"] == ["promise"]


# ---------------------------------------------------------------- mantras

@pytest.mark.parametrize(("heard", "name", "open_words"), [
    ("Say Om bum buddhai namah one hundred and eight times.", "Om Bum Budhaya Namah", False),  # every word fits an approved one
    ("Chant Om Namah Shivaya eleven times.", "Om Namah Shivaya", False),  # words that every mantra uses
    ("Chant on brn brhaspatiya nama one hundred and eight times on Thursdays.", consultation.MANTRA_OPEN, True),
    ("Chant om bhran bhi hospitiy namo, 108 times.", consultation.MANTRA_OPEN, True),
    ("Say the mantra of Mercury one hundred and eight times.", consultation.MANTRA_OPEN, True),
    ("Budh ka mantra japiye, roz subah.", consultation.MANTRA_OPEN, True),
])
def test_a_mantra_is_shown_correctly_or_left_open(approved, heard, name, open_words):
    lines = talk(("team", heard))
    [found] = consultation.find_remedies(lines, None, approved)
    assert (found.name, found.status, bool(found.heard)) == (name, "recommended", open_words)
    r = consultation.customer_report({}, [found], lines, NO_LINKS, [])
    assert [p["name"] for p in r["mantras_rituals"]] == [name] and bool(r["clarifications"]) is open_words
    codes = {c["code"] for c in consultation.review_checks(r, lines, [], [found.as_dict()])}
    assert ("mantra_words" in codes) is open_words


def test_a_typed_mantra_stays_as_it_was_written(approved):
    [found] = consultation.find_remedies(talk(("team", "Please chant Om Hraum Xyzaya Namah 11 times."), spoken=False), None, approved)
    assert found.name == "Om Hraum Xyzaya Namah" and found.heard is None


def test_the_same_mantra_is_listed_once(approved):
    lines = talk(("team", "Give green fodder to a cow on Wednesdays, and say the mantra of Mercury."), ("customer", "Is there a mantra?"), ("team", "Yes. Say Om Bum Budhaya Namah one hundred and eight times."), ("team", "Om bum buddhe a nama. Slowly, one hundred and eight times."))
    assert [r.name for r in consultation.find_remedies(lines, None, approved) if r.type == "mantra"] == ["Om Bum Budhaya Namah"]


def test_talking_about_a_mantra_is_no_recommendation(approved):
    lines = talk(("team", "We say Om Namah Shivaya in our temple."), ("team", "Our team will send you the mantra in writing."))
    assert [r.status for r in consultation.find_remedies(lines, None, approved)] == ["only_discussed"]


# ---------------------------------------------------------------- what was not understood

def test_wearing_instructions_without_a_stone_are_not_lost():
    lines = talk(("team", "Wear it in gold on the index finger, on a Thursday morning."))
    r = summary(lines)
    assert r["gemstones"] == [] and [c["about"] for c in r["clarifications"]] == ["gemstones"]
    assert "in gold, on the index finger" in r["clarifications"][0]["text"]
    assert reports.NOT_CLEAR in reports.customer_text(r) and reports.NOT_GIVEN not in reports.customer_text(r)
    assert reports.NOT_CLEAR in printed(pdf.customer(r))
    flagged = analysis.analyse(lines, "consultation", rubrics.DEFAULTS["consultation"](), sample_knowledge(), use_model=False).findings
    assert "instruction_without_gemstone" in {f.kind for f in flagged}


def test_a_rudraksha_is_not_a_missing_stone():
    assert consultation.without_stone(talk(("team", "Wear the rudraksha in silver on your right hand."))) is None


def test_an_unclear_passage_is_pointed_out_before_approval():
    lines = talk(("customer", "Which stone should I wear?"), ("team", "You should wear a [unclear speech] stone."), ("customer", "[unclear speech]"))
    lines[1].flags = ["unclear"]
    r = summary(lines)
    assert r["overview"] == "" and [c["about"] for c in r["clarifications"]] == ["gemstones"]
    [check] = [c for c in consultation.review_checks(r, lines, []) if c["code"] == "unclear_passages"]
    assert check["severity"] == "confirm" and "(M2)" in check["message"]  # what the customer said is not advice


def test_a_question_that_cannot_be_read_is_unclear_not_unanswered():
    draft = analysis.analyse(talk(("customer", "Kya [unclear speech]?"), ("team", "Main aapko kal batata hoon.")), "consultation", rubrics.DEFAULTS["consultation"](), sample_knowledge(), use_model=False)
    assert [q.status for q in draft.questions] in ([], ["unclear"])
    assert not any(f.kind == "unanswered_question" for f in draft.findings)


def test_hardly_readable_material_gives_no_poor_marks():
    definition = next(p for p in rubrics.DEFAULTS["whatsapp"]()["parameters"] if p["key"] == "communication")
    results = [scoring.CriterionResult(c["key"], c["text"], "no", ["M1"], "", "rule", float(c["weight"]), c["improve"], 0.9) for c in definition["criteria"]]
    clear, unclear = (scoring.score_parameter(definition, results, rubrics.DEFAULTS["whatsapp"](), incomplete_input=False, readable=share) for share in (0.9, 0.4))
    assert (clear.status, clear.score) == ("assessed", 1)
    assert (unclear.status, unclear.score, unclear.improvement, unclear.explanation) == ("insufficient_context", None, None, scoring.TOO_UNCLEAR)


def test_a_chat_that_has_just_begun_lacks_no_next_step():
    draft = analysis.analyse(talk(("customer", "Hello"), ("team", "Namaste! How can I help you today?"), spoken=False), "sales", rubrics.DEFAULTS["whatsapp"](), sample_knowledge(), use_model=False)
    steps = next(p for p in draft.parameters if p.key == "next_steps")
    assert steps.status != "assessed" and {c.verdict for c in steps.criteria} == {"not_observable"}


# ---------------------------------------------------------------- promises, suggestions and follow-ups

@pytest.mark.parametrize(("said", "promised"), [
    ("Our team will send you the price by tomorrow.", True), ("Someone from our office will call you.", True), ("Hamari team aapko photo bhej degi.", True), ("I will share the certificate.", True),
    ("Will your team send me the price?", False), ("Your husband will get a new job.", False), ("Please send us the photo.", False),
])
def test_what_the_team_will_do_is_a_commitment(said, promised):
    assert language.is_commitment(said) is promised


@pytest.mark.parametrize(("said", "suggests"), [
    ("I recommend a yellow sapphire.", True), ("Has an astrologer suggested the weight?", False), ("Please tell me the weight your astrologer suggested.", False), ("Main aapko pukhraj suggest karta hoon.", True),
])
def test_asking_what_somebody_suggested_is_no_recommendation(said, suggests):
    assert language.recommends(said) is suggests


def test_follow_ups_come_from_the_teams_own_promises():
    lines = talk(("customer", "Emerald 5 ratti ka price kya hai?"), ("team", "Please take the stone from our shop today."), ("team", "Our team will send you the price by tomorrow evening."), spoken=False)
    draft = analysis.analyse(lines, "sales", rubrics.DEFAULTS["whatsapp"](), sample_knowledge(), use_model=False)
    promised = [f for f in draft.follow_ups if f.kind == "keep_promise"]
    assert [f.refs for f in promised] == [["M3"]]


# ---------------------------------------------------------------- wording

def test_the_same_point_is_listed_once_with_both_places():
    points: list[dict] = []
    for n, text in enumerate(("no promotion for 4 years", "No promotion for four years at work", "Daughter's wedding is delayed", "Daughter freezes in exams", "Budget is ₹20,000", "Budget is ₹30,000"), 1):
        analysis._new_point(points, text, [f"M{n}"])
    assert [(p["text"], p["refs"]) for p in points] == [("No promotion for four years at work", ["M1", "M2"]), ("Daughter's wedding is delayed", ["M3"]), ("Daughter freezes in exams", ["M4"]), ("Budget is ₹20,000", ["M5"]), ("Budget is ₹30,000", ["M6"])]


@pytest.mark.parametrize(("written", "shown"), [
    ("A yellow sapphire for his husband", "A yellow sapphire for their husband"),
    ("She wants to buy an emerald and asks for a certificate.", "They want to buy an emerald and asks for a certificate."),
    ("The team told her that the stone costs ₹18,000.", "The team told them that the stone costs ₹18,000."),
    ("The customer's daughter is in the tenth class. She freezes in exams.", "The customer's daughter is in the tenth class. She freezes in exams."),
    ("The customer's father has diabetes. His doctor increased the dose.", "The customer's father has diabetes. His doctor increased the dose."),
    ("Her budget is ₹20,000.", "Their budget is ₹20,000."),
    ("The other theme was there.", "The other theme was there."),
])
def test_the_ai_does_not_guess_whether_a_customer_is_a_man_or_a_woman(written, shown):
    assert neutral(written) == shown


def test_long_texts_end_between_two_words():
    assert short("one two three four", 12) == "one two…" and short("one two", 12) == "one two"


# ---------------------------------------------------------------- the PDF

def card(**changes) -> dict:
    """The smallest internal report that can be printed."""
    score = {"id": "1", "key": "requirement", "name": "Requirement understanding", "weight": 20.0, "status": "assessed", "status_label": "Assessed", "score": 4, "score_label": "Good", "ai_score": 5, "corrected": True, "correction_reason": "The budget was only asked after an hour.",
             "explanation": "Excellent: 3 of 3 behaviours were shown.", "improvement": None, "behaviours": [], "evidence": [{"ref": "M1", "quote": "word " * 80, "role": "customer", "time": None}]}
    made = {"rubric": "WhatsApp, version 1", "model": None, "prompt_version": "test", "knowledge": []}
    return {"title": "Chat after the festival", "type": "sales", "type_label": "Sales", "channel_label": "WhatsApp chat export", "staff": None, "staff_confirmed": False, "customer": None, "occurred_at": "2026-12-24T20:45:00+00:00", "is_demo": False, "summary": "", "sections": [],
            "analysis": {"overall_score": 80.0, "evidence_coverage": 85.0, "score_note": None, "attention_reasons": [], "scores": [score], "claims": [], "findings": [], "limits": [], "revision": 1, "created_at": "2026-12-24T20:45:00+00:00", "produced_by": made}, **changes}


def test_the_internal_pdf_reads_correctly():
    text = printed(pdf.internal(card()))
    assert "Chat after the festival" in text  # joined letters such as "ft" and "fi" must survive copying
    assert "25 Dec 2026, 2:15 AM IST" in text  # India, not the clock of the server
    assert "Changed by a reviewer. The budget was only asked after an hour. The AI had given 5 of 5: Excellent" in text
    assert re.search(r"word word…”", text)  # a long quote is cut between two words, visibly


def test_days_are_indian_days():
    assert india(datetime(2026, 12, 24, 20, 45, tzinfo=UTC)).strftime("%d %H:%M") == "25 02:15"


# ---------------------------------------------------------------- the long consultation

def test_no_sample_consultation_puts_its_summary_or_a_label_into_the_customers_text():
    """All labelled consultations, with fixed rules: names, promises and internal words are checked as the approver would see them."""
    base = sample_knowledge()
    for path in sorted((PROJECT_ROOT / "datasets/calls").glob("*.json")):
        case = json.loads(path.read_text("utf-8"))
        if case.get("type") != "consultation":
            continue
        lines = [Line(x["ref"], x["role"], x["text"], start_ms=1000 * n) for n, x in enumerate(case["messages"])]
        draft = analysis.analyse(lines, "consultation", rubrics.DEFAULTS["consultation"](), base, use_model=False)
        found = consultation.review_checks(draft.customer_report, lines, [], [r.as_dict() for r in draft.remedies])
        assert not [c for c in found if c["code"] in ("promise", "internal_information", "not_in_transcript")], path.name
