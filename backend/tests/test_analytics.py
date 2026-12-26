"""Dashboard figures must equal a separate count of the stored results."""
from __future__ import annotations

import csv
import io
import uuid

import pytest
from sqlalchemy import select

from app import models as m
from app.core.config import get_settings
from app.core.db import session_scope
from app.worker.runner import Worker

CHATS = [
    ("sales", "Kya ye original hai?", "Haan ji, lab certificate milega. Aur kuch poochna hai?"), ("sales", "Pukhraj 5.25 ratti ka price?", "Namaste, ₹28,500 hai. Kal tak payment link bhej dungi."),
    ("support", "Mera order kab aayega? Refund chahiye", "100% guaranteed kal aa jayega"),
]


@pytest.fixture(scope="module")
def team(as_, knowledge):
    """Three analysed chats of one new team member, in a team of their own."""
    patch = pytest.MonkeyPatch()
    patch.setattr(get_settings(), "language_model", False)
    staff = as_("admin").post("/staff", {"kind": "employee", "name": "Figures Person", "team": "Figures team", "aliases": ["Fig"]}, 201)
    c, w, ids = as_("manager"), Worker("figures"), []
    for n, (kind, question, reply) in enumerate(CHATS):
        made = c.chat(f"0{n + 1}/11/26, 10:03 am - Customer {n}: {question}\n0{n + 1}/11/26, 10:04 am - Fig: {reply}\n", type=kind, staff_id=staff["id"])["conversation"]["id"]
        w.execute(w.claim()[0])
        c.put(f"/conversations/{made}/speakers", {"assignments": [{"speaker": f"Customer {n}", "role": "customer"}, {"speaker": "Fig", "role": "team"}]})
        c.post(f"/conversations/{made}/analyse", expect=202)
        w.execute(w.claim()[0])
        ids.append(made)
    patch.undo()
    return staff, ids


def test_dashboard_matches_the_stored_results(as_, team):
    staff, ids = team
    d = as_("manager").get("/analytics/dashboard?team=Figures team")
    cards = [as_("manager").get(f"/conversations/{i}/analysis") for i in ids]
    scores = [c["overall_score"] for c in cards if c["overall_score"] is not None]
    assert d["totals"]["analysed"] == 3 and d["totals"]["whatsapp"] == 3 and d["totals"]["consultations"] == 0
    assert d["quality"]["conversations"]["average"] == (round(sum(scores) / len(scores), 1) if scores else None)
    assert (d["quality"]["conversations"]["coverage"] is None) == (not scores) and d["quality"]["consultations"]["coverage"] is None
    assert d["attention"]["conversations"] == sum(c["needs_attention"] for c in cards)
    assert d["attention"]["unanswered_questions"] == sum(q["status"] == "unanswered" for c in cards for q in c["questions"])
    assert d["attention"]["pending_follow_ups"] == sum(len(c["follow_ups"]) for c in cards)
    assert d["attention"]["high_risk"] == sum(any(f["severity"] == "high" and f["category"] == "risk" for f in c["findings"]) for c in cards)
    assert sum(t["asked"] for t in as_("manager").get("/analytics/customers?team=Figures team")["topics"]) == sum(len(c["questions"]) for c in cards)
    assert sum(w["conversations"] for w in d["trend"]) == 3


def test_what_is_missed_most_often_is_sorted_by_the_share_it_shows(as_, team):
    gaps = as_("manager").get("/analytics/gaps?team=Figures team")["items"]
    order = [(g["observed"] < 3, -g["share"]) for g in gaps]
    assert len(gaps) > 3 and order == sorted(order), "shares of one or two conversations come last"


def test_filters_narrow_the_figures(as_, team):
    get = as_("manager").get
    assert get("/analytics/dashboard?team=Figures team&type=support")["totals"]["analysed"] == 1
    assert get("/analytics/dashboard?team=Figures team&source=calls")["totals"]["analysed"] == 0
    assert get("/analytics/dashboard?team=Figures team&since=2026-11-02T00:00:00Z&until=2026-11-03T00:00:00Z")["totals"]["analysed"] == 1
    assert get("/analytics/dashboard?team=Figures team&risk=high")["totals"]["analysed"] == get("/analytics/dashboard?team=Figures team")["attention"]["high_risk"]


def test_empty_period_shows_no_numbers_instead_of_zero_scores(as_):
    d = as_("manager").get("/analytics/dashboard?since=2001-01-01T00:00:00Z&until=2001-02-01T00:00:00Z")
    assert d["totals"]["analysed"] == 0 and d["quality"]["conversations"]["average"] is None and d["trend"] == []


def test_an_empty_period_says_where_the_conversations_are(as_, team):
    get = as_("manager").get
    assert get("/analytics/dashboard?team=Figures team")["totals"]["analysed"] == 3
    for path in ("dashboard?team=Figures team", "staff?team=Figures team", "customers?team=Figures team", "opportunities?team=Figures team", "gaps?team=Figures team", f"staff/{team[0]['id']}?demo=false"):
        assert get(f"/analytics/{path}")["outside_period"] is None, "nothing can be left out without a period"
        assert get(f"/analytics/{path}&since=2001-01-01T00:00:00Z")["outside_period"] is None, "something was found"
        hint = get(f"/analytics/{path}&since=2001-01-01T00:00:00Z&until=2001-02-01T00:00:00Z")["outside_period"]
        assert hint["conversations"] == 3 and hint["newest"].startswith("2026-"), path


def test_people_are_not_ranked_and_small_samples_are_marked(as_, team):
    people = as_("manager").get("/analytics/staff")["items"]
    assert [p["name"] for p in people] == sorted(p["name"] for p in people)
    few = next(p for p in people if p["scored"] < 3)
    assert not few["enough_data"] and few["average"] is None and few["note"]
    assert all(p["average"] is not None for p in people if p["enough_data"])


def test_person_page_explains_its_advice(as_, team):
    page = as_("manager").get(f"/analytics/staff/{team[0]['id']}")
    assert page["summary"]["conversations"] == 3 and page["parameters"]
    for advice in page["coaching"]:
        assert advice["advice"] and len(set(advice["conversation_ids"])) >= 2


def test_no_average_of_a_person_from_too_few_conversations(as_, team):
    """Neither an overall average nor one for a single parameter, but the page says how many were scored."""
    with session_scope() as s:
        s.get(m.Conversation, team[1][0]).is_demo = True
    try:
        page = as_("manager").get(f"/analytics/staff/{team[0]['id']}")
        assert page["summary"]["conversations"] == 2 and not page["summary"]["enough_data"] and page["note"]
        assert page["parameters"] and all(x["average"] is None for x in page["parameters"]) and any(x["scored"] for x in page["parameters"])
        only = as_("manager").get(f"/analytics/dashboard?staff_id={team[0]['id']}")
        assert only["totals"]["analysed"] == 2 and only["quality"]["conversations"]["average"] is None and all(x["average"] is None for x in only["parameters"])
        assert page["trend"] == [] and only["trend"] == []
        everybody = as_("manager").get("/analytics/dashboard?team=Figures team")["quality"]["conversations"]
        assert everybody["scored"] == only["quality"]["conversations"]["scored"] and (everybody["average"] is not None or not everybody["scored"])
    finally:
        with session_scope() as s:
            s.get(m.Conversation, team[1][0]).is_demo = False
    assert any(x["average"] for x in as_("manager").get(f"/analytics/staff/{team[0]['id']}")["parameters"] if x["scored"] >= 3)


def test_demo_and_live_figures_never_mix(as_, team):
    with session_scope() as s:
        s.get(m.Conversation, team[1][0]).is_demo = True
    try:
        assert as_("manager").get("/analytics/dashboard?team=Figures team")["totals"]["analysed"] == 2
        assert as_("manager").get("/analytics/dashboard?team=Figures team&demo=true")["totals"]["analysed"] == 1
    finally:
        with session_scope() as s:
            s.get(m.Conversation, team[1][0]).is_demo = False


def test_export_is_a_safe_spreadsheet(as_, team):
    as_("manager").patch(f"/conversations/{team[1][0]}", {"title": "=HYPERLINK(\"http://x\")"})
    answer = as_("manager").get("/analytics/export.csv?team=Figures team")
    rows = list(csv.DictReader(io.StringIO(answer.content.decode("utf-8-sig"))))
    assert len(rows) == 3 and all(not r["Title"].startswith("=") for r in rows) and "Overall score" in rows[0]


def test_opportunities_never_show_revenue(as_, team):
    page = as_("manager").get("/analytics/opportunities")
    assert "No revenue" in page["note"] and "amount" not in str(page["kinds"])


def test_search_treats_wildcards_as_text(as_, team):
    assert as_("manager").get("/conversations?q=%25%25%25")["total"] == 0
    assert as_("manager").get("/conversations?q=payment link&limit=5")["total"] >= 1


def test_customer_mood_is_counted_and_missing_moods_are_not_guessed(as_, team):
    """The language model reads the mood. Without it the mood is unknown, which is not the same as calm."""
    staff, ids = team
    with session_scope() as s:
        first = s.scalar(select(m.Analysis).where(m.Analysis.conversation_id == uuid.UUID(ids[0]), m.Analysis.is_current))
        first.facts = {**first.facts, "sentiment": {"label": "unhappy", "confidence": 0.8, "basis": "inferred"}}
    assert as_("manager").get(f"/analytics/customers?staff_id={staff['id']}")["sentiment"] == {"unhappy": 1, "unclear": 2}


def test_texts_that_wait_for_a_check_are_counted_however_old_they_are(as_, team):
    c, w = as_("manager"), Worker("figures")
    c.chat("05/01/26, 10:03 am - Customer 9: Price please\n05/01/26, 10:04 am - Fig: 500 rupees\n", type="sales", staff_id=team[0]["id"])
    w.execute(w.claim()[0])
    assert c.get(f"/conversations?status=needs_review&staff_id={team[0]['id']}")["total"] == 1
    for period in ("", "&since=2026-11-01T00:00:00Z"):
        assert c.get(f"/analytics/dashboard?team=Figures team{period}")["totals"]["to_check"] == 1
