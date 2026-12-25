"""The background worker: takes jobs from the queue one at a time, because one heavy model at a time fits in memory.

    python -m app.worker.runner            keeps running
    python -m app.worker.runner --drain    finishes the waiting jobs, then stops
    python -m app.worker.runner --check    says whether a worker is running (for health checks)
"""
from __future__ import annotations

import argparse
import gc
import logging
import os
import signal
import socket
import threading
import time
import uuid
from datetime import datetime, timedelta

from sqlalchemy import case, select, update
from sqlalchemy.exc import OperationalError

from .. import models as m
from ..core import audit, weblog
from ..core.config import PROJECT_ROOT, get_settings
from ..core.db import session_scope
from ..core.errors import AppError
from ..core.resources import memory_mb
from ..core.security import now
from ..services import jobs, pipeline
from ..services.extraction import ExtractionError
from ..services.llm import LlmError

log = logging.getLogger("astro.worker")
LOW_PRIORITY = ("evaluation_run", "retention")


class Cancelled(Exception):
    pass


class LostJob(Exception):
    """Another worker took over because this one looked dead."""


class Worker:
    def __init__(self, name: str | None = None):
        self.name = name or f"{socket.gethostname()}-{os.getpid()}"
        self.stopping = threading.Event()
        self.job_id: uuid.UUID | None = None
        self._last_check = 0.0
        self._idle_since = time.monotonic()
        self._loaded = False

    # ------------------------------------------------------------ queue

    def claim(self) -> tuple[uuid.UUID, str] | None:
        """Takes the next waiting job. SKIP LOCKED lets several workers share the queue safely."""
        with session_scope() as s:
            job = s.scalar(select(m.Job).where(m.Job.status == "queued", m.Job.run_after <= now()).order_by(case((m.Job.kind.in_(LOW_PRIORITY), 1), else_=0), m.Job.run_after).with_for_update(skip_locked=True).limit(1))
            if job is None:
                return None
            job.status, job.worker, job.attempts, job.stage, job.progress = "running", self.name, job.attempts + 1, "Starting", 0
            job.started_at = job.heartbeat_at = now()
            return job.id, job.kind

    def recover(self) -> int:
        """Puts jobs back in the queue when the worker that ran them stopped without finishing."""
        limit = now() - timedelta(seconds=get_settings().job_stale_seconds)
        count = 0
        with session_scope() as s:
            for job in s.scalars(select(m.Job).where(m.Job.status == "running", m.Job.heartbeat_at < limit).with_for_update(skip_locked=True)):
                log.warning("job %s (%s) was interrupted", job.id, job.kind)
                self._failed(s, job, "interrupted", "Processing was interrupted.", retry=True)
                count += 1
        return count

    def beat(self) -> None:
        """Runs beside the job. Tells others that this worker is alive."""
        pause = get_settings().job_heartbeat_seconds
        while not self.stopping.wait(pause):
            try:
                with session_scope() as s:
                    self._alive(s)
                    if self.job_id:
                        s.execute(update(m.Job).where(m.Job.id == self.job_id, m.Job.worker == self.name, m.Job.status == "running").values(heartbeat_at=now()))
            except Exception:
                log.exception("heartbeat failed")

    def _alive(self, s) -> None:
        value = {"at": now().isoformat(), "name": self.name}
        row = s.get(m.SystemSetting, "worker_heartbeat")
        if row:
            row.value = value
        else:
            s.add(m.SystemSetting(key="worker_heartbeat", value=value))

    # ------------------------------------------------------------ one job

    def progress(self, percent: int, stage: str) -> None:
        """Saved at most once a second. Also the point where a cancelled job stops."""
        at = time.monotonic()
        if at - self._last_check < 1 and percent < 95:
            return
        self._last_check = at
        with session_scope() as s:
            changed = s.execute(update(m.Job).where(m.Job.id == self.job_id, m.Job.worker == self.name, m.Job.status == "running").values(progress=max(0, min(99, percent)), stage=stage[:120], heartbeat_at=now())).rowcount
            if not changed:
                state = s.execute(select(m.Job.status, m.Job.worker).where(m.Job.id == self.job_id)).first()
                raise Cancelled() if state and state.status == "cancelled" else LostJob()

    def execute(self, job_id: uuid.UUID) -> str:
        self.job_id, self._last_check = job_id, 0.0
        with session_scope() as s:
            job = s.get(m.Job, job_id)
            kind, conversation_id, payload, created_by = job.kind, job.conversation_id, dict(job.payload), job.created_by
        started = time.monotonic()
        log.info("job %s (%s) started", job_id, kind)
        try:
            self._make_room(kind)
            result = self._handle(kind, conversation_id, payload, created_by)
            with session_scope() as s:
                done = s.execute(update(m.Job).where(m.Job.id == job_id, m.Job.worker == self.name, m.Job.status == "running").values(status="succeeded", progress=100, stage="Finished", result=result or {}, finished_at=now(), error_code=None, error_message=None)).rowcount
            log.info("job %s (%s) %s after %.1f s", job_id, kind, "finished" if done else "result kept, but the job had been cancelled", time.monotonic() - started)
            return "succeeded"
        except Cancelled:
            log.info("job %s cancelled", job_id)
            return "cancelled"
        except LostJob:
            log.warning("job %s was taken over by another worker", job_id)
            return "lost"
        except (ExtractionError, LlmError, AppError) as exc:
            retry = exc.status >= 500 if isinstance(exc, AppError) else getattr(exc, "retryable", False)
            log.warning("job %s failed: %s", job_id, exc.code)
            return self._give_up(job_id, exc.code, exc.message, retry)
        except (OperationalError, MemoryError, OSError):
            log.exception("job %s failed", job_id)
            return self._give_up(job_id, "temporary_problem", "A temporary problem stopped the processing.", True)
        except Exception:
            log.exception("job %s failed", job_id)
            return self._give_up(job_id, "processing_error", "Processing failed because of an unexpected problem. It has been logged.", True)
        finally:
            self.job_id = None
            self._idle_since, self._loaded = time.monotonic(), True

    def _give_up(self, job_id: uuid.UUID, code: str, message: str, retry: bool) -> str:
        with session_scope() as s:
            job = s.scalar(select(m.Job).where(m.Job.id == job_id, m.Job.status == "running", m.Job.worker == self.name).with_for_update())
            return self._failed(s, job, code, message, retry) if job else "cancelled"

    def _failed(self, s, job: m.Job, code: str, message: str, retry: bool) -> str:
        if retry and job.attempts < job.max_attempts:
            wait = 20 * 2 ** (job.attempts - 1)
            job.status, job.stage, job.run_after, job.error_code, job.error_message, job.worker = "queued", f"Trying again in {wait} seconds", now() + timedelta(seconds=wait), code, message, None
            return "retry"
        job.status, job.stage, job.error_code, job.error_message, job.finished_at = "failed", "Failed", code, message, now()
        title = None
        if job.conversation_id and (c := s.get(m.Conversation, job.conversation_id)):
            title = c.title
            c.status = "failed" if c.status == "extracting" else ("analysed" if s.scalar(select(m.Analysis.id).where(m.Analysis.conversation_id == c.id).limit(1)) else "needs_review") if c.status == "analysing" else c.status
        if job.kind == "ingest_knowledge" and (v := s.get(m.KnowledgeVersion, uuid.UUID(job.payload["version_id"]))):
            v.status, v.issues, title = "failed", [{"severity": "error", "message": message, "location": None}], v.document.title
        if job.created_by:
            pipeline.notify(s, [job.created_by], "job_failed", f"{jobs.LABELS.get(job.kind, 'Processing')} failed", f"“{title}”: {message}" if title else message, job.conversation_id)
        audit.record(s, "job.failed", entity_type="job", entity_id=job.id, kind=job.kind, code=code, attempts=job.attempts)
        return "failed"

    def _handle(self, kind: str, conversation_id, payload: dict, created_by) -> dict | None:
        if kind == "extract_whatsapp":
            return pipeline.extract_whatsapp(conversation_id, self.progress)
        if kind == "transcribe":
            return pipeline.transcribe(conversation_id, self.progress)
        if kind == "import_transcript":
            return pipeline.import_transcript(conversation_id, self.progress)
        if kind == "analyse":
            return pipeline.analyse(conversation_id, self.progress, created_by)
        if kind == "meet_import":
            return pipeline.import_meet(conversation_id, payload, self.progress)
        if kind == "ingest_knowledge":
            return pipeline.ingest_knowledge(uuid.UUID(payload["version_id"]), self.progress)
        if kind == "evaluation_run":
            from ..quality import runs

            return runs.execute(uuid.UUID(payload["run_id"]), self.progress)
        if kind == "retention":
            return pipeline.apply_retention()
        raise ExtractionError("unknown_job", f"This server does not know the job type “{kind}”.")

    # ------------------------------------------------------------ memory

    def _make_room(self, kind: str) -> None:
        """Models that the next job does not need are unloaded first."""
        from ..services import llm
        from ..services.ocr import engine
        from ..services.retrieval import embedder

        if kind != "extract_whatsapp":
            engine.release()
        if kind in ("extract_whatsapp", "transcribe", "ingest_knowledge") and memory_mb()[0] < 3000:
            llm.server.stop()
        if kind not in ("analyse", "evaluation_run"):
            embedder.release()
        gc.collect()

    def _rest(self) -> None:
        """After a quiet period every model is unloaded, so the computer gets its memory back."""
        if self._loaded and time.monotonic() - self._idle_since > get_settings().llm_idle_seconds:
            from ..services import llm
            from ..services.ocr import engine
            from ..services.retrieval import embedder

            llm.server.stop()
            engine.release()
            embedder.release()
            gc.collect()
            self._loaded = False

    # ------------------------------------------------------------ loop

    def daily(self) -> None:
        with session_scope() as s:
            jobs.enqueue(s, "retention", key=f"retention:{now().date().isoformat()}")

    def check_tests(self) -> None:
        """Starts the quick rule tests by itself after a change to rules, prompts or models."""
        from ..quality import runs

        with session_scope() as s:
            if runs.cases("development", s) and (reason := runs.due(s)):
                run, _ = runs.start(s, "development", trigger=f"Automatic, {reason}", rules_only=True)
                log.info("quality tests queued: %s", reason)

    def run(self, drain: bool = False) -> None:
        log.info("worker %s started", self.name)
        with session_scope() as s:
            self._alive(s)
        beat = threading.Thread(target=self.beat, daemon=True)
        beat.start()
        last_upkeep = 0.0
        try:
            while not self.stopping.is_set():
                if time.monotonic() - last_upkeep > 60:
                    last_upkeep = time.monotonic()
                    self.recover()
                    if not drain:
                        self.daily()
                claimed = self.claim()
                if claimed:
                    self.execute(claimed[0])
                    continue
                if drain:
                    break
                self._rest()
                self.stopping.wait(get_settings().worker_poll_seconds)
        finally:
            self.stopping.set()
            from ..services import llm

            llm.server.stop()
            log.info("worker %s stopped", self.name)


def alive() -> bool:
    """Whether a worker has reported lately. Used by health checks."""
    with session_scope() as s:
        row = s.get(m.SystemSetting, "worker_heartbeat")
        return bool(row and (now() - datetime.fromisoformat(row.value["at"])).total_seconds() < 90)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--drain", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        raise SystemExit(0 if alive() else "No worker has reported in the last 90 seconds.")
    weblog.setup(PROJECT_ROOT / ".runtime" / "logs", get_settings().log_level, "worker")
    worker = Worker()
    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: worker.stopping.set())
    if not args.drain:
        worker.check_tests()
    worker.run(args.drain)


if __name__ == "__main__":
    main()
