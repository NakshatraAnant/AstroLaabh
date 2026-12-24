"""Runs heavy media work in a short-lived process of its own.

Speech models keep memory after they are unloaded, and a crash in native code would end the whole worker. A separate
process gives all its memory back and can only fail by itself.
"""
from __future__ import annotations

import importlib
import logging
import multiprocessing as mp
import time
from collections.abc import Callable
from typing import Any

from .extraction import ExtractionError

log = logging.getLogger("astro.isolated")
STOPPED = "The processing stopped unexpectedly. The server may have run out of memory. Try again later, or choose the smaller speech model."


def _child(pipe, target: str, args: tuple, options: dict) -> None:
    module, name = target.rsplit(":", 1)
    try:
        result = getattr(importlib.import_module(module), name)(*args, **options, progress=lambda percent, stage: pipe.send(("progress", percent, stage)))
        pipe.send(("done", result, None))
    except ExtractionError as exc:
        pipe.send(("refused", exc.code, exc.message))
    except (BrokenPipeError, EOFError):
        pass  # the worker is gone, so nobody needs the result
    except MemoryError:
        pipe.send(("refused", "out_of_memory", "The server does not have enough free memory for this step. Try again later, or choose the smaller speech model."))
    except Exception as exc:
        log.exception("%s failed", target)
        pipe.send(("broke", type(exc).__name__, str(exc)[:500]))
    finally:
        pipe.close()


def run(target: str, *args: Any, progress: Callable[[int, str], None], silence_seconds: float = 1500, **options: Any) -> Any:
    """Calls "package.module:function" in a new process. `progress` may raise to cancel; the process then ends at once."""
    context = mp.get_context("spawn")
    ours, theirs = context.Pipe(duplex=False)
    process = context.Process(target=_child, args=(theirs, target, args, options), daemon=True, name=target.rsplit(":", 1)[1])
    process.start()
    theirs.close()
    heard, last = time.monotonic(), (0, "Starting")
    try:
        while True:
            if ours.poll(1.0):
                try:
                    kind, a, b = ours.recv()
                except EOFError:
                    process.join(5)
                    log.error("%s ended without a result, exit code %s", target, process.exitcode)
                    raise ExtractionError("processing_stopped", STOPPED) from None
                heard = time.monotonic()
                if kind == "done":
                    return a
                if kind == "refused":
                    raise ExtractionError(a, b)
                if kind == "broke":
                    raise RuntimeError(f"{a} in {target}: {b}")
                last = (a, b)
            elif time.monotonic() - heard > silence_seconds:
                raise ExtractionError("processing_stuck", "The processing made no progress for a long time and was stopped. Try again.")
            progress(*last)
    finally:
        if process.is_alive():
            process.join(3 if ours.closed else 0.5)
        if process.is_alive():
            process.kill()
            process.join(5)
        ours.close()
