"""Request handling around every call: request ids, safe response headers, a size limit and the access log."""
from __future__ import annotations

import json
import logging
import logging.handlers
import time
import uuid
from pathlib import Path

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

access = logging.getLogger("astro.access")
JSON_LIMIT = 3 * 1024 * 1024
HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer", "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'", "Strict-Transport-Security": "max-age=31536000", "Cross-Origin-Resource-Policy": "same-origin"}


class Guard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id, started, status, path = uuid.uuid4().hex[:12], time.monotonic(), 0, scope["path"]
        scope.setdefault("state", {})["request_id"] = request_id
        docs = path.startswith("/api/docs")

        async def reply(message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-Id"] = request_id
                for k, v in HEADERS.items():
                    if not (docs and k == "Content-Security-Policy"):
                        headers.setdefault(k, v)
                headers.setdefault("Cache-Control", "no-store")
            await send(message)

        try:
            size = Headers(scope=scope).get("content-length", "0")
            if size.isdigit() and int(size) > JSON_LIMIT and "/uploads/" not in path:
                return await JSONResponse({"error": {"code": "request_too_large", "message": "This request is too large.", "details": None}}, 413)(scope, receive, reply)
            await self.app(scope, receive, reply)
        finally:
            route = scope.get("route")
            access.info(json.dumps({  # the route pattern and ids only; never bodies, queries or tokens
                "id": request_id, "method": scope["method"], "route": getattr(route, "path", None) or path, "ids": {k: str(v) for k, v in (scope.get("path_params") or {}).items()}, "status": status,
                "ms": round((time.monotonic() - started) * 1000), "user": scope["state"].get("user_id"), "ip": (scope.get("client") or ["unknown"])[0],
            }))


def setup(folder: Path, level: str, name: str) -> None:
    """Readable output on the console and rotating files on disk."""
    folder.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger("astro")
    root.setLevel(level)
    root.propagate = False
    if root.handlers:
        return
    plain = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    console = logging.StreamHandler()
    file = logging.handlers.RotatingFileHandler(folder / f"{name}.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    for h in (console, file):
        h.setFormatter(plain)
        root.addHandler(h)
    if name == "api":
        log = logging.handlers.RotatingFileHandler(folder / "access.log", maxBytes=10_000_000, backupCount=10, encoding="utf-8")
        log.setFormatter(logging.Formatter('{"at":"%(asctime)s","request":%(message)s}'))
        access.addHandler(log)
        access.propagate = False
