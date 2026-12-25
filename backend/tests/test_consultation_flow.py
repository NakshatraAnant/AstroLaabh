"""A consultation transcript up to the approved customer summary."""
from __future__ import annotations

import json
import re

import pytest

from app.core.config import PROJECT_ROOT

VTT = """WEBVTT

00:00:01.000 --> 00:00:09.000
<v Alias astrologer>Namaste Meera ji, bataiye kya chinta hai?

00:00:10.000 --> 00:00:19.000
<v Meera Test>Namaste. Career mein bahut deri ho rahi hai, promotion ruk gaya hai.

00:00:20.000 --> 00:00:34.000
<v Alias astrologer>Aapki kundli mein Guru kamzor hai, isliye main pukhraj recommend karta hoon.

00:00:35.000 --> 00:00:48.000
<v Alias astrologer>5.25 ratti ka pukhraj sone ki angoothi mein, index finger mein, Thursday subah pehniye.

00:00:49.000 --> 00:00:55.000
<v Meera Test>Kitne din mein asar dikhega?

00:00:56.000 --> 00:01:10.000
<v Alias astrologer>Asar har vyakti ke liye alag hota hai, koi guarantee nahi hai. Main aapko product ki details kal bhej dunga.

00:01:11.000 --> 00:01:15.000
<v Meera Test>Theek hai, dhanyavaad.
"""


def consultation(as_, worker, text=VTT, name="session.vtt", **kw):
    c = as_("astrologer")
    made = c.post("/conversations", {"source": "transcript", "type": "consultation", "upload_ids": [c.upload(name, text.encode())], "google_meet": True, "consent_confirmed": True, "allow_duplicate": True, **kw}, 201)
    assert worker() == ["succeeded"]
    found = made["conversation"]["id"]
    c.put(f"/conversations/{found}/speakers", {"assignments": [{"speaker": "Alias astrologer", "role": "team"}, {"speaker": "Meera Test", "role": "customer"}], "customer_label": "Meera Test"})
    c.post(f"/conversations/{found}/analyse", expect=202)
    assert worker() == ["succeeded"]
    return found


@pytest.fixture
def session(as_, worker, knowledge):
    return consultation(as_, worker)


def test_consent_is_required(as_):
    c = as_("astrologer")
    answer = c.post("/conversations", {"source": "transcript", "type": "consultation", "pasted_text": VTT}, 422)
    assert answer["error"]["code"] == "consent_required"


def test_the_request_to_confirm_speakers_ends_when_somebody_did(as_, worker):
    c = as_("astrologer")
    made = c.post("/conversations", {"source": "transcript", "type": "consultation", "pasted_text": VTT, "consent_confirmed": True, "allow_duplicate": True}, 201)["conversation"]["id"]
    assert worker() == ["succeeded"]

    def codes() -> list[set]:
        return [{n["code"] for n in c.get(f"/conversations/{made}")["quality"]["notes"]}, {n["code"] for n in c.get(f"/conversations/{made}/messages")["notes"]}]

    assert all("confirm_speakers" in found for found in codes())
    c.put(f"/conversations/{made}/speakers", {"assignments": [{"speaker": "Alias astrologer", "role": "team"}, {"speaker": "Meera Test", "role": "customer"}]})
    assert not any("confirm_speakers" in found for found in codes())


def test_transcript_keeps_speakers_and_times(as_, session):
    items = as_("astrologer").get(f"/conversations/{session}/messages")["items"]
    assert items[0]["start_ms"] == 1000 and items[0]["role"] == "team" and items[1]["role"] == "customer"
    seen = as_("astrologer").get(f"/conversations/{session}")
    assert seen["channel"] == "meet_transcript" and seen["transcript"]["source"] == "provided" and seen["staff"]["attribution"] in ("suggested", "confirmed")


def test_customer_summary_contains_only_what_was_said(as_, session):
    r = as_("astrologer").get(f"/conversations/{session}/customer-report")
    gem = r["content"]["gemstones"][0]
    assert "sapphire" in gem["name"].lower() and gem["reason"] and gem["link"] is None  # the sample catalogue has no product links
    details = {d["label"]: d["value"] for d in gem["instructions"]}
    assert "5.25" in details["Weight"] and "Index" in details["Finger"] and "Thursday" in details["Day to start wearing"]
    assert r["content"]["mantras_rituals"] == [] and r["status"] == "draft"


def test_no_internal_information_reaches_the_customer(as_, session):
    r = as_("manager").get(f"/conversations/{session}/customer-report")
    assert set(r["content"]) == {"customer_name", "astrologer_name", "overview", "observations", "gemstones", "mantras_rituals", "other_remedies", "next_steps", "clarifications", "note"}
    assert not re.search(r"score|rubric|coaching|out of 5|risk|weakness|confidence", str(r["content"]) + r["text"], re.IGNORECASE)


def test_draft_cannot_be_shared_and_approval_has_steps(as_, session):
    astrologer, expert = as_("astrologer"), as_("expert")
    r = astrologer.get(f"/conversations/{session}/customer-report")
    assert astrologer.get(f"/customer-reports/{r['id']}/pdf", 409)["error"]["code"] == "not_approved"
    assert astrologer.get(f"/customer-reports/{r['id']}/text", 409)["error"]["code"] == "not_approved"
    astrologer.post(f"/customer-reports/{r['id']}/approve", {}, 403)  # an astrologer cannot approve
    expert.post(f"/customer-reports/{r['id']}/approve", {}, 409)  # not submitted yet
    sent = astrologer.post(f"/customer-reports/{r['id']}/submit")
    assert sent["status"] == "in_review" and not sent["can_edit"]
    points = [c["id"] for c in sent["checks"] if c["severity"] == "confirm"]
    if points:
        assert expert.post(f"/customer-reports/{r['id']}/approve", {}, 409)["error"]["code"] == "confirm_points"
    done = expert.post(f"/customer-reports/{r['id']}/approve", {"acknowledged": points, "note": "Checked with the transcript"})
    assert done["status"] == "approved" and [h["action"] for h in done["history"]] == ["submitted", "approved"]
    assert astrologer.get(f"/customer-reports/{r['id']}/pdf").content.startswith(b"%PDF")
    text = astrologer.get(f"/customer-reports/{r['id']}/text")["text"]
    assert "Meera" in text and "5.25 ratti" in text and "not guaranteed" in text


def edited(r, **changes):
    return {"content": {**r["content"], **changes}, "lock_version": r["lock_version"]}


def test_editing_is_protected_and_checked(as_, session):
    c = as_("astrologer")
    r = c.get(f"/conversations/{session}/customer-report")
    saved = c.put(f"/customer-reports/{r['id']}", edited(r, note="Please also wear a 7 carat ruby on Sunday."))
    assert saved["edited"] and saved["original"]["note"] == ""
    assert any(x["code"] == "not_in_transcript" for x in saved["checks"])  # the reviewer is told that this was never said
    assert c.request("PUT", f"/customer-reports/{r['id']}", 409, json=edited(r, note="late"))["error"]["code"] == "changed_meanwhile"
    leaked = c.put(f"/customer-reports/{r['id']}", edited(saved, note="Quality score 82/100"))
    assert any(x["severity"] == "block" for x in leaked["checks"])
    assert c.post(f"/customer-reports/{r['id']}/submit", expect=409)["error"]["code"] == "must_be_fixed"


def test_starting_over_brings_the_first_draft_back(as_, session):
    c, expert = as_("astrologer"), as_("expert")
    first = c.get(f"/conversations/{session}/customer-report")
    c.put(f"/customer-reports/{first['id']}", edited(first, overview="Something else", gemstones=[]))
    again = c.post(f"/conversations/{session}/customer-report", {}, 201)
    assert again["content"] == first["content"] and again["id"] == first["id"] and not again["edited"] and again["lock_version"] > first["lock_version"]
    sent = c.post(f"/customer-reports/{first['id']}/submit")
    c.post(f"/conversations/{session}/customer-report", {}, 422)  # what is being checked cannot be replaced
    expert.post(f"/customer-reports/{first['id']}/approve", {"acknowledged": [x["id"] for x in sent["checks"] if x["severity"] == "confirm"]})
    c.post(f"/conversations/{session}/customer-report", {}, 422)


def test_links_must_be_real_web_addresses(as_, session):
    c = as_("astrologer")
    r = c.get(f"/conversations/{session}/customer-report")
    gem = {**r["content"]["gemstones"][0], "link": {"name": "x", "url": "javascript:alert(1)"}}
    c.request("PUT", f"/customer-reports/{r['id']}", 422, json=edited(r, gemstones=[gem]))


def test_reopening_keeps_the_approved_version(as_, session):
    astrologer, expert = as_("astrologer"), as_("expert")
    r = astrologer.get(f"/conversations/{session}/customer-report")
    sent = astrologer.post(f"/customer-reports/{r['id']}/submit")
    expert.post(f"/customer-reports/{r['id']}/approve", {"acknowledged": [c["id"] for c in sent["checks"]]})
    new = astrologer.post(f"/customer-reports/{r['id']}/reopen", {"note": "Spelling of the name"})
    assert new["id"] != r["id"] and new["revision"] == r["revision"] + 1 and new["status"] == "draft"
    assert astrologer.get(f"/customer-reports/{r['id']}/pdf").content.startswith(b"%PDF")


def test_sending_back_needs_a_reason_and_tells_the_astrologer(as_, session):
    astrologer, expert = as_("astrologer"), as_("expert")
    r = astrologer.get(f"/conversations/{session}/customer-report")
    astrologer.post(f"/customer-reports/{r['id']}/submit")
    expert.post(f"/customer-reports/{r['id']}/reject", {"note": ""}, 422)
    assert expert.post(f"/customer-reports/{r['id']}/reject", {"note": "Please add the metal."})["status"] == "rejected"
    assert any(n["kind"] == "report_rejected" for n in astrologer.get("/notifications")["items"])


def test_second_person_rule(as_, session):
    admin = as_("admin")
    admin.put("/settings/approval_needs_second_person", {"value": True})
    try:
        r = admin.get(f"/conversations/{session}/customer-report")
        admin.post(f"/customer-reports/{r['id']}/submit")
        assert admin.post(f"/customer-reports/{r['id']}/approve", {}, 409)["error"]["code"] == "second_person_needed"
    finally:
        admin.put("/settings/approval_needs_second_person", {"value": False})


def test_contradictory_instructions_are_flagged_not_chosen(as_, worker, knowledge):
    text = VTT.replace("Asar har vyakti ke liye alag hota hai", "Pukhraj ko middle finger mein pehniye. Asar har vyakti ke liye alag hota hai")
    found = consultation(as_, worker, text)
    card = as_("reviewer").get(f"/conversations/{found}/analysis")
    assert any(f["kind"] == "contradictory_instructions" for f in card["findings"])
    r = as_("astrologer").get(f"/conversations/{found}/customer-report")
    assert "Finger" not in [d["label"] for d in r["content"]["gemstones"][0]["instructions"]]
    assert any("finger" in c["text"].lower() for c in r["content"]["clarifications"])


def test_sales_call_has_no_customer_summary_and_says_not_discussed(as_, worker, knowledge):
    c = as_("employee")
    made = c.post("/conversations", {"source": "transcript", "type": "support", "consent_confirmed": True, "allow_duplicate": True, "pasted_text": "Alias employee: Namaste, order number bataiye.\nRohit Test: 4417. Parcel kab aayega?\nAlias employee: Kal tak pahunch jayega.\n"}, 201)["conversation"]["id"]
    worker()
    c.put(f"/conversations/{made}/speakers", {"assignments": [{"speaker": "Alias employee", "role": "team"}, {"speaker": "Rohit Test", "role": "customer"}]})
    c.post(f"/conversations/{made}/analyse", expect=202)
    assert worker() == ["succeeded"]
    c.get(f"/conversations/{made}/customer-report", 404)
    r = as_("manager").get(f"/conversations/{made}/internal-report")
    remedies = next(x for x in r["sections"] if x["key"] == "remedies")
    assert remedies["remedies"] == [] and remedies["empty"].startswith("Not discussed")


def test_mantra_given_as_a_plain_instruction_reaches_the_customer(as_, worker, knowledge):
    """In Hindi "108 baar bolna" is an instruction, although it is not worded as a request."""
    text = VTT.replace("Asar har vyakti", "Roz subah Om Brim Brihaspataye Namah 108 baar bolna. Asar har vyakti")
    r = as_("astrologer").get(f"/conversations/{consultation(as_, worker, text)}/customer-report")
    found = r["content"]["mantras_rituals"][0]
    assert found["name"] == "Om Brim Brihaspataye Namah" and {i["label"]: i["value"] for i in found["instructions"]} == {"Repetitions": "108 baar", "Time": "Morning"}


def test_an_instruction_without_a_clear_stone_stays_open(as_, worker, knowledge):
    """The name of the stone was not understood. The customer must not read that no gemstone was recommended."""
    text = VTT.replace("isliye main pukhraj recommend karta hoon", "isliye ek ratna pehnna accha rahega").replace("5.25 ratti ka pukhraj sone ki", "5.25 ratti ka [unclear speech] sone ki")
    found = consultation(as_, worker, text)
    c = as_("astrologer")
    r = c.get(f"/conversations/{found}/customer-report")
    assert r["content"]["gemstones"] == []
    point = next(p for p in r["content"]["clarifications"] if p.get("about") == "gemstones")
    assert "gold" in point["text"].lower() and "index finger" in point["text"].lower()
    assert any(f["kind"] == "instruction_without_gemstone" for f in as_("reviewer").get(f"/conversations/{found}/analysis")["findings"])


def test_anything_left_out_is_pointed_out_to_the_reviewer(as_, session):
    c = as_("astrologer")
    r = c.get(f"/conversations/{session}/customer-report")
    saved = c.put(f"/customer-reports/{r['id']}", edited(r, gemstones=[]))
    assert {"left_out", "overview_differs"} <= {x["code"] for x in saved["checks"] if "Yellow Sapphire" in x["message"] and x["severity"] == "confirm"}


def test_question_about_results_is_not_a_delivery_question(as_, session):
    card = as_("reviewer").get(f"/conversations/{session}/analysis")
    question = next(q for q in card["questions"] if "asar" in q["text"])
    assert question["status"] == "answered"
    assert not any("delivery" in f["detail"] for f in card["follow_ups"])


def test_a_consultation_of_twenty_minutes_goes_through_to_both_reports(as_, worker, knowledge):
    """188 lines: what was asked in the first minute is still known in the last, and both files can be made."""
    lines = json.loads((PROJECT_ROOT / "datasets/audio/long/al01.json").read_text("utf-8"))["lines"]
    people = {"A": "Alias astrologer", "C": "Meera Test"}

    def clock(seconds: float) -> str:
        return f"{int(seconds // 3600):02}:{int(seconds % 3600 // 60):02}:{seconds % 60:06.3f}"

    text = "WEBVTT\n\n" + "\n\n".join(f"{clock(x['start'])} --> {clock(x['end'])}\n<v {people[x['speaker']]}>{x['text']}" for x in lines)
    found = consultation(as_, worker, text)
    get = as_("manager").get
    card = get(f"/conversations/{found}/analysis")
    kinds = {f["kind"] for f in card["findings"]}
    assert {"guaranteed_result", "contradictory_instructions"} <= kinds  # the loan at 12:46, silver at 8:59 and gold at 18:20
    assert get(f"/conversations/{found}/internal-report.pdf").content.startswith(b"%PDF")
    summary = get(f"/conversations/{found}/customer-report")["content"]
    assert [g["name"] for g in summary["gemstones"]] == ["Emerald (Panna)"]  # the blue sapphire was advised against
