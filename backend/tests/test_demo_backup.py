"""The sample data loader and backup with recovery."""
from __future__ import annotations

import itertools
import json
import re
import subprocess
import sys
from contextlib import nullcontext
from datetime import date

import httpx
import pytest
from sqlalchemy import func, select

from app import backup, demo, seed
from app import models as m
from app.core import storage
from app.core.config import get_settings
from app.core.db import session_scope
from app.worker.runner import Worker

from .conftest import SCHEMA

DECIDED = {"wa01", "wa02", "wa06", "wa07", "wa08", "ca03", "ca06"}  # all samples without a sound file on which somebody decides
LOADED = sorted(DECIDED | {"wa05", "wa15", "ca07"})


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
    loader = demo.Loader(http, get_settings().datasets_dir, set(LOADED), said.append)
    loader.run()
    yield loader, said
    patch.undo()


def test_samples_are_loaded_and_marked(samples, as_):
    loader, said = samples
    assert loader.failed == [] and loader.skipped == [] and sorted(loader.made) == LOADED, said
    c = as_("manager")
    shown = c.get("/conversations?demo=true&limit=100")["items"]
    assert len(shown) == len(LOADED) and all(x["is_demo"] and x["status"] == "analysed" for x in shown)
    assert not [x for x in c.get("/conversations?limit=100")["items"] if x["id"] in loader.made.values()]
    names = {x["staff"]["name"] for x in shown}
    assert "Riya Sharma" in names and "Jyotishi Kavita" in names
    report = c.get(f"/conversations/{loader.made['ca03']}/customer-report")
    assert report["status"] == "in_review"
    assert c.get(f"/conversations/{loader.made['ca06']}/customer-report")["status"] == "rejected"
    state = lambda name: {f["status"] for f in c.get(f"/conversations/{loader.made[name]}/analysis")["findings"]}  # noqa: E731
    assert "escalated" in state("wa02") and "resolved" in state("wa07")
    assert [x["conversation_id"] for x in c.get("/claims?state=decided&demo=true&limit=100")["items"]] == [loader.made["wa08"]]
    assert [x["conversation_id"] for x in c.get("/follow-ups?demo=true&status=done&limit=100")["items"]] == [loader.made["wa06"]]


def test_every_number_on_the_overview_is_the_length_of_the_list_behind_it(samples, as_):
    """Somebody who opens "15 open flags" must find 15, however old they are."""
    get = as_("manager").get
    length = lambda path: get(f"{path}&demo=true&limit=1")["total"]  # noqa: E731
    lists = {"conversations": length("/conversations?attention=true"), "high_risk_flags": length("/findings?category=risk&severity=high&status=open"), "escalated_flags": length("/findings?category=risk&status=escalated"),
             "pending_follow_ups": length("/follow-ups?status=active"), "statements_to_review": length("/claims?state=to_review"), "contradicted_statements": length("/claims?state=contradicted"), "reports_to_approve": length("/customer-reports?status=in_review")}
    assert all(lists.values()), lists
    for period in ("", "&since=2026-12-01T00:00:00Z", "&since=2001-01-01T00:00:00Z&until=2001-02-01T00:00:00Z"):
        shown = get(f"/analytics/dashboard?demo=true{period}")["attention"]
        assert {k: shown[k] for k in lists} == lists, period or "all time"
    assert shown["unanswered_questions"] == shown["partly_answered"] == 0, "questions belong to the period"


def test_results_can_be_written_as_files(samples, http, tmp_path):
    assert demo.export(http, get_settings().datasets_dir, tmp_path, lambda _: None) == len(LOADED)
    overview = (tmp_path / "README.md").read_text("utf-8")
    assert re.search(r"\| wa01 \|.* s \| \d+ s \| \[text", overview)  # how long reading and analysing took
    assert "fixed rules only" in overview and all(f"| {n} |" in overview for n in LOADED)
    for file in re.findall(r"\]\(([^)]+)\)", overview):
        assert (tmp_path / file).stat().st_size > 100, file
    assert (tmp_path / "wa02" / "internal-report.pdf").read_bytes().startswith(b"%PDF")
    assert "M1 " in (tmp_path / "wa02" / "text-as-read.txt").read_text("utf-8")
    draft = (tmp_path / "ca03" / "customer-summary-draft.txt").read_text("utf-8")  # waits for approval, so it is only a draft
    assert draft.startswith("DRAFT. Not approved") and "score" not in draft.lower()
    assert not (tmp_path / "ca03" / "customer-summary.pdf").exists() and not (tmp_path / "wa01" / "customer-summary-draft.txt").exists()


def test_a_second_run_adds_only_what_is_missing(samples, http, as_, monkeypatch, tmp_path):
    """Loading takes hours on a small computer. A sample whose analysis failed once stayed without a result for good, and so did the decisions when somebody stopped the loading."""
    def load(*names):
        loader = demo.Loader(http, get_settings().datasets_dir, set(names), lambda text: None)
        loader.run()
        return loader

    def there(name):
        title = json.loads((get_settings().datasets_dir / "whatsapp" / f"{name}.json").read_text("utf-8"))["title"]
        return [x for x in c.get("/conversations?demo=true&limit=100")["items"] if x["title"] == title]

    c = as_("manager")
    assert load("wa01", "ca03").made == {}
    for name in ("wa02", "wa05"):
        c.post(f"/conversations/{there(name)[0]['id']}/delete", {"reason": "The test starts without it"}, 204)
    with monkeypatch.context() as patch:
        patch.setattr(get_settings(), "language_model", True)
        patch.setattr(get_settings(), "models_dir", tmp_path)  # no model in there
        assert load("wa02").failed == ["wa02"] and [x["status"] for x in there("wa02")] == ["needs_review"]
    with monkeypatch.context() as patch:
        chat = demo.Loader.chat
        patch.setattr(demo.Loader, "chat", lambda self, name, label: chat(self, name, label) if name == "wa02" else (_ for _ in ()).throw(KeyboardInterrupt))
        with pytest.raises(KeyboardInterrupt):
            load("wa02", "wa05")
    assert [x["status"] for x in there("wa02")] == ["analysed"], "the failed one was repeated and is there once"
    findings = lambda: {f["status"]: f["id"] for f in c.get(f"/conversations/{there('wa02')[0]['id']}/analysis")["findings"]}  # noqa: E731
    assert "escalated" in findings(), "decided at once, not at the end"
    assert sorted(load("wa02", "wa05").made) == ["wa05"]

    c.post(f"/conversations/{there('wa02')[0]['id']}/delete", {"reason": "The test starts without it"}, 204)
    with monkeypatch.context() as patch:  # stopped while the server finished the analysis by itself
        patch.setattr(demo.Loader, "_escalated", lambda self, conversation: (_ for _ in ()).throw(KeyboardInterrupt))
        with pytest.raises(KeyboardInterrupt):
            load("wa02")
    assert "escalated" not in findings()
    assert load("wa02").made == {} and "escalated" in findings(), "only the decision was missing"
    c.patch(f"/findings/{findings()['escalated']}", {"status": "resolved", "reason": "Talked about it"})
    load("wa02")
    assert "escalated" not in findings(), "what a person decided later stays"

    for problem, words in ((httpx.ConnectError("gone"), "no longer answers.*same command again"), (KeyboardInterrupt(), "Stopped.*same command again")):
        with monkeypatch.context() as patch:
            patch.setattr(sys, "argv", ["demo", "load"])
            patch.setattr(demo, "connect", lambda address: nullcontext(http))
            patch.setattr(demo.Loader, "run", lambda self, problem=problem: (_ for _ in ()).throw(problem))
            with pytest.raises(SystemExit, match=words):
                demo.main()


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
    assert demo.clear() == len(LOADED)
    c = as_("manager")
    assert c.get("/conversations?demo=true")["total"] == 0
    assert c.get(f"/conversations/{chat_of_a_real_customer}")["status"]


@pytest.fixture
def chat_of_a_real_customer(as_, worker):
    made = as_("manager").chat("02/12/26, 10:03 am - Someone: Hello\n02/12/26, 10:04 am - Else: Hi\n")["conversation"]["id"]
    worker()
    return made
