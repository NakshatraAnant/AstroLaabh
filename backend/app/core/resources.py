"""How much memory the machine has to spare. Used to pick a gentler mode instead of overloading a small computer."""
from __future__ import annotations

import ctypes
import os
import re
from pathlib import Path


def memory_mb() -> tuple[int, int]:
    """(available, total) physical memory in MB. (0, 0) when it cannot be read."""
    if os.name == "nt":
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "available", "page_total", "page_available", "virtual_total", "virtual_available", "extended")]

        status = Status()
        status.length = ctypes.sizeof(Status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.available >> 20, status.total >> 20
        return 0, 0
    try:
        text = Path("/proc/meminfo").read_text()
        found = {k: int(v) >> 10 for k, v in re.findall(r"^(MemAvailable|MemTotal):\s+(\d+)", text, re.MULTILINE)}
        return found.get("MemAvailable", 0), found.get("MemTotal", 0)
    except OSError:
        return 0, 0
