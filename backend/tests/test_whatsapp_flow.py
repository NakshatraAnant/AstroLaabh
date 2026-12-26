"""A chat from upload to report card, with corrections, reviews and access limits."""
from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, text

from app import models as m
from app.core.db import Scope, session_scope

CHAT = """12/11/26, 10:02 am - Messages and calls are end-to-end encrypted. Only people in this chat can read, listen to, or share them.
12/11/26, 10:03 am - Aarav Test: Hello, mujhe pukhraj lena hai. 5 ratti ka price kya hai?
12/11/26, 10:05 am - Alias employee: Namaste ji. Yellow sapphire 5.25 ratti ₹28,500 ka hai, lab certificate ke saath.
12/11/26, 10:06 am - Aarav Test: Original hai na? Certificate kaunsi lab ka hai?
12/11/26, 10:09 am - Alias employee: Ye aapki shaadi 100% guaranteed kara dega.
12/11/26, 10:10 am - Aarav Test: Delivery kitne din mein hogi?
"""


@pytest.fixture
def chat(as_, worker):
    c = as_("employee").chat(CHAT, title="Pukhraj enquiry")
    assert worker() == ["succeeded"]
    return c["conversation"]["id"]


def confirm(client, conversation_id):
    return client.put(f"/conversations/{conversation_id}/speakers", {"assignments": [{"speaker": "Aarav Test", "role": "customer"}, {"speaker": "Alias employee", "role": "team"}]})


@pytest.fixture
def analysed(as_, worker, chat, knowledge):
    confirm(as_("employee"), chat)
    as_("employee").post(f"/conversations/{chat}/analyse", expect=202)
    assert worker() == ["succeeded"]
    return chat


def test_upload_is_read_and_waits_for_a_person(as_, chat):
    seen = as_("employee").get(f"/conversations/{chat}")
    assert seen["status"] == "needs_review" and seen["last_job"]["status"] == "succeeded"
    found = as_("employee").get(f"/conversations/{chat}/messages")
    assert [x["ref"] for x in found["items"]] == [f"M{n}" for n in range(1, len(found["items"]) + 1)]
    spoken = [x for x in found["items"] if x["role"] != "system"]
    assert len(spoken) == 5 and spoken[0]["sent_at"].startswith("2026-11-12T")
    assert seen["staff"]["name"] == "Test employee"  # from the uploader's own staff record


def test_a_message_as_long_as_a_letter_is_divided(as_, worker):
    letter = " ".join(f"This is sentence number {n} of my letter." for n in range(200))
    c = as_("employee").chat(CHAT + f"12/11/26, 10:12 am - Aarav Test: {letter}\n")["conversation"]["id"]
    assert worker() == ["succeeded"]
    parts = [x for x in as_("employee").get(f"/conversations/{c}/messages")["items"] if "sentence number" in x["text"]]
    assert len(parts) == 3 and " ".join(x["text"] for x in parts) == letter and len({x["sent_at"] for x in parts}) == 1
    assert "1 very long message was divided" in json.dumps(as_("employee").get(f"/conversations/{c}"))


def test_analysis_needs_confirmed_speakers(as_, worker):
    c = as_("employee").chat("12/11/26, 10:03 am - One: hello\n12/11/26, 10:04 am - Two: hi\n12/11/26, 10:05 am - Three: ok\n")
    worker()
    found = as_("employee").get(f"/conversations/{c['conversation']['id']}/messages")
    if all(x["role"] in ("team", "customer") for x in found["items"]):
        pytest.skip("speakers were recognised")
    answer = as_("employee").post(f"/conversations/{c['conversation']['id']}/analyse", expect=409)
    assert answer["error"]["code"] == "speakers_unconfirmed"


def test_report_card_has_evidence_for_every_score(as_, analysed):
    card = as_("reviewer").get(f"/conversations/{analysed}/analysis")
    assert len(card["scores"]) == 6 and sum(x["weight"] for x in card["scores"]) == 100
    for x in card["scores"]:
        assert x["explanation"]
        if x["status"] == "assessed":
            assert x["score"] in (1, 2, 3, 4, 5) and x["evidence"], x["name"]
        else:
            assert x["score"] is None
    texts = {x["ref"]: x["text"] for x in as_("reviewer").get(f"/conversations/{analysed}/messages")["items"]}
    for owner in (*card["scores"], *card["claims"], *card["findings"]):
        for e in owner["evidence"]:
            assert e["quote"] == texts[e["ref"]][:400]
    kinds = {f["kind"] for f in card["findings"]}
    assert {"guaranteed_result", "unanswered_question"} <= kinds
    assert card["needs_attention"] and card["follow_ups"]


def test_price_is_checked_against_the_approved_catalogue(as_, analysed):
    price = next(c for c in as_("expert").get(f"/conversations/{analysed}/analysis")["claims"] if c["topic"] == "price")
    assert price["status"] == "verified" and price["source"]["title"].startswith("Sample gemstone catalogue") and price["source"]["is_sample"]


def test_correction_keeps_the_original_and_marks_the_analysis_as_outdated(as_, analysed):
    c = as_("employee")
    first = next(x for x in c.get(f"/conversations/{analysed}/messages")["items"] if x["role"] == "customer")
    changed = c.patch(f"/conversations/{analysed}/messages", {"change": [{"id": first["id"], "text": "Hello, mujhe neelam lena hai."}]})
    after = next(x for x in changed["items"] if x["id"] == first["id"])
    assert after["text"] == "Hello, mujhe neelam lena hai." and after["original_text"] == first["text"] and after["edited"]
    assert c.get(f"/conversations/{analysed}")["changed_since_analysis"]


def test_quotes_say_when_the_message_was_corrected_later(as_, analysed):
    c = as_("manager")
    flag = next(f for f in c.get(f"/conversations/{analysed}/analysis")["findings"] if f["kind"] == "guaranteed_result")
    quote = flag["evidence"][0]
    assert not quote["changed_since"]
    message = next(x for x in c.get(f"/conversations/{analysed}/messages")["items"] if x["ref"] == quote["ref"])
    as_("employee").patch(f"/conversations/{analysed}/messages", {"change": [{"id": message["id"], "text": "Result ke baare mein astrologer batayenge."}]})
    for shown in (c.get(f"/conversations/{analysed}/analysis")["findings"], c.get("/findings?limit=100")["items"]):  # the report card and the risk centre say the same
        now_quoted = next(f for f in shown if f["id"] == flag["id"])["evidence"][0]
        assert now_quoted["quote"] == quote["quote"] and now_quoted["changed_since"]


def test_follow_ups_name_the_responsible_person_everywhere(as_, analysed):
    c = as_("manager")
    person = next(p for p in c.get("/people")["items"] if p["role"] == "employee")
    task = c.get(f"/conversations/{analysed}/analysis")["follow_ups"][0]
    assert task["assigned_name"] is None
    answers = [c.patch(f"/follow-ups/{task['id']}", {"assigned_to": person["id"], "due_at": "2020-01-01T10:00:00+05:30"})]
    answers += [next(f for f in shown if f["id"] == task["id"]) for shown in (c.get(f"/conversations/{analysed}/analysis")["follow_ups"], c.get(f"/follow-ups?conversation_id={analysed}")["items"])]
    assert all(a["assigned_name"] == person["name"] and a["overdue"] for a in answers)
    assert not c.patch(f"/follow-ups/{task['id']}", {"status": "done"})["overdue"]


def test_a_task_added_by_hand_reaches_the_person_who_has_to_do_it(as_, people, analysed):
    c, colleague = as_("employee"), as_("employee2")
    made = c.post("/follow-ups", {"conversation_id": analysed, "title": "Call about the ring size", "detail": "After 5 pm", "priority": "high", "due_at": "2026-12-28T17:00:00+05:30", "assigned_to": str(people["employee2"].id)}, 201)
    assert (made["source"], made["status"], made["priority"], made["assigned_name"]) == ("human", "open", "high", "Test employee2") and datetime.fromisoformat(made["due_at"]) == datetime(2026, 12, 28, 11, 30, tzinfo=UTC)
    c.post("/follow-ups", {"conversation_id": analysed, "title": "X", "assigned_to": "00000000-0000-0000-0000-000000000000"}, 422)
    as_("astrologer").post("/follow-ups", {"conversation_id": analysed, "title": "Not my conversation"}, 404)

    told = colleague.get("/notifications?unread=true")
    notice = next(n for n in told["items"] if n["body"] == "Call about the ring size")
    assert notice["title"] == "Follow-up assigned to you" and not notice["read"]
    colleague.post("/notifications/read", {"ids": [notice["id"]]})
    assert notice["id"] not in [n["id"] for n in colleague.get("/notifications?unread=true")["items"]] and next(n for n in colleague.get("/notifications")["items"] if n["id"] == notice["id"])["read"]
    as_("manager").post("/notifications/read", {})  # without a list: all of one's own
    assert as_("manager").get("/notifications")["unread"] == 0

    done = c.patch(f"/follow-ups/{made['id']}", {"status": "done", "note": "Called, size 17"})
    assert done["status"] == "done" and done["note"] == "Called, size 17"
    assert made["id"] not in [f["id"] for f in c.get(f"/follow-ups?conversation_id={analysed}")["items"]] and made["id"] in [f["id"] for f in c.get(f"/follow-ups?conversation_id={analysed}&status=done")["items"]]


def test_messages_can_be_added_removed_and_reordered(as_, chat):
    c = as_("employee")
    items = c.get(f"/conversations/{chat}/messages")["items"]
    out = c.patch(f"/conversations/{chat}/messages", {"add": [{"after_id": items[1]["id"], "role": "team", "text": "Ek minute dijiye"}], "remove": [items[-1]["id"]]})["items"]
    assert out[2]["text"] == "Ek minute dijiye" and out[2]["ref"] == f"M{len(items) + 1}"  # existing references never change
    assert "removed" in out[-1]["flags"] and out[-1]["text"]  # nothing is silently discarded
    order = [x["id"] for x in reversed(out)]
    again = c.patch(f"/conversations/{chat}/messages", {"order": order})["items"]
    assert [x["id"] for x in again] == order
    assert c.request("PATCH", f"/conversations/{chat}/messages", 422, json={"order": order[:-1]})["error"]["code"] == "incomplete_order"


def test_reviewer_corrects_a_score_and_the_total_follows(as_, analysed):
    c = as_("reviewer")
    before = c.get(f"/conversations/{analysed}/analysis")
    target = next(x for x in before["scores"] if x["status"] == "assessed" and x["score"] < 5)
    after = c.put(f"/scores/{target['id']}", {"score": 5, "reason": "The reply on the phone call is not visible here."})
    changed = next(x for x in after["scores"] if x["id"] == target["id"])
    assert changed["score"] == 5 and changed["ai_score"] == target["score"] and changed["corrected"]
    assert after["overall_score"] > before["overall_score"]
    assert c.request("PUT", f"/scores/{target['id']}", 422, json={"score": 5, "reason": ""})["error"]["code"] == "invalid_request"
    assert any(f["target"] == "score" for f in c.get("/feedback")["items"])


def test_score_without_context_is_left_out_of_the_total(as_, analysed):
    c = as_("reviewer")
    card = c.get(f"/conversations/{analysed}/analysis")
    target = next(x for x in card["scores"] if x["status"] == "assessed")
    after = c.put(f"/scores/{target['id']}", {"status": "not_observable", "reason": "This part happened outside the chat."})
    assessed = [x for x in after["scores"] if x["score"]]
    expected = sum(x["score"] * x["weight"] for x in assessed) / 5 / sum(x["weight"] for x in assessed) * 100
    assert after["evidence_coverage"] == sum(x["weight"] for x in assessed)
    if after["overall_score"] is not None:
        assert after["overall_score"] == pytest.approx(expected, abs=0.1)


def test_analysing_again_keeps_history_and_human_decisions(as_, analysed, worker):
    reviewer = as_("reviewer")
    card = reviewer.get(f"/conversations/{analysed}/analysis")
    flag = next(f for f in card["findings"] if f["kind"] == "guaranteed_result")
    reviewer.patch(f"/findings/{flag['id']}", {"status": "resolved", "reason": "Spoke to the employee and the customer."})
    reviewer.post(f"/conversations/{analysed}/analyse", expect=202)
    assert worker() == ["succeeded"]
    new = reviewer.get(f"/conversations/{analysed}/analysis")
    assert new["revision"] == card["revision"] + 1 and len(new["history"]) == new["revision"]
    assert next(f for f in new["findings"] if f["kind"] == "guaranteed_result")["status"] == "resolved"
    old = reviewer.get(f"/conversations/{analysed}/analysis?revision={card['revision']}")
    assert [x["score"] for x in old["scores"]] == [x["score"] for x in card["scores"]]


def test_employee_sees_own_conversation_but_no_scores(as_, analysed):
    c = as_("employee")
    seen = c.get(f"/conversations/{analysed}")
    assert seen["status"] == "analysed" and seen["score"] is None and seen["attention_reasons"] == []
    c.get(f"/conversations/{analysed}/analysis", 403)
    c.get(f"/conversations/{analysed}/internal-report", 403)
    c.get(f"/conversations/{analysed}/internal-report.pdf", 403)


def test_other_employees_see_nothing(as_, analysed):
    other = as_("employee2")
    for path in ("", "/messages"):
        other.get(f"/conversations/{analysed}{path}", 404)
    assert analysed not in [x["id"] for x in other.get("/conversations")["items"]]
    media = as_("employee").get(f"/conversations/{analysed}")["media"][0]["id"]
    other.get(f"/media/{media}", 404)
    other.post(f"/conversations/{analysed}/analyse", expect=404)
    assert all(x["conversation_id"] != analysed for x in other.get("/jobs")["items"])


def test_database_itself_hides_other_peoples_rows(people, analysed):
    """Even a query without any filter returns nothing to the wrong person."""
    other = people["employee2"]
    with session_scope(Scope("own", other.id, other.staff_id)) as s:
        assert s.scalar(select(m.Conversation).where(m.Conversation.id == analysed)) is None
        assert s.scalars(select(m.Utterance)).all() == [] and s.scalars(select(m.Analysis)).all() == []
    with session_scope(Scope()) as s:
        assert s.scalars(select(m.Conversation)).all() == []


def test_audit_history_is_complete_and_cannot_be_changed(as_, analysed):
    entries = as_("manager").get(f"/audit?entity_id={analysed}")["items"]
    actions = {e["action"] for e in entries}
    assert {"conversation.uploaded", "conversation.extracted", "speakers.confirmed", "analysis.requested", "conversation.analysed"} <= actions
    assert "pukhraj" not in str(entries).lower()  # no conversation text in the audit history
    assert as_("manager").get("/audit/verify")["intact"]
    with pytest.raises(Exception, match="permission denied"), session_scope() as s:
        s.execute(text("update audit_logs set actor = 'someone else'"))


def test_internal_report_and_pdf(as_, analysed):
    c = as_("manager")
    r = c.get(f"/conversations/{analysed}/internal-report")
    titles = [x["title"] for x in r["sections"]]
    assert "Key discussion points" in titles and "Gemstones, rituals and remedies discussed" in titles
    pdf = c.get(f"/conversations/{analysed}/internal-report.pdf")
    assert pdf.content.startswith(b"%PDF") and len(pdf.content) > 10_000


def test_original_file_is_returned_unchanged_and_in_parts(as_, analysed):
    c = as_("employee")
    media = c.get(f"/conversations/{analysed}")["media"][0]
    whole = c.get(f"/media/{media['id']}")
    assert whole.content.decode() == CHAT
    part = c.request("GET", f"/media/{media['id']}", 206, headers={"Range": "bytes=10-19"})
    assert part.content == whole.content[10:20] and part.headers["content-range"] == f"bytes 10-19/{media['size']}"
    c.request("GET", f"/media/{media['id']}", 416, headers={"Range": "bytes=999999-"})


def test_delete_removes_everything_but_the_audit_entry(as_, analysed):
    as_("employee").post(f"/conversations/{analysed}/delete", {"reason": "Customer asked for it"}, 403)
    as_("manager").post(f"/conversations/{analysed}/delete", {"reason": "Customer asked for it"}, 204)
    as_("manager").get(f"/conversations/{analysed}", 404)
    with session_scope() as s:
        for table in (m.Utterance, m.Media, m.Analysis, m.Finding, m.Claim, m.FollowUp, m.Evidence):
            column = table.conversation_id if hasattr(table, "conversation_id") else None
            if column is not None:
                assert s.scalars(select(table).where(column == analysed)).all() == []
        assert s.scalar(select(m.AuditLog).where(m.AuditLog.action == "conversation.deleted", m.AuditLog.entity_id == analysed))


def test_approved_corrections_become_a_test_set(as_, analysed, worker):
    reviewer, manager = as_("reviewer"), as_("manager")
    title = reviewer.get(f"/conversations/{analysed}")["title"]
    question = reviewer.get(f"/conversations/{analysed}/analysis")["questions"][0]
    wanted = "unanswered" if question["status"] != "unanswered" else "answered"
    reviewer.put(f"/questions/{question['id']}", {"status": wanted, "reason": "The reply came by phone."})
    row = next(f for f in reviewer.get("/feedback")["items"] if f["target"] == "question" and f["conversation_id"] == analysed)
    assert row["own"] and not next(f for f in manager.get("/feedback")["items"] if f["id"] == row["id"])["own"], "the app asks a second person"
    reviewer.request("PUT", f"/feedback/{row['id']}", 403, json={"status": "approved"})  # a second person decides
    manager.put(f"/feedback/{row['id']}", {"status": "approved"})
    run = manager.post("/evaluation/runs", {"dataset": "reviewed", "rules_only": True}, 202)["run"]
    assert worker() == ["succeeded"]
    done = manager.get(f"/evaluation/runs/{run['id']}")
    case = next(c for c in done["cases"] if c["conversation_id"] == analysed)
    check = next(k for k in case["checks"] if k["area"] == "questions")
    assert case["title"] == title and check["name"] == question["ref"]
    assert (check["expected"], check["actual"], check["ok"]) == (wanted, question["status"], False)  # the AI still sees it as before
    with session_scope() as s:
        kept = json.dumps(s.get(m.EvaluationRun, uuid.UUID(run["id"])).cases, ensure_ascii=False)
    assert title not in kept and question["text"] not in kept  # test runs outlive conversations, so they hold no wording
    found = next(x for x in manager.get("/evaluation/overview")["sets"] if x["key"] == "reviewed")
    assert found["cases"] >= 1 and not found["synthetic"]
