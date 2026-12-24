"""Small jobs for the tests of app.services.isolated. They run in a process of their own."""
import os
import time

from app.services.extraction import ExtractionError


def add(a, b, *, progress, extra=0):
    progress(40, "Adding")
    return {"sum": a + b + extra, "pid": os.getpid()}


def refuse(*, progress):
    raise ExtractionError("too_short", "This recording has less than half a second of sound.")


def fail(*, progress):
    raise ZeroDivisionError("a mistake in the code")


def crash(*, progress):
    os._exit(3)  # what a fault in native code or the system's memory guard looks like


def wait(folder, *, progress):
    progress(1, "Waiting")
    time.sleep(60)
    (folder / "finished").write_text("too late")
