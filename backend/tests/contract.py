"""What the server accepts and answers, for the Android app's own tests.

The app is tested without a server. So that its tests cannot drift away from the real one, this module keeps a contract:
every address with the fields it accepts, and real answers. With ASTRO_RECORD_ANSWERS=<folder> all answers given during the
server tests are looked at, and for each address the few are kept that together show every field in every state it can have:
filled, empty, or missing. Then `python -m tests.contract <folder>` joins the parts of all test groups into one file.

Long texts are shortened, lists keep only entries that show something new, and session tokens are left out.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from app.core.config import PROJECT_ROOT

FILE = PROJECT_ROOT / "android/app/src/test/resources/contract.json"
PREFIX = "/api/v1"
MOST = 12  # answers for one address
_SECRET = ("access_token", "refresh_token")
_FREE = {"actual", "anchors", "areas", "attributes", "corrected", "detail", "details", "expected", "original", "scale", "sentiment", "suggestions", "value", "versions"}  # names inside depend on the content
Shape = set[tuple[str, str]]


def shape(value, path: str = "") -> Shape:
    """Every place in an answer with the kind of value found there. An empty value, an empty list and a missing name are kinds of their own."""
    if isinstance(value, dict):
        free = path.rsplit(".", 1)[-1] in _FREE
        return {(path, "object" if free else "object with " + " ".join(sorted(value)))}.union(*(shape(v, f"{path}.{'*' if free else k}") for k, v in value.items()))
    if isinstance(value, list):
        return {(path, "list" if value else "no entries")}.union(*(shape(v, f"{path}[]") for v in value))
    kind = "empty" if value is None else "yes or no" if isinstance(value, bool) else "number" if isinstance(value, int | float) else "text"
    return {(path, kind)}


def essence(value, key: str = ""):
    """A real answer in a small size."""
    if isinstance(value, dict):
        return {k: essence(v, k) for k, v in value.items()}
    if isinstance(value, list):
        kept, seen = [], set()
        for x in map(essence, value):
            found = shape(x)
            if not kept or (found - seen and len(kept) < 6):
                kept.append(x)
                seen |= found
        return kept
    if isinstance(value, str):
        return "left-out" if key in _SECRET else value if len(value) <= 200 else value[:180] + " …"
    return value


def add(answers: dict[str, list], address: str, answer) -> None:
    """Keeps an answer if it shows a field in a state that the kept ones do not show."""
    kept = answers.setdefault(address, [])
    small = essence(answer)
    if shape(small) - set().union(*map(shape, kept)) and len(kept) < MOST:
        kept.append(small)


class Recorder:
    def __init__(self, app):
        self.app, self.answers = app, {}

    def address(self, method: str, path: str) -> str | None:
        plain = path.split("?")[0]
        for template, operations in self.app.openapi()["paths"].items():
            if method.lower() in operations and re.fullmatch(re.sub(r"\{\w+\}", "[^/]+", template), PREFIX + plain):
                if "{" not in template or not any(PREFIX + plain == other for other in self.app.openapi()["paths"]):
                    return f"{method} {template.removeprefix(PREFIX)}"
        return None

    def note(self, method: str, path: str, answer) -> None:
        if address := self.address(method, path):
            add(self.answers, address, answer)

    def write(self, folder: str, part: str) -> None:
        Path(folder).mkdir(parents=True, exist_ok=True)
        (Path(folder) / f"{part}.json").write_text(json.dumps(self.answers, ensure_ascii=False), encoding="utf-8")


def accepted(app) -> dict[str, dict]:
    """Each address with the names it understands. Unknown names in a body are refused by the server."""
    spec = app.openapi()
    out = {}
    for template, operations in spec["paths"].items():
        for method, operation in operations.items():
            body = (((operation.get("requestBody") or {}).get("content") or {}).get("application/json") or {}).get("schema") or {}
            fields = spec["components"]["schemas"].get(body.get("$ref", "").rsplit("/", 1)[-1]) or {}
            out[f"{method.upper()} {template.removeprefix(PREFIX)}"] = {"query": sorted(p["name"] for p in operation.get("parameters", []) if p["in"] == "query"), "fields": sorted(fields.get("properties", {})), "required": sorted(fields.get("required", []))}
    return dict(sorted(out.items()))


def read() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.is_file() else {"accepted": {}, "answers": {}}


def save(accepts: dict, answers: dict) -> None:
    """One line for each address, so that a change is easy to see in the history."""
    rows = lambda d: ",\n".join(f"  {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(d.items()))  # noqa: E731
    FILE.write_text('{\n "accepted": {\n' + rows(accepts) + '\n },\n "answers": {\n' + rows(answers) + "\n }\n}\n", encoding="utf-8", newline="\n")


def join(folder: str) -> dict[str, list]:
    out: dict[str, list] = {}
    for part in sorted(Path(folder).glob("*.json")):
        for address, answers in json.loads(part.read_text(encoding="utf-8")).items():
            for a in answers:
                add(out, address, a)
    return out


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUTF8", "1")
    from .conftest import application

    found = join(sys.argv[1])
    save(accepted(application), found)
    print(f"{len(found)} addresses with real answers, {sum(map(len, found.values()))} answers, {FILE.stat().st_size // 1024} KB")
