"""Writes the parts of the documentation that must match the code: endpoints, tables, settings, models and licences.

    python -m app.reference            writes the lists into docs/
    python -m app.reference --check    only says whether they are up to date (used by the tests)

The lists stand between two marker lines. Everything around them is written by hand and is not touched.
"""
from __future__ import annotations

import inspect
import json
import re
import sys
import tomllib
from importlib import metadata

from .core.config import PROJECT_ROOT, Settings

DOCS = PROJECT_ROOT / "docs"
GROUPS = {
    "auth": "Sign-in and account", "uploads": "File uploads", "conversations": "Conversations and messages", "analysis": "Results, risks, statements and follow-ups", "customer_reports": "Customer summaries", "knowledge": "Knowledge base",
    "analytics": "Management analytics", "evaluation": "Quality tests and corrections", "meet": "Google Meet", "admin": "Administration", "main": "Health checks",
}


def _cell(text: object) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def table(head: list[str], rows: list[list]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(_cell(c) for c in row) + " |" for row in rows)])


def _needs(route) -> str:
    """The permissions an endpoint asks for, read from its dependencies and its source."""
    from .api.deps import current

    def below(d):
        yield d
        for x in d.dependencies:
            yield from below(x)

    calls = [d.call for d in below(route.dependant)]
    always = [p for call in calls for p in getattr(call, "permissions", ())]
    source = inspect.getsource(route.endpoint)
    said = [f"`{p}`" for p in always]
    for either, need in re.findall(r"(?:if not ([^\n]*):\n\s*)?user\.need\(\"([a-z_.]+)\"\)", source):
        names = dict.fromkeys([*re.findall(r"can\(\"([a-z_.]+)\"\)", either), need])
        said.append(" or ".join(f"`{n}`" for n in names))
    if said:
        return ", ".join(dict.fromkeys(said))
    return "signed in" if current in calls else "none"


def _routes(routes):
    """All endpoints, also those of routers inside routers."""
    from fastapi.routing import APIRoute

    for r in routes:
        if isinstance(r, APIRoute):
            yield r
        elif inner := getattr(r, "original_router", None):
            yield from _routes(inner.routes)


def endpoints() -> str:
    from .main import app

    groups: dict[str, list[list]] = {}
    for r in _routes(app.routes):
        for method in sorted(r.methods - {"HEAD"}):
            groups.setdefault(r.endpoint.__module__.rsplit(".", 1)[-1], []).append([f"`{method}`", f"`{r.path.removeprefix('/api/v1')}`", (inspect.getdoc(r.endpoint) or "").split("\n\n")[0], _needs(r)])
    total = sum(map(len, groups.values()))
    return f"{total} endpoints.\n\n" + "\n\n".join(f"### {GROUPS.get(name, name)}\n\n" + table(["Method", "Path", "What it does", "Permission"], rows) for name, rows in groups.items())


def roles() -> str:
    """Who may do what."""
    from .core.permissions import PERMISSIONS, ROLES

    head = ["Permission", "Allows", *(name for name, _, _ in ROLES.values())]
    return table(head, [[f"`{key}`", text, *("yes" if key in granted else "" for _, _, granted in ROLES.values())] for key, text in PERMISSIONS.items()])


def scoring_rubrics() -> str:
    """The three default rubrics, in full."""
    from .domain import rubrics

    judge = {"rule": "fixed rule", "hybrid": "fixed rule, language model when the wording is unclear", "model": "language model"}
    parts = []
    for key, build in rubrics.DEFAULTS.items():
        r = build()
        text = [f"### {r['name']}"] + ([r["note"]] if r.get("note") else [])
        text.append(table(["Parameter", "Weight", "Why it is judged"], [[p["name"], f"{p['weight']}%", p["why"]] for p in r["parameters"]]))
        if key != "call":  # the same as WhatsApp
            for p in r["parameters"]:
                text.append(f"**{p['name']}, {p['weight']}%.** Strong: {p['strong']} Weak: {p['weak']}")
                text.append(table(["Behaviour", "Counts as yes", "Counts as no", "Decided by", "Counts"], [
                    [c["text"], c["yes"], c["no"], judge[c["source"].split(":")[0]], {0.5: "half", 1.0: "once", 2.0: "twice"}[c["weight"]]] for c in p["criteria"]]))
        parts.append("\n\n".join(text))
    return "\n\n".join(parts)


def tables() -> str:
    from . import models
    from .core.db import Base

    about = {c.__tablename__: (c.__doc__ or "").strip().split("\n\n")[0] for c in vars(models).values() if inspect.isclass(c) and hasattr(c, "__tablename__")}
    parts = []
    for t in Base.metadata.sorted_tables:
        rows = []
        for c in t.columns:
            marks = ["primary key"] if c.primary_key else []
            marks += [f"→ `{f.column.table.name}.{f.column.name}`" for f in c.foreign_keys]
            marks += ["unique"] if c.unique else []
            rows.append([f"`{c.name}`", str(c.type).lower(), "" if c.nullable else "yes", ", ".join(marks)])
        text = about.get(t.name, "")
        parts.append(f"### {t.name}\n\n" + (f"{text}\n\n" if text and not text.startswith(t.name) else "") + table(["Column", "Type", "Required", "Notes"], rows))
    return f"{len(parts)} tables.\n\n" + "\n\n".join(parts)


def settings() -> str:
    """Every setting with its default and the comment beside it. Secrets have no default and are never shown."""
    source = inspect.getsource(Settings).splitlines()
    rows = []
    for line in source:
        if m := re.match(r"\s+([a-z_]+): ([^=#]+?)(?: = ([^#]+?))?\s*(?:#\s*(.+))?$", line):
            name, kind, default, note = m.groups()
            if name == "model_config":
                continue
            default = (default or "must be set").strip()
            if default == 'SecretStr("")':
                default = "must be set"
            default = default.replace('("llama-server.exe" if os.name == "nt" else "llama-server")', '"llama-server"')
            rows.append([f"`ASTRO_{name.upper()}`", kind.replace("Literal", ""), f"`{default}`" if default != "must be set" else default, note or ""])
    return table(["Setting", "Type", "Default", "Meaning"], rows)


def ai_models() -> str:
    found = json.loads((PROJECT_ROOT / "models" / "manifest.json").read_text("utf-8"))["models"]
    use = {"runtime": "in the product", "build": "converted during setup", "test": "test recordings only"}
    return table(["Model", "Used for", "Where", "Licence", "Publisher", "Version (fixed)"], [
        [x["base_model"], x["role"], use.get(x["stage"], x["stage"]), x["license"], x["publisher"], f"`{x['revision'][:12]}`" if x.get("revision") else "SHA-256 of the file"] for x in found])


def python_packages() -> str:
    """The packages the server needs, with the licence each package states about itself."""
    lock = PROJECT_ROOT / "backend" / "requirements.lock"
    found = {name: (version, where or "") for name, version, where in re.findall(r"^([A-Za-z0-9_.\-]+)==(\S+)(?: ; ([^\\\n]+))?", lock.read_text("utf-8"), re.MULTILINE)}
    windows = {"colorama": ("BSD-3-Clause", "Coloured text in the Windows terminal"), "tzdata": ("Apache-2.0", "Time zones, which Windows does not include")}
    rows = []
    for name, (version, where) in sorted(found.items(), key=lambda x: x[0].lower()):
        if "== 'emscripten'" in where:  # only for Python inside a browser
            continue
        if "== 'win32'" in where:  # the same list on every system
            rows.append([name, version, windows[name][0], windows[name][1] + " (Windows only)"])
            continue
        d = metadata.distribution(name)
        said = d.metadata.get("License-Expression") or ", ".join(c.rsplit("::", 1)[-1].strip() for c in d.metadata.get_all("Classifier") or [] if c.startswith("License ::")) or (d.metadata.get("License") or "").splitlines()[0:1]
        said = said if isinstance(said, str) else (said[0] if said else "")
        rows.append([d.metadata["Name"], d.version, said[:80] or "see the package", (d.metadata.get("Summary") or "")[:110]])
    return table(["Package", "Version", "Licence", "Purpose"], rows)


def android_libraries() -> str:
    d = tomllib.loads((PROJECT_ROOT / "android" / "gradle" / "libs.versions.toml").read_text("utf-8"))
    licences = {"junit:": "EPL-1.0", "org.robolectric": "MIT"}
    rows = [[f"`{x['module']}`", d["versions"].get((x.get("version") or {}).get("ref", ""), f"from Compose BOM {d['versions']['composeBom']}"), next((v for k, v in licences.items() if x["module"].startswith(k)), "Apache-2.0"),
             "tests only" if any(w in x["module"] for w in ("test", "junit", "robolectric", "mockwebserver", "okhttp-tls")) else "in the app"] for x in d["libraries"].values()]
    return table(["Library", "Version", "Licence", "Where"], rows)


def cases() -> str:
    """Every labelled case with what a right result looks like."""
    from .services.analytics import FINDING_LABELS

    def rows(pattern: str, make):
        found = [json.loads(p.read_text("utf-8")) for p in sorted((PROJECT_ROOT / "datasets").glob(pattern))]
        return [[f"`{d['id']}`", d["title"], *make(d)] for d in found]

    def conversation(d):
        asked = [v[0] for v in d["questions"].values()]
        open_ = sum(a in ("unanswered", "partly") for a in asked)
        questions = "none" if not asked else f"{len(asked)}, all answered" if not open_ else f"{len(asked)}, {open_} of them not or only partly answered"
        return [d["type"], questions, ", ".join(FINDING_LABELS.get(f.split("/")[0], f.replace("_", " ")).lower() for f in d["findings"]) or "none", "not checked" if "score" not in d else "no overall score" if d["score"] is None else "{} to {}".format(*d["score"])]

    talks = ["Case", "Title", "Type", "Customer questions", "Warnings expected", "Score expected"]
    media = ["Case", "Title", "What it tests"]
    parts = [("Chats, development set", talks, rows("whatsapp/wa*.json", conversation)), ("Calls and consultations, development set", talks, rows("calls/ca*.json", conversation)),
             ("Second set, unseen until it was measured", talks, rows("whatsapp/hw*.json", conversation) + rows("calls/hc*.json", conversation)),
             ("Screenshots", media, rows("screenshots/*.json", lambda d: [d["purpose"]])), ("Recordings", media, [r for folder in ("audio", "audio/held_out", "audio/long") for r in rows(f"{folder}/*.json", lambda d: [d["purpose"]])])]
    return f"{sum(len(r) for _, _, r in parts)} cases.\n\n" + "\n\n".join(f"### {name}\n\n{table(head, r)}" for name, head, r in parts)


PARTS = {
    "API_DOCUMENTATION.md": {"roles": roles, "endpoints": endpoints}, "DATABASE_ARCHITECTURE.md": {"tables": tables}, "DEPLOYMENT_GUIDE.md": {"settings": settings},
    "EVALUATION_RUBRICS.md": {"rubrics": scoring_rubrics},
    "LICENSE_AND_DEPENDENCY_AUDIT.md": {"models": ai_models, "python": python_packages, "android": android_libraries},
    "TESTING_REPORT.md": {"cases": cases},
}


def fresh(text: str, name: str, content: str) -> str:
    start, end = f"<!-- begin: {name} (written by python -m app.reference) -->", f"<!-- end: {name} -->"
    if start not in text or end not in text:
        raise SystemExit(f"The marker lines for “{name}” are missing.")
    return text[:text.index(start) + len(start)] + "\n\n" + content + "\n\n" + text[text.index(end):]


def outdated(write: bool = False) -> list[str]:
    old = []
    for file, parts in PARTS.items():
        path = DOCS / file
        text = now = path.read_text("utf-8").replace("\r\n", "\n")
        for name, make in parts.items():
            now = fresh(now, name, make())
        if now != text:
            old.append(file)
            if write:
                path.write_text(now, "utf-8", newline="\n")
    return old


def main() -> None:
    check = "--check" in sys.argv
    found = outdated(write=not check)
    print(("Out of date: " if check else "Written: ") + ", ".join(found) if found else "Everything is up to date.")
    if check and found:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
