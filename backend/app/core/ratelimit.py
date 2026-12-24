"""Request limits per client. Held in memory: with several API processes, use the reverse proxy's limits as well."""
from __future__ import annotations

import threading
import time

from .errors import AppError


class Limiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str], tuple[float, float]] = {}

    def check(self, group: str, client: str, per_minute: int) -> None:
        """Token bucket: short bursts are fine, a steady flood is not."""
        now, key = time.monotonic(), (group, client)
        with self._lock:
            tokens, last = self._buckets.get(key, (float(per_minute), now))
            tokens = min(float(per_minute), tokens + (now - last) * per_minute / 60)
            allowed = tokens >= 1
            self._buckets[key] = (tokens - 1 if allowed else tokens, now)
            if len(self._buckets) > 20_000:  # forget clients that have been quiet
                self._buckets = {k: v for k, v in self._buckets.items() if now - v[1] < 120}
        if not allowed:
            wait = max(1, int((1 - tokens) * 60 / per_minute) + 1)
            raise AppError(429, "too_many_requests", f"Too many requests. Try again in {wait} seconds.", {"retry_after": wait})

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


limiter = Limiter()
