"""Sign-in, sessions and roles."""
from __future__ import annotations

from sqlalchemy import select

from app import models as m
from app.core.db import session_scope

from .conftest import API, PASSWORD, Client


def login(http, email, password):
    return http.post(f"{API}/auth/login", json={"email": email, "password": password})


def test_login_returns_profile_without_secrets(as_):
    me = as_("employee").get("/auth/me")
    assert me["role"] == "employee" and "conversations.upload" in me["permissions"]
    assert "password" not in str(me).replace("must_change_password", "")


def test_wrong_password_and_unknown_account_look_the_same(http, people):
    a, b = login(http, "manager@test.example", "wrong-password-1"), login(http, "nobody@test.example", "wrong-password-1")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_account_locks_after_repeated_failures(http, people):
    with session_scope() as s:
        s.add(m.User(email="lock@test.example", full_name="Lock", role_id="employee", password_hash=people["employee"].password_hash, must_change_password=False))
    for _ in range(5):
        assert login(http, "lock@test.example", "not-the-password").status_code == 401
    answer = login(http, "lock@test.example", PASSWORD)  # even the right password waits now
    assert answer.status_code == 423 and answer.json()["error"]["code"] == "account_locked"


def test_requests_without_or_with_bad_token_are_refused(http, people):
    assert http.get(f"{API}/conversations").status_code == 401
    assert http.get(f"{API}/conversations", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401


def test_refresh_rotates_and_reuse_ends_the_session(http, people):
    from datetime import timedelta

    from sqlalchemy import update

    from app.core.security import now

    c = Client(http, "reviewer")
    old = c.tokens["refresh_token"]
    new = http.post(f"{API}/auth/refresh", json={"refresh_token": old})
    assert new.status_code == 200 and new.json()["refresh_token"] != old
    with session_scope() as s:  # the short grace period for lost answers has passed
        s.execute(update(m.RefreshToken).where(m.RefreshToken.used_at.is_not(None)).values(used_at=now() - timedelta(minutes=5)))
    assert http.post(f"{API}/auth/refresh", json={"refresh_token": old}).status_code == 401
    assert http.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {new.json()['access_token']}"}).status_code == 401  # a stolen token stops working for everyone


def test_logout_ends_access_at_once(http, people):
    c = Client(http, "expert")
    c.request("POST", "/auth/logout", 204, json={})
    assert http.get(f"{API}/auth/me", headers=c.headers).status_code == 401


def test_another_device_can_be_signed_out(http, people):
    here, lost = Client(http, "reviewer"), Client(http, "reviewer")
    found = here.get("/auth/sessions")
    assert sum(x["current"] for x in found) == 1 and len(found) >= 2
    other = next(x for x in lost.get("/auth/sessions") if x["current"])
    Client(http, "expert").request("DELETE", f"/auth/sessions/{other['session_id']}", 204)  # somebody else's session stays
    assert lost.get("/auth/me")["role"] == "reviewer"
    here.request("DELETE", f"/auth/sessions/{other['session_id']}", 204)
    assert http.get(f"{API}/auth/me", headers=lost.headers).status_code == 401 and here.get("/auth/me")["role"] == "reviewer"
    assert http.post(f"{API}/auth/refresh", json={"refresh_token": lost.tokens["refresh_token"]}).status_code == 401


def test_first_password_must_be_changed(http, people):
    with session_scope() as s:
        s.add(m.User(email="fresh@test.example", full_name="Fresh", role_id="employee", password_hash=people["employee"].password_hash, must_change_password=True))
    c = Client(http, "fresh")
    assert c.get("/conversations", 403)["error"]["code"] == "password_change_required"
    assert c.post("/auth/password", {"current_password": PASSWORD, "new_password": "short"}, 422)["error"]["code"] == "weak_password"
    c.post("/auth/password", {"current_password": PASSWORD, "new_password": "Another-long-passphrase-7"}, 204)
    assert login(http, "fresh@test.example", PASSWORD).status_code == 401
    assert login(http, "fresh@test.example", "Another-long-passphrase-7").status_code == 200


def test_failed_logins_are_in_the_audit_history(http, people):
    login(http, "manager@test.example", "wrong-password-2")
    with session_scope() as s:
        entry = s.scalar(select(m.AuditLog).where(m.AuditLog.action == "auth.login_failed").order_by(m.AuditLog.id.desc()).limit(1))
        assert entry and "wrong-password" not in str(entry.detail)


def test_roles_decide_what_is_allowed(as_):
    for role, path, allowed in (("employee", "/users", False), ("employee", "/analytics/dashboard", False), ("employee", "/audit", False), ("manager", "/analytics/dashboard", True), ("manager", "/users", False), ("manager", "/audit", True), ("admin", "/users", True),
                                ("astrologer", "/findings", False), ("expert", "/claims", True), ("employee", "/evaluation/overview", False), ("reviewer", "/settings", False)):
        as_(role).get(path, 200 if allowed else 403)
