"""The queue: retries, interrupted jobs, cancelling, and clear messages when something cannot work."""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app import models as m
from app.core.db import session_scope
from app.core.security import now
from app.services import jobs, pipeline
from app.services.extraction import ExtractionError
from app.services.llm import LlmError
from app.worker.runner import Worker

CHAT = "12/11/26, 10:03 am - Kiran Test: hello, price?\n12/11/26, 10:04 am - Alias employee: Namaste ji\n"


def job(job_id) -> m.Job:
    with session_scope() as s:
        return s.get(m.Job, job_id)


def ready_now(job_id) -> None:
    with session_scope() as s:
        s.execute(update(m.Job).where(m.Job.id == job_id).values(run_after=now()))


def test_temporary_problem_is_tried_again_then_reported(as_, monkeypatch):
    made = as_("employee").chat(CHAT)
    calls = []

    def broken(*_):
        calls.append(1)
        raise OSError("disk is busy")

    monkeypatch.setattr(pipeline, "extract_whatsapp", broken)
    w = Worker("w1")
    for attempt in (1, 2, 3):
        claimed = w.claim()
        assert str(claimed[0]) == made["job"]["id"]
        result = w.execute(claimed[0])
        assert result == ("failed" if attempt == 3 else "retry")
        ready_now(claimed[0])
    assert len(calls) == 3
    seen = as_("employee").get(f"/conversations/{made['conversation']['id']}")
    assert seen["status"] == "failed" and "disk is busy" not in str(seen)  # no internals in the app
    assert any(n["kind"] == "job_failed" for n in as_("employee").get("/notifications")["items"])


def test_failed_step_can_be_repeated_by_the_user(as_, worker, monkeypatch):
    made = as_("employee").chat(CHAT)
    with monkeypatch.context() as broken:
        broken.setattr(pipeline, "extract_whatsapp", lambda *_: (_ for _ in ()).throw(ExtractionError("unreadable", "This file could not be read.")))
        assert worker() == ["failed"]
    path = f"/conversations/{made['conversation']['id']}"
    assert as_("employee").get(path)["last_job"]["error"] == {"code": "unreadable", "message": "This file could not be read."}
    as_("employee").post(f"{path}/retry", expect=202)
    assert worker() == ["succeeded"] and as_("employee").get(path)["status"] == "needs_review"
    as_("employee").post(f"{path}/retry", expect=409)


def test_interrupted_job_is_picked_up_by_another_worker(as_, worker):
    made = as_("employee").chat(CHAT)
    dead = Worker("dead")
    claimed = dead.claim()[0]
    with session_scope() as s:
        s.execute(update(m.Job).where(m.Job.id == claimed).values(heartbeat_at=now() - timedelta(minutes=30)))
    assert Worker("next").recover() == 1
    ready_now(claimed)
    assert worker() == ["succeeded"]
    assert as_("employee").get(f"/jobs/{made['job']['id']}")["attempts"] == 2


def test_two_workers_never_take_the_same_job(as_):
    as_("employee").chat(CHAT), as_("employee").chat(CHAT)
    a, b = Worker("a"), Worker("b")
    first, second = a.claim(), b.claim()
    assert first and second and first[0] != second[0] and a.claim() is None
    assert a.execute(first[0]) == b.execute(second[0]) == "succeeded"


def test_cancelled_job_stops_at_the_next_step(as_, monkeypatch):
    made = as_("employee").chat(CHAT)
    w = Worker("w")

    def slow(conversation_id, progress):
        as_("employee").post(f"/jobs/{made['job']['id']}/cancel")
        w._last_check = 0
        progress(50, "Half way")
        raise AssertionError("should have stopped")

    monkeypatch.setattr(pipeline, "extract_whatsapp", slow)
    assert w.execute(w.claim()[0]) == "cancelled"
    assert as_("employee").get(f"/jobs/{made['job']['id']}")["status"] == "cancelled"
    as_("employee").post(f"/conversations/{made['conversation']['id']}/retry", expect=202)
    monkeypatch.undo()
    assert w.execute(w.claim()[0]) == "succeeded"


def test_missing_language_model_is_reported_not_faked(as_, worker, monkeypatch):
    c = as_("employee")
    made = c.chat(CHAT)["conversation"]["id"]
    worker()
    c.put(f"/conversations/{made}/speakers", {"assignments": [{"speaker": "Kiran Test", "role": "customer"}, {"speaker": "Alias employee", "role": "team"}]})
    c.post(f"/conversations/{made}/analyse", expect=202)
    monkeypatch.setattr(pipeline, "analyse", lambda *_: (_ for _ in ()).throw(LlmError("model_missing", "The language model file is not installed.", retryable=False)))
    assert worker() == ["failed"]
    seen = c.get(f"/conversations/{made}")
    assert seen["status"] == "needs_review" and seen["last_job"]["error"]["code"] == "model_missing"
    as_("reviewer").get(f"/conversations/{made}/analysis", 404)  # no invented result


def test_same_request_gives_one_job(database):
    with session_scope() as s:
        a, b = jobs.enqueue(s, "retention", key="retention:test"), jobs.enqueue(s, "retention", key="retention:test")
        assert a.id == b.id
        s.delete(a)


def test_expired_conversations_are_deleted_with_their_files(as_, worker):
    from app.core import storage

    made = as_("employee").chat(CHAT)["conversation"]["id"]
    worker()
    with session_scope() as s:
        media = s.scalar(select(m.Media).where(m.Media.conversation_id == made))
        s.execute(update(m.Conversation).where(m.Conversation.id == made).values(retain_until=now() - timedelta(days=1)))
    assert pipeline.apply_retention()["deleted"] >= 1
    as_("employee").get(f"/conversations/{made}", 404)
    with pytest.raises((storage.StorageError, OSError)):
        storage.read_all(media.storage_key, media.size)
    with session_scope() as s:
        assert s.scalar(select(m.AuditLog).where(m.AuditLog.action == "conversation.expired", m.AuditLog.entity_id == made))
