"""Optional import from Google Meet: finished meetings, their recordings and Google's own transcripts.

Uses only the official Meet REST API and Google Drive, with the sign-in of a person who may see the meeting. This has
been tested against recorded example answers, not against a live Workspace account: that needs AstroLaabh's own
Google Cloud project. Without it, the same consultations can be uploaded as a recording or transcript.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
from collections.abc import Iterator
from datetime import datetime, timedelta
from urllib.parse import urlencode

import httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy.orm import Session

from .. import models as m
from ..core.config import get_settings
from ..core.errors import AppError
from ..core.security import now
from .extraction import Extraction, Item

SCOPES = ("https://www.googleapis.com/auth/meetings.space.readonly", "https://www.googleapis.com/auth/drive.meet.readonly")
AUTH, TOKEN, REVOKE = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", "https://oauth2.googleapis.com/revoke"
MEET, DRIVE = "https://meet.googleapis.com/v2", "https://www.googleapis.com/drive/v3"
KEY = "google_meet"


def configured() -> bool:
    st = get_settings()
    return bool(st.google_client_id and st.google_client_secret and st.google_redirect_uri)


# ---------------------------------------------------------------- stored credentials

def _seal(data: dict) -> bytes:
    nonce = secrets.token_bytes(12)
    return nonce + AESGCM(get_settings().storage_key_bytes).encrypt(nonce, json.dumps(data).encode(), KEY.encode())


def _open(data: bytes) -> dict:
    return json.loads(AESGCM(get_settings().storage_key_bytes).decrypt(data[:12], data[12:], KEY.encode()))


def begin(s: Session, user_id) -> str:
    """The address where the person signs in with Google. State and PKCE protect the return trip."""
    _need_setup()
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    row = s.get(m.Integration, KEY) or m.Integration(key=KEY, status="disconnected")
    row.detail = {**(row.detail or {}), "pending": {"state": hashlib.sha256(state.encode()).hexdigest(), "until": (now() + timedelta(minutes=10)).isoformat(), "user_id": str(user_id), "verifier": base64.b64encode(_seal({"v": verifier})).decode()}}
    s.add(row)
    st = get_settings()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return f"{AUTH}?" + urlencode({"client_id": st.google_client_id, "redirect_uri": st.google_redirect_uri, "response_type": "code", "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent", "state": state, "code_challenge": challenge, "code_challenge_method": "S256"})


def finish(s: Session, state: str, code: str, client: httpx.Client) -> str:
    """Exchanges the code. Returns the id of the user who started."""
    row = s.get(m.Integration, KEY, with_for_update=True)
    pending = (row.detail or {}).get("pending") if row else None
    if not pending or not secrets.compare_digest(pending["state"], hashlib.sha256(state.encode()).hexdigest()) or datetime.fromisoformat(pending["until"]) < now():
        raise AppError(400, "sign_in_expired", "This Google sign-in has expired or was already used. Start again from the app.")
    st = get_settings()
    answer = client.post(TOKEN, data={"client_id": st.google_client_id, "client_secret": st.google_client_secret.get_secret_value(), "code": code, "code_verifier": _open(base64.b64decode(pending["verifier"]))["v"], "grant_type": "authorization_code", "redirect_uri": st.google_redirect_uri})
    data = _json(answer)
    missing = [x for x in SCOPES if x not in (data.get("scope") or "").split()]
    if missing or not data.get("refresh_token"):
        raise AppError(400, "permission_missing", "Google did not grant access to meetings and their recordings. Allow both and try again.")
    row.secret, row.status, row.detail = _seal({"refresh_token": data["refresh_token"]}), "connected", {"connected_at": now().isoformat(), "connected_by": pending["user_id"]}
    return pending["user_id"]


def disconnect(s: Session, client: httpx.Client) -> None:
    row = s.get(m.Integration, KEY)
    if row and row.secret:
        try:
            client.post(REVOKE, data={"token": _open(row.secret)["refresh_token"]})
        except httpx.HTTPError:
            pass  # access is removed here in any case
    if row:
        row.secret, row.status, row.detail = None, "disconnected", {}


def _need_setup() -> None:
    if not configured():
        raise AppError(409, "not_configured", "Google Meet import is not set up on this server. You can upload the recording or transcript instead.")


def _json(r: httpx.Response) -> dict:
    if r.status_code == 401 or (r.status_code == 400 and "invalid_grant" in r.text):
        raise AppError(409, "google_sign_in_needed", "The Google connection has expired. Connect again in Settings.")
    if r.status_code in (403, 404):
        raise AppError(409, "google_no_access", "The connected Google account cannot open this meeting. Only its organiser can, or the recording has expired.")
    if r.status_code >= 400:
        raise AppError(502, "google_error", f"Google answered with an error ({r.status_code}). Try again later.")
    return r.json()


# ---------------------------------------------------------------- reading meetings

class Meet:
    """A signed-in connection. The access token lives only in memory."""

    def __init__(self, s: Session, client: httpx.Client):
        _need_setup()
        row = s.get(m.Integration, KEY)
        if row is None or not row.secret:
            raise AppError(409, "not_connected", "Connect a Google account first.")
        st = get_settings()
        self.http = client
        token = _json(client.post(TOKEN, data={"client_id": st.google_client_id, "client_secret": st.google_client_secret.get_secret_value(), "refresh_token": _open(row.secret)["refresh_token"], "grant_type": "refresh_token"}))
        self.headers = {"Authorization": f"Bearer {token['access_token']}"}

    def _get(self, url: str, **params) -> dict:
        return _json(self.http.get(url, params=params, headers=self.headers))

    def _pages(self, url: str, field: str, most: int = 5000, **params) -> Iterator[dict]:
        token, count = None, 0
        while True:
            data = self._get(url, **params, **({"pageToken": token} if token else {}))
            for x in data.get(field) or []:
                yield x
                count += 1
            token = data.get("nextPageToken")
            if not token or count >= most:
                return

    def meetings(self, days: int = 14, most: int = 30) -> list[dict]:
        since = (now() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        out = []
        for c in self._pages(f"{MEET}/conferenceRecords", "conferenceRecords", most, pageSize=most, filter=f'start_time>="{since}"'):
            if not c.get("endTime"):
                continue  # still running
            recordings = [r for r in self._pages(f"{MEET}/{c['name']}/recordings", "recordings") if r.get("state") == "FILE_GENERATED"]
            transcripts = [t for t in self._pages(f"{MEET}/{c['name']}/transcripts", "transcripts") if t.get("state") in ("ENDED", "FILE_GENERATED")]
            out.append({"conference_record": c["name"], "started_at": c.get("startTime"), "ended_at": c["endTime"], "expires_at": c.get("expireTime"), "has_recording": bool(recordings), "has_transcript": bool(transcripts)})
            if len(out) >= most:
                break
        return out

    def started(self, record: str) -> datetime:
        """When this meeting began."""
        return _time(self._get(f"{MEET}/{record}")["startTime"])

    def recording(self, record: str) -> tuple[str, int, Iterator[bytes]]:
        """(file name, size, content) of the first finished recording."""
        found = next((r for r in self._pages(f"{MEET}/{record}/recordings", "recordings") if r.get("state") == "FILE_GENERATED"), None)
        file_id = (found or {}).get("driveDestination", {}).get("file")
        if not file_id:
            raise AppError(409, "no_recording", "This meeting has no finished recording yet.")
        about = self._get(f"{DRIVE}/files/{file_id}", fields="name,size,mimeType", supportsAllDrives="true")
        return about.get("name", "Google Meet recording.mp4"), int(about.get("size", 0)), self._download(file_id)

    def _download(self, file_id: str) -> Iterator[bytes]:
        with self.http.stream("GET", f"{DRIVE}/files/{file_id}", params={"alt": "media", "supportsAllDrives": "true"}, headers=self.headers, timeout=120) as r:
            if r.status_code != 200:
                r.read()
                _json(r)
            yield from r.iter_bytes(1024 * 1024)

    def transcript(self, record: str, most: int) -> Extraction:
        """Google's transcript with its own speaker names and times."""
        meeting = self._get(f"{MEET}/{record}")
        start = _time(meeting["startTime"])
        names = {p["name"]: next((p[k].get("displayName") for k in ("signedinUser", "anonymousUser", "phoneUser") if k in p), None) for p in self._pages(f"{MEET}/{record}/participants", "participants")}
        items: list[Item] = []
        for t in self._pages(f"{MEET}/{record}/transcripts", "transcripts"):
            for e in self._pages(f"{MEET}/{t['name']}/entries", "transcriptEntries", most, pageSize=100):
                text = (e.get("text") or "").strip()
                if not text:
                    continue
                begin, end = _time(e["startTime"]), _time(e["endTime"])
                items.append(Item(text=text, speaker=names.get(e.get("participant")) or "Unknown participant", confidence=None, speaker_confidence=0.95 if names.get(e.get("participant")) else None, sent_at=begin,
                                  start_ms=int((begin - start).total_seconds() * 1000), end_ms=int((end - start).total_seconds() * 1000), flags=[] if names.get(e.get("participant")) else ["speaker_unknown"]))
        if not items:
            raise AppError(409, "no_transcript", "This meeting has no finished transcript.")
        items.sort(key=lambda i: i.start_ms)
        kept = items[:most]
        speakers = list(dict.fromkeys(i.speaker for i in kept))
        found = Extraction(kept, {"source": "google_meet_transcript", "messages": len(kept), "participants": [{"name": n, "messages": sum(i.speaker == n for i in kept)} for n in speakers], "timed_passages": len(kept)})
        found.note("google_transcript", "Google Meet wrote this text, not AstroLaabh's speech model. Google gives no confidence values, so check important details against the recording.")
        if len(items) > most:
            found.note("cut_short", f"Only the first {most} passages were read.", "warning")
        found.note("confirm_speakers", "Confirm which speaker is from AstroLaabh before analysis.", "action")
        return found


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def client() -> httpx.Client:
    return httpx.Client(timeout=30, follow_redirects=True)
