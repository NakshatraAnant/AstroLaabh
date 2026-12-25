"""Google Meet import against simulated answers in the format of Google's documentation. No live Google account is used."""
from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from pydantic import SecretStr

from app import models as m
from app.core.config import get_settings
from app.core.db import session_scope
from app.services import google_meet

RECORD = "conferenceRecords/abc-123"


def google(request: httpx.Request) -> httpx.Response:
    path, query = request.url.path, dict(request.url.params)
    if request.url.host == "oauth2.googleapis.com":
        form = parse_qs(request.content.decode())
        if path == "/revoke":
            return httpx.Response(200)
        if form["grant_type"] == ["authorization_code"]:
            return httpx.Response(200, json={"access_token": "a", "refresh_token": "very-secret-refresh", "scope": " ".join(google_meet.SCOPES)})
        return httpx.Response(200, json={"access_token": "a"})
    assert request.headers["authorization"] == "Bearer a"
    if path == "/v2/conferenceRecords":
        return httpx.Response(200, json={"conferenceRecords": [{"name": RECORD, "startTime": "2026-12-01T10:00:00Z", "endTime": "2026-12-01T10:30:00Z", "expireTime": "2026-12-31T10:00:00Z"}, {"name": "conferenceRecords/live", "startTime": "2026-12-01T11:00:00Z"}]})
    if path == f"/v2/{RECORD}":
        return httpx.Response(200, json={"name": RECORD, "startTime": "2026-12-01T10:00:00Z", "endTime": "2026-12-01T10:30:00Z"})
    if path.endswith("/recordings"):
        return httpx.Response(200, json={"recordings": [{"name": f"{RECORD}/recordings/r1", "state": "FILE_GENERATED", "driveDestination": {"file": "drive1", "exportUri": "https://drive.google.com/x"}}]})
    if path.endswith("/participants"):
        return httpx.Response(200, json={"participants": [{"name": f"{RECORD}/participants/p1", "signedinUser": {"user": "users/1", "displayName": "Alias astrologer"}}, {"name": f"{RECORD}/participants/p2", "anonymousUser": {"displayName": "Lata Test"}}]})
    if path.endswith("/entries"):
        if "pageToken" not in query:
            return httpx.Response(200, json={"nextPageToken": "n", "transcriptEntries": [{"participant": f"{RECORD}/participants/p2", "text": "Mujhe business ke baare mein poochna hai.", "languageCode": "hi-IN", "startTime": "2026-12-01T10:00:12Z", "endTime": "2026-12-01T10:00:16.500Z"}]})
        return httpx.Response(200, json={"transcriptEntries": [{"participant": f"{RECORD}/participants/p1", "text": "Main emerald recommend karta hoon.", "startTime": "2026-12-01T10:00:20Z", "endTime": "2026-12-01T10:00:25Z"}, {"participant": "unknown", "text": "Hmm", "startTime": "2026-12-01T10:00:26Z", "endTime": "2026-12-01T10:00:27Z"}]})
    if path.endswith("/transcripts"):
        return httpx.Response(200, json={"transcripts": [{"name": f"{RECORD}/transcripts/t1", "state": "FILE_GENERATED"}]})
    return httpx.Response(404, json={"error": {"message": path}})


@pytest.fixture
def connected(as_, http, monkeypatch):
    st = get_settings()
    for k, v in {"google_client_id": "client", "google_client_secret": SecretStr("secret"), "google_redirect_uri": "https://testserver/api/v1/meet/callback"}.items():
        monkeypatch.setattr(st, k, v)
    monkeypatch.setattr(google_meet, "client", lambda: httpx.Client(transport=httpx.MockTransport(google)))
    url = as_("admin").post("/meet/connect")["url"]
    state = parse_qs(urlparse(url).query)["state"][0]
    assert "connected" in http.get(f"/api/v1/meet/callback?state={state}&code=c").text
    yield state
    as_("admin").post("/meet/disconnect")


def test_not_configured_is_said_plainly(as_):
    s = as_("employee").get("/meet/status")
    assert not s["configured"] and [r["available"] for r in s["routes"]] == [True, False, False]
    assert as_("admin").post("/meet/connect", expect=409)["error"]["code"] == "not_configured"


def test_connection_is_single_use_and_the_secret_is_encrypted(as_, http, connected):
    assert "expired or was already used" in http.get(f"/api/v1/meet/callback?state={connected}&code=c").text
    with session_scope() as s:
        row = s.get(m.Integration, google_meet.KEY)
        assert b"very-secret" not in row.secret and "secret" not in str(row.detail)
    assert "very-secret" not in str(as_("admin").get("/meet/status"))


def test_only_finished_meetings_are_listed_and_only_for_reviewers(as_, connected):
    found = as_("manager").get("/meet/conferences")["items"]
    assert [x["conference_record"] for x in found] == [RECORD] and found[0]["has_recording"] and found[0]["has_transcript"]
    as_("astrologer").get("/meet/conferences", 422)


def test_transcript_import_keeps_names_and_exact_times(as_, connected, worker):
    body = {"conference_record": RECORD, "use": "transcript", "title": "Imported session"}
    assert as_("manager").post("/meet/import", body, 422)["error"]["code"] == "consent_required"
    made = as_("manager").post("/meet/import", {**body, "consent_confirmed": True}, 202)["conversation"]["id"]
    assert worker() == ["succeeded"]
    items = as_("manager").get(f"/conversations/{made}/messages")["items"]
    assert [(x["speaker"], x["start_ms"]) for x in items] == [("Lata Test", 12000), ("Alias astrologer", 20000), ("Unknown participant", 26000)]
    assert items[2]["role"] == "unknown" and "speaker_unknown" in items[2]["flags"]
    assert as_("manager").post("/meet/import", {**body, "consent_confirmed": True}, 409)["error"]["code"] == "already_imported"
    assert as_("manager").get(f"/conversations/{made}")["occurred_at"].startswith("2026-12-01T10:00")
    assert as_("manager").get("/meet/sessions")["items"][0]["route"] == "workspace_api"


def test_recording_that_google_refuses_ends_with_a_clear_message(as_, connected, worker):
    from sqlalchemy import delete

    with session_scope() as s:
        s.execute(delete(m.MeetSession))
    made = as_("manager").post("/meet/import", {"conference_record": RECORD, "use": "recording", "consent_confirmed": True}, 202)
    results = worker()
    seen = as_("manager").get(f"/jobs/{made['job']['id']}")
    named = as_("manager").get(f"/conversations/{made['conversation']['id']}")
    assert named["title"] == "Consultation – Google Meet recording, 01 Dec 2026" and named["occurred_at"].startswith("2026-12-01T10:00")  # nobody gave a title: the day of the meeting, not of the import
    assert results == ["failed"] and seen["error"]["code"] == "google_no_access"
