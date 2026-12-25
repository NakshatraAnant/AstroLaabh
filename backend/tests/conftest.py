"""Tests run against a real PostgreSQL database that is rebuilt for each test process. No customer data is involved."""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

os.environ.setdefault("PYTHONUTF8", "1")
from app.localenv import read_env  # noqa: E402

_env = read_env()
_worker = os.environ.get("PYTEST_XDIST_WORKER", "")
SCHEMA = f"t_{_worker or 'main'}"
_storage = Path(tempfile.mkdtemp(prefix="astro-tests-"))
for _key in ("ASTRO_DATABASE_URL", "ASTRO_DATABASE_OWNER_URL"):
    _url = os.environ.get(_key) or _env.get(_key, "")
    os.environ[_key] = _url.rsplit("/", 1)[0] + f"/astrolaabh_test?options=-csearch_path%3D{SCHEMA}"
os.environ.update({"ASTRO_ENVIRONMENT": "testing", "ASTRO_STORAGE_DIR": str(_storage / "files"), "ASTRO_TEMP_DIR": str(_storage / "tmp"), "ASTRO_RETRIEVAL_DENSE": "false", "ASTRO_RATE_DEFAULT": "100000", "ASTRO_RATE_UPLOAD": "10000", "ASTRO_RATE_LOGIN": "10000"})

import pytest  # noqa: E402
import sqlalchemy as sa  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models as m  # noqa: E402
from app import seed  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.db import engine, session_scope  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app as application  # noqa: E402
from app.worker.runner import Worker  # noqa: E402

from .contract import Recorder  # noqa: E402

PASSWORD = "Test-only-passphrase-9"
API = "/api/v1"


@pytest.fixture(scope="session", autouse=True)
def database():
    from alembic import command
    from alembic.config import Config

    owner = sa.create_engine(os.environ["ASTRO_DATABASE_OWNER_URL"])
    with owner.begin() as c:
        c.execute(sa.text(f'drop schema if exists "{SCHEMA}" cascade'))
        c.execute(sa.text(f'create schema "{SCHEMA}"'))
        c.execute(sa.text(f'grant usage on schema "{SCHEMA}" to astro_app'))
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).parents[1] / "migrations"))
    command.upgrade(config, "head")
    with session_scope() as s:
        seed.base(s)
    yield
    engine().dispose()
    with owner.begin() as c:
        c.execute(sa.text(f'drop schema if exists "{SCHEMA}" cascade'))
    owner.dispose()
    shutil.rmtree(_storage, ignore_errors=True)


@pytest.fixture(scope="session")
def people(database) -> dict[str, m.User]:
    """One account per role, plus a second employee. Their own staff records make them separate people."""
    out = {}
    hashed = hash_password(PASSWORD)
    with session_scope() as s:
        for role in ("admin", "manager", "reviewer", "expert", "employee", "astrologer", "employee2"):
            staff = None
            if role.startswith("employee") or role == "astrologer":
                staff = m.Staff(kind="astrologer" if role == "astrologer" else "employee", display_name=f"Test {role}", team="Test team", aliases=[f"Alias {role}"])
                s.add(staff)
                s.flush()
            u = m.User(email=f"{role}@test.example", full_name=f"Test {role}", role_id=role.rstrip("2"), staff_id=staff.id if staff else None, password_hash=hashed, must_change_password=False)
            s.add(u)
            s.flush()
            out[role] = u
    return out


RECORDER = Recorder(application) if os.environ.get("ASTRO_RECORD_ANSWERS") else None  # see contract.py


class Client:
    """A signed-in user who talks to the API like the app does."""

    def __init__(self, http: TestClient, role: str):
        self.http, self.role = http, role
        answer = http.post(f"{API}/auth/login", json={"email": f"{role}@test.example", "password": PASSWORD})
        assert answer.status_code == 200, answer.text
        self.tokens = answer.json()
        if RECORDER:
            RECORDER.note("POST", "/auth/login", self.tokens)
        self.headers = {"Authorization": f"Bearer {self.tokens['access_token']}"}

    def request(self, method: str, path: str, expect: int = 200, **kw):
        answer = self.http.request(method, API + path, headers={**self.headers, **kw.pop("headers", {})}, **kw)
        assert answer.status_code == expect, f"{method} {path}: {answer.status_code} {answer.text[:600]}"
        if not (answer.content and answer.headers.get("content-type", "").startswith("application/json")):
            return answer
        if RECORDER and expect < 300:
            RECORDER.note(method, path, answer.json())
        return answer.json()

    def get(self, path, expect=200, **kw):
        return self.request("GET", path, expect, **kw)

    def post(self, path, body=None, expect=200, **kw):
        return self.request("POST", path, expect, json=body if body is not None else {}, **kw)

    def put(self, path, body, expect=200):
        return self.request("PUT", path, expect, json=body)

    def patch(self, path, body, expect=200):
        return self.request("PATCH", path, expect, json=body)

    def upload(self, name: str, data: bytes) -> str:
        found = self.post("/uploads", {"file_name": name, "size": len(data)}, 201)
        for at in range(0, len(data), found["part_size"]):
            found = self.request("PUT", f"/uploads/{found['id']}?offset={at}", content=data[at:at + found["part_size"]])
        assert found["complete"]
        return found["id"]

    def chat(self, text: str, expect=201, **kw) -> dict:
        return self.post("/conversations", {"source": "whatsapp", "type": "sales", "pasted_text": text, "allow_duplicate": True, **kw}, expect)


@pytest.fixture(scope="session")
def http(people):
    with TestClient(application, base_url="https://testserver") as c:
        yield c


@pytest.fixture(scope="session")
def as_(http):
    cache: dict[str, Client] = {}
    return lambda role: cache.setdefault(role, Client(http, role))


@pytest.fixture
def worker(monkeypatch):
    """Runs waiting jobs in this process, with the rules only: the language model has its own benchmark."""
    monkeypatch.setattr(get_settings(), "language_model", False)
    with session_scope() as s:  # jobs that an earlier test left waiting are not part of this one
        s.execute(sa.update(m.Job).where(m.Job.status == "queued").values(status="cancelled"))
    w = Worker("test-worker")

    def drain() -> list[str]:
        done = []
        while claimed := w.claim():
            done.append(w.execute(claimed[0]))
        return done

    return drain


@pytest.fixture(scope="session")
def knowledge(database):
    seed.sample_knowledge()


def pytest_sessionfinish():
    if RECORDER:
        RECORDER.write(os.environ["ASTRO_RECORD_ANSWERS"], _worker or "main")


def pytest_terminal_summary(terminalreporter):
    """On GitHub every failed test becomes a note, which can be read without signing in and before the whole run has finished."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    for report in terminalreporter.stats.get("failed", []) + terminalreporter.stats.get("error", []):
        text = str(report.longrepr)[-1500:].replace("%", "%25").replace("\r", "").replace("\n", "%0A")
        terminalreporter.write_line(f"::error title={report.nodeid}::{text}")
