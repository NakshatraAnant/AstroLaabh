"""Real answers of the server for the Android app's own tests.

With ASTRO_WRITE_SAMPLES=1 the files in android/app/src/test/resources/samples are written again. Without it, this
only checks that every sample still has the same fields, so a change here cannot silently break the app.
"""
from __future__ import annotations

import json
import os

import pytest

from app.core.config import PROJECT_ROOT
from app.services import analytics, speech

from . import contract
from .conftest import application
from .test_consultation_flow import VTT, consultation
from .test_whatsapp_flow import CHAT, confirm

FOLDER = PROJECT_ROOT / "android/app/src/test/resources/samples"


def shape(value, path: str = "") -> set[str]:
    """Names of all fields. Lists count once, and fields that are only sometimes present are compared one way."""
    if isinstance(value, dict):
        return {f"{path}.{k}" for k in value} | set().union(*(shape(v, f"{path}.{k}") for k, v in value.items()), set())
    if isinstance(value, list):
        return set().union(*(shape(v, f"{path}[]") for v in value), set())
    return set()


@pytest.fixture
def samples(as_, worker, knowledge, monkeypatch):
    monkeypatch.setattr(speech, "available", lambda: ["hinglish-apex", "hinglish-swift"])  # the same list on every computer
    monkeypatch.setattr(analytics, "ENOUGH", 1)  # so that the sample of a person holds averages and a trend
    chat = as_("employee").chat(CHAT, title="Pukhraj enquiry", allow_duplicate=True)["conversation"]["id"]
    worker()
    confirm(as_("employee"), chat)
    as_("employee").post(f"/conversations/{chat}/analyse", expect=202)
    worker()
    text = VTT.replace("Asar har vyakti", "Pukhraj ko middle finger mein pehniye. Roz subah Om Brim Brihaspataye Namah 108 baar bolna. Asar har vyakti")
    session = consultation(as_, worker, text)
    get = as_("manager").get
    report = get(f"/conversations/{session}/customer-report")
    version = next(d["approved"]["id"] for d in get("/knowledge/documents")["items"] if d["category"] == "catalogue" and d["approved"])
    staff = next(p["id"] for p in get("/analytics/staff")["items"] if p["conversations"])
    run = as_("manager").post("/evaluation/runs", {"rules_only": True, "cases": ["wa01", "wa02"]}, 202)["run"]["id"]
    worker()
    admin = as_("admin").get
    rubric = next(r["id"] for r in get("/rubrics")["items"] if r["key"] == "consultation")
    return {
        "me": get("/auth/me"), "sessions": get("/auth/sessions"), "conversations": get("/conversations"), "conversation": get(f"/conversations/{chat}"), "messages": get(f"/conversations/{chat}/messages"), "analysis": get(f"/conversations/{chat}/analysis"),
        "consultation": get(f"/conversations/{session}"), "consultation_messages": get(f"/conversations/{session}/messages"), "consultation_analysis": get(f"/conversations/{session}/analysis"),
        "internal_report": get(f"/conversations/{session}/internal-report"), "customer_report": report, "customer_reports": get("/customer-reports"), "findings": get("/findings"), "claims": get("/claims"), "follow_ups": get("/follow-ups"),
        "feedback": get("/feedback"), "documents": get("/knowledge/documents"), "document": get(f"/knowledge/versions/{version}"), "products": get("/knowledge/products?q=sapphire"), "search": get("/knowledge/search?q=delivery days"),
        "dashboard": get("/analytics/dashboard"), "staff_analytics": get("/analytics/staff"), "person_analytics": get(f"/analytics/staff/{staff}"), "customers": get("/analytics/customers"), "opportunities": get("/analytics/opportunities"), "gaps": get("/analytics/gaps"),
        "evaluation": get("/evaluation/overview"), "runs": get("/evaluation/runs"), "run": get(f"/evaluation/runs/{run}"), "meet_status": get("/meet/status"), "meet_sessions": get("/meet/sessions"), "users": admin("/users"), "people": get("/people"), "staff": admin("/staff"),
        "rubrics": get("/rubrics"), "rubric": get(f"/rubrics/{rubric}"), "audit_check": get("/audit/verify"), "settings": admin("/settings"), "jobs": get("/jobs"), "notifications": get("/notifications"), "audit": get("/audit"), "limits": get("/system/limits"), "status": get("/system/status"),
    }


def test_samples_match_the_server(samples):
    if os.environ.get("ASTRO_WRITE_SAMPLES"):
        FOLDER.mkdir(parents=True, exist_ok=True)
        for name, body in samples.items():
            (FOLDER / f"{name}.json").write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
    if not FOLDER.is_dir():
        pytest.skip("no samples written yet")
    for name, body in samples.items():
        saved = json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))
        gone = {f for f in shape(saved) - shape(body) if f.count("[]") < 2 and ".facts" not in f and ".metrics" not in f and ".detail." not in f}  # free-form, different for each entry
        assert not gone, f"{name}: fields the app may use are missing: {sorted(gone)[:5]}"


def test_the_contract_lists_what_the_server_accepts():
    """The app's tests check every request against this file. After a change of an address or a field, it is written again as described in contract.py."""
    assert contract.read()["accepted"] == contract.accepted(application), "run the server tests with ASTRO_RECORD_ANSWERS and then: python -m tests.contract <folder>"


def test_kept_answers_show_every_state_of_a_field():
    answers: dict[str, list] = {}
    given = [{"id": "1", "staff": {"name": "Riya"}, "items": [1, 2, 3]}, {"id": "2", "staff": {"name": "Kabir"}, "items": [7]}, {"id": "3", "staff": {"name": None}, "items": [1]}, {"id": "4", "staff": None, "items": [1]}, {"id": "5", "staff": None, "items": []}, {"id": "6", "items": []}]
    for a in given:
        contract.add(answers, "GET /x", a)
    assert [a["id"] for a in answers["GET /x"]] == ["1", "3", "4", "5", "6"] and answers["GET /x"][0]["items"] == [1]
