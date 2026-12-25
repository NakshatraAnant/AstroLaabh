"""Accounts, team members, rubrics, settings and test runs."""
from __future__ import annotations

import pytest

from .conftest import API, PASSWORD, Client


def test_accounts_can_be_managed(as_, http):
    admin = as_("admin")
    made = admin.post("/users", {"email": "new.person@test.example", "name": "New Person", "role": "employee", "password": PASSWORD}, 201)
    assert made["must_change_password"]
    admin.post("/users", {"email": "NEW.person@test.example", "name": "Twin", "role": "employee", "password": PASSWORD}, 409)
    assert admin.post("/users", {"email": "weak@test.example", "name": "Weak", "role": "employee", "password": "12345678"}, 422)["error"]["code"] == "weak_password"
    c = Client(http, "new.person")
    admin.patch(f"/users/{made['id']}", {"is_active": False})
    assert http.get(f"{API}/auth/me", headers=c.headers).status_code == 401  # disabled at once
    own = next(u for u in admin.get("/users")["items"] if u["email"] == "admin@test.example")
    admin.patch(f"/users/{own['id']}", {"is_active": False}, 409)
    as_("manager").post("/users", {"email": "x@test.example", "name": "X", "role": "admin", "password": PASSWORD}, 403)


def test_a_team_member_can_be_changed_and_leaves_the_list_of_names(as_):
    admin, manager = as_("admin"), as_("manager")
    made = admin.post("/staff", {"kind": "employee", "name": "Tara", "team": "  "}, 201)
    assert made["team"] is None and made["aliases"] == []
    changed = admin.patch(f"/staff/{made['id']}", {"name": "Tara Joshi", "team": " Support ", "aliases": ["Tara AstroLaabh"]})
    assert (changed["name"], changed["team"], changed["aliases"], changed["is_active"]) == ("Tara Joshi", "Support", ["Tara AstroLaabh"], True)
    manager.patch(f"/staff/{made['id']}", {"name": "X"}, 403)
    assert "Tara Joshi" in [p["name"] for p in manager.get("/staff?kind=employee")["items"]] and "Tara Joshi" not in [p["name"] for p in manager.get("/staff?kind=astrologer")["items"]]
    admin.patch(f"/staff/{made['id']}", {"is_active": False})
    assert "Tara Joshi" not in [p["name"] for p in manager.get("/staff")["items"]] and "Tara Joshi" in [p["name"] for p in admin.get("/staff")["items"]]
    admin.patch(f"/staff/{made['id'][:-4]}0000", {"name": "Nobody"}, 404)


def test_unknown_fields_are_refused(as_):
    answer = as_("admin").post("/staff", {"kind": "employee", "name": "A", "is_demo": True}, 422)
    assert answer["error"]["details"][0]["field"] == "is_demo"


def test_rubric_change_is_a_new_version(as_):
    manager = as_("manager")
    active = next(r for r in manager.get("/rubrics")["items"] if r["key"] == "call" and r["status"] == "active")
    weights = {p["key"]: p["weight"] for p in active["parameters"]}
    body = {"based_on": active["id"], "change_note": "Product knowledge matters more", "parameters": [{"key": "knowledge", "weight": weights["knowledge"] + 5}]}
    assert manager.post("/rubrics", body, 422)["error"]["code"] == "rubric_invalid"  # must add up to 100
    body["parameters"].append({"key": "communication", "weight": weights["communication"] - 5})
    draft = manager.post("/rubrics", body, 201)
    assert draft["status"] == "draft" and draft["version"] == active["version"] + 1
    try:
        assert manager.post(f"/rubrics/{draft['id']}/activate")["status"] == "active"
        assert manager.get(f"/rubrics/{active['id']}")["status"] == "retired"
        assert {p["key"]: p["weight"] for p in manager.get(f"/rubrics/{active['id']}")["parameters"]} == weights  # the old one did not change
        as_("reviewer").post("/rubrics", body, 403)
    finally:
        manager.post(f"/rubrics/{active['id']}/activate")


@pytest.mark.parametrize(("key", "value", "ok"), [("retention_days", 90, True), ("retention_days", 1, False), ("retention_days", "90", False), ("retention_days", True, False), ("risk_severity", {"unanswered_question": "high"}, True), ("risk_severity", {"nonsense": "high"}, False), ("approval_needs_second_person", "yes", False)])
def test_settings_are_validated(as_, key, value, ok):
    as_("admin").put(f"/settings/{key}", {"value": value}, 200 if ok else 422)
    as_("admin").put("/settings/risk_severity", {"value": {}})


def test_changed_severity_is_used(as_, worker):
    as_("admin").put("/settings/risk_severity", {"value": {"guaranteed_result": "low"}})
    try:
        c = as_("employee")
        made = c.chat("12/11/26, 10:03 am - Uma Test: Kya fayda hoga?\n12/11/26, 10:04 am - Alias employee: 100% guaranteed result milega.\n")["conversation"]["id"]
        worker()
        c.put(f"/conversations/{made}/speakers", {"assignments": [{"speaker": "Uma Test", "role": "customer"}, {"speaker": "Alias employee", "role": "team"}]})
        c.post(f"/conversations/{made}/analyse", expect=202)
        worker()
        flag = next(f for f in as_("reviewer").get(f"/conversations/{made}/analysis")["findings"] if f["kind"] == "guaranteed_result")
        assert flag["severity"] == "low"
    finally:
        as_("admin").put("/settings/risk_severity", {"value": {}})


def test_limits_and_status_are_the_real_ones(as_):
    limits = as_("employee").get("/system/limits")
    assert "OPUS" in limits["recording"]["formats"] and limits["whatsapp"]["max_images"] == 12
    status = as_("manager").get("/system/status")
    assert {x["name"] for x in status["optional"]} == {"Virus scanning (ClamAV)", "Google Meet import"} and not any(x["configured"] for x in status["optional"])


def test_quality_test_run_and_comparison(as_, worker):
    manager = as_("manager")
    for _ in range(2):
        run = manager.post("/evaluation/runs", {"rules_only": True, "cases": ["wa01", "wa02"]}, 202)["run"]
        manager.post("/evaluation/runs", {"rules_only": True}, 409)
        assert worker() == ["succeeded"]
    done = manager.get(f"/evaluation/runs/{run['id']}")
    assert done["metrics"]["total"] == sum(len(c["checks"]) for c in done["cases"]) > 20
    assert done["comparison"]["worse"] == [] and done["comparison"]["compared"] == done["metrics"]["total"]
    seen = manager.get("/evaluation/overview")
    assert seen["sets"][0]["cases"] >= 23 and seen["sets"][0]["synthetic"]


def test_health_and_headers(http):
    assert http.get("/health").json()["status"] == "ok" and http.get("/ready").json()["status"] == "ready"
    h = http.get("/health").headers
    assert h["x-content-type-options"] == "nosniff" and "server" not in h and h["cache-control"] == "no-store"


def test_large_requests_are_refused(as_):
    as_("employee").post("/conversations", {"source": "whatsapp", "type": "sales", "pasted_text": "x" * 4_000_000}, 413)


def test_rate_limit(monkeypatch):
    from app.core.errors import AppError
    from app.core.ratelimit import Limiter

    limiter = Limiter()
    for _ in range(5):
        limiter.check("g", "me", 5)
    with pytest.raises(AppError) as e:
        limiter.check("g", "me", 5)
    assert e.value.status == 429
    limiter.check("g", "someone else", 5)
