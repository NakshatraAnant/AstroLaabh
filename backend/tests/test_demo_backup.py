"""The sample data loader and backup with recovery."""
from __future__ import annotations

import itertools
import json
import re
import subprocess
import sys
from datetime import date

import pytest
from sqlalchemy import func, select

from app import backup, demo, seed
from app import models as m
from app.core import storage
from app.core.config import get_settings
from app.core.db import session_scope
from app.worker.runner import Worker

from .conftest import SCHEMA


@pytest.fixture(scope="module")
def samples(http, knowledge):
    """Demo accounts, and a loader whose jobs are done in this process with the rules only."""
    patch = pytest.MonkeyPatch()
    patch.setattr(get_settings(), "language_model", False)
    patch.setattr(sys, "argv", ["seed", "--demo"])
    patch.setattr(seed, "LOGINS", get_settings().temp_dir / "first-logins.txt")
    seed.main()
    w = Worker("demo")
    wait = demo.Phone.wait

    def work(self, job, limit=3600):
        while claimed := w.claim():
            w.execute(claimed[0])
        return wait(self, job, limit)

    patch.setattr(demo.Phone, "wait", work)
    said: list[str] = []
    loader = demo.Loader(http, get_settings().datasets_dir, {"wa01", "wa02", "wa05", "wa15", "ca03", "ca07"}, said.append)
    loader.run()
    yield loader, said
    patch.undo()


def test_samples_are_loaded_and_marked(samples, as_):
    loader, said = samples
    assert loader.failed == [] and set(loader.made) == {"wa01", "wa02", "wa05", "wa15", "ca03", "ca07"}, said
    assert not [line for line in said if "skipped" in line]
    c = as_("manager")
    shown = c.get("/conversations?demo=true&limit=100")["items"]
    assert len(shown) == 6 and all(x["is_demo"] and x["status"] == "analysed" for x in shown)
    assert not [x for x in c.get("/conversations?limit=100")["items"] if x["id"] in loader.made.values()]
    names = {x["staff"]["name"] for x in shown}
    assert "Riya Sharma" in names and "Jyotishi Kavita" in names
    report = c.get(f"/conversations/{loader.made['ca03']}/customer-report")
    assert report["status"] == "in_review"
    flagged = c.get(f"/conversations/{loader.made['wa02']}/analysis")["findings"]
    assert [f for f in flagged if f["status"] == "escalated"]


def test_results_can_be_written_as_files(samples, http, tmp_path):
    assert demo.export(http, get_settings().datasets_dir, tmp_path, lambda _: None) == 6
    overview = (tmp_path / "README.md").read_text("utf-8")
    assert re.search(r"\| wa01 \|.* s \| \d+ s \| \[text", overview)  # how long reading and analysing took
    assert "fixed rules only" in overview and all(f"| {n} |" in overview for n in ("wa01", "wa02", "wa05", "wa15", "ca03", "ca07"))
    for file in re.findall(r"\]\(([^)]+)\)", overview):
        assert (tmp_path / file).stat().st_size > 100, file
    assert (tmp_path / "wa02" / "internal-report.pdf").read_bytes().startswith(b"%PDF")
    assert "M1 " in (tmp_path / "wa02" / "text-as-read.txt").read_text("utf-8")
    draft = (tmp_path / "ca03" / "customer-summary-draft.txt").read_text("utf-8")  # waits for approval, so it is only a draft
    assert draft.startswith("DRAFT. Not approved") and "score" not in draft.lower()
    assert not (tmp_path / "ca03" / "customer-summary.pdf").exists() and not (tmp_path / "wa01" / "customer-summary-draft.txt").exists()


def test_a_second_run_adds_nothing(samples, http):
    again = demo.Loader(http, get_settings().datasets_dir, {"wa01", "ca03"}, lambda text: None)
    again.run()
    assert again.made == {}


def test_the_loader_signs_out_even_after_an_hour(samples, http):
    """A long sample outlasts the access of the accounts that only wait. This once made a finished run fail at its last step."""
    late = demo.Loader(http, get_settings().datasets_dir, set(), lambda text: None)
    waiting, gone = late.as_("manager"), late.as_("reviewer")
    waiting.tokens["access_token"] = "run-out"
    gone.tokens = {"access_token": "run-out", "refresh_token": "run-out-too"}
    late.close()
    assert http.get(f"{demo.API}/auth/me", headers={"Authorization": f"Bearer {waiting.tokens['access_token']}"}).status_code == 401


def test_sample_people_never_appear_in_real_conversations(samples, as_, worker):
    c = as_("manager")
    made = c.chat("01/12/26, 10:03 am - Customer: Kya ye original hai?\n01/12/26, 10:04 am - Riya: Haan ji, certificate milega.\n")["conversation"]["id"]
    worker()
    assert c.get(f"/conversations/{made}")["staff"]["id"] is None
    riya = next(p["id"] for p in c.get("/staff?demo=true")["items"] if p["name"] == "Riya Sharma")
    assert c.patch(f"/conversations/{made}", {"staff_id": riya}, 422)["error"]["code"] == "unknown_staff"


def test_dates_move_by_whole_weeks():
    text = "12/11/26, 11:15 am - A: Kal 12/11/26, theek?\n[30/11/26, 15:02:00] B: ok\n"
    assert demo.moved(text, date(2026, 12, 25)) == "03/12/26, 11:15 am - A: Kal 12/11/26, theek?\n[21/12/26, 15:02:00] B: ok\n"
    assert demo.moved(text, date(2026, 12, 1)) == text


# ---------------------------------------------------------------- backup

@pytest.fixture(autouse=True)
def only_these_tests(monkeypatch):
    """Other groups of tests use the same database at the same time and delete their own tables when they are done."""
    monkeypatch.setattr(backup, "DUMP", [*backup.DUMP, "--schema", SCHEMA])


def test_a_backup_can_be_checked_and_restored(samples, tmp_path):
    """Into a separate schema of the test database, because tests may not create databases."""
    made = backup.create(tmp_path / "backups")
    found = backup.verify(made)
    with session_scope() as s:
        count, rows = s.scalar(select(func.count()).select_from(m.Media)), s.scalar(select(func.count()).select_from(m.Conversation))
        media = s.scalar(select(m.Media).where(m.Media.size > 0).limit(1))
    assert rows >= 6 and found["files"] >= count and found["tables"] > 25
    assert (made / "files" / media.storage_key).read_bytes() == storage._path(media.storage_key).read_bytes()
    raw = (made / "database.dump.enc").read_bytes()
    assert b"PGDMP" not in raw and b"AstroLaabh" not in raw  # the dump itself is encrypted
    manifest = json.loads((made / "manifest.json").read_text())
    with storage.opened(made / "database.dump.enc", "database.dump", manifest["database"]["bytes"]) as plain:
        text = subprocess.run([backup._tool("pg_restore"), "--file=-", str(plain)], capture_output=True, text=True, encoding="utf-8").stdout
    rows_in_dump = text.split("COPY ")
    conversations = next(part for part in rows_in_dump if re.match(r"\S+\.conversations \(", part))
    assert conversations.count("\n") - 1 >= rows  # row-level security hides nothing from the backup
    assert "CREATE POLICY conversations_scope" in text and "GRANT SELECT" in text and "audit_no_change" in text


def test_a_damaged_backup_is_noticed(samples, tmp_path):
    made = backup.create(tmp_path / "backups")
    victim = next(p for p in (made / "files").rglob("*") if p.is_file())
    content = victim.read_bytes()
    victim.write_bytes(content[:-1] + bytes([content[-1] ^ 1]))  # one changed bit; a fixed last byte could be the one that is already there
    with pytest.raises(SystemExit, match="damaged"):
        backup.verify(made)


def test_unchanged_files_take_no_space_a_second_time(samples, tmp_path, monkeypatch):
    days = itertools.count(1)

    class Clock(backup.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, next(days), tzinfo=tz)

    monkeypatch.setattr(backup, "datetime", Clock)
    folder = tmp_path / "backups"
    first, second = backup.create(folder), backup.create(folder)
    files = [p.relative_to(first) for p in (first / "files").rglob("*") if p.is_file()]
    assert files and all((first / f).samefile(second / f) for f in files)
    assert backup.verify(second)["files"] == len(files)
    # A copy that was damaged meanwhile is not shared, but made again from the original.
    damaged = second / files[0]
    good = damaged.read_bytes()
    damaged.write_bytes(good[:-1] + bytes([good[-1] ^ 1]))
    third = backup.create(folder, keep=1)
    assert (third / files[0]).read_bytes() == good and [p.name for p in folder.iterdir()] == [third.name]
    assert backup.verify(third)["files"] == len(files)  # complete, although the backups that shared its files are gone


def test_old_backups_are_removed_only_when_asked(samples, tmp_path):
    folder = tmp_path / "backups"
    for day in ("20260101", "20260102"):
        old = folder / f"astrolaabh-{day}-000000Z"
        old.mkdir(parents=True)
        (old / "manifest.json").write_text("{}")
    (folder / "something-else").mkdir()
    made = backup.create(folder, keep=2)
    assert {p.name for p in folder.iterdir()} == {"astrolaabh-20260102-000000Z", made.name, "something-else"}


def test_clearing_removes_samples_only(samples, as_, chat_of_a_real_customer):
    assert demo.clear() == 6
    c = as_("manager")
    assert c.get("/conversations?demo=true")["total"] == 0
    assert c.get(f"/conversations/{chat_of_a_real_customer}")["status"]


@pytest.fixture
def chat_of_a_real_customer(as_, worker):
    made = as_("manager").chat("02/12/26, 10:03 am - Someone: Hello\n02/12/26, 10:04 am - Else: Hi\n")["conversation"]["id"]
    worker()
    return made
