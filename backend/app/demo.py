"""Fills the app with sample conversations, so there is something to show and to practise with.

    python -m app.demo load                     needs a running server and worker (scripts\\start.ps1)
    python -m app.demo load --only wa02,ca01    chosen ones
    python -m app.demo load --only al01         a consultation of more than twenty minutes, which is only loaded when it is named
    python -m app.demo export --to folder       writes the results of the samples as files: text, reports, summaries
    python -m app.demo clear                    deletes all sample conversations again

Every person, message and recording is invented, and everything is marked as sample data, which the app shows and
counts separately from real conversations. The samples go through the same API, reading steps and analysis as a real
upload, so the results are what this installation really produces. Only the decisions that people would take (who
speaks, approving a summary, closing a flag) come from this file and are recorded under the demo accounts.
"""
from __future__ import annotations

import argparse
import json
import re
import ssl
import sys
import time
import uuid
from contextlib import suppress
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
from sqlalchemy import select

from . import models as m
from .core import audit
from .core.config import get_settings
from .core.db import session_scope
from .domain.wording import many

API = "/api/v1"
IST = "+05:30"
CONSENT = "Sample data: invented people, computer voices."

# What to load: (name, kind of upload, conversation type, who uploads it, team member, customer, days ago)
CHATS = [f"wa{n:02d}" for n in range(1, 17)]
PICTURES = [
    ("Two screenshots of one chat", ["sc14", "sc15"], "sales", "Riya Sharma", "Rohan", 4),
    ("Blurred screenshot, not checked yet", ["sc07"], "sales", None, None, 2),  # waits for a person on purpose
]
TALKS = [  # file, type, Google Meet, title, team member, customer, days ago
    ("au01", "consultation", False, "Career consultation, well explained", "Acharya Dev", "Anita", 20),
    ("ca02", "consultation", True, "Consultation with contradictory instructions", "Pandit Nilesh", "Rahul", 17),
    ("ca03", "consultation", True, "Consultation without a gemstone", "Jyotishi Kavita", "Meenal", 13),
    ("au04", "sales", False, "Sales call with background noise", "Riya Sharma", "Joseph", 10),
    ("ca05", "support", False, "Support call about a late order", "Arjun Nair", "Seema", 9),
    ("ca06", "consultation", True, "Consultation with a health promise", "Pandit Nilesh", "Suresh", 6),
    ("au06", "sales", False, "Hindi sales call, video file", "Kabir Mehta", "Sunil", 5),
    ("ca07", "consultation", True, "Unclear passages and an unknown speaker", "Jyotishi Kavita", None, 3),
    ("au05", "consultation", False, "Hard to understand, three voices", None, None, 1),  # waits for a person on purpose
    ("al01", "consultation", False, "Long consultation with Sunita", "Acharya Dev", "Sunita", 8),
]
ONLY_WHEN_NAMED = {"al01"}  # takes as long as all others together


class Refused(RuntimeError):
    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code, self.details = status, code, details


class Phone:
    """A demo account that talks to the API the way the app does."""

    def __init__(self, http: httpx.Client, email: str):
        from .api.auth import _issue

        self.http = http
        with session_scope() as s:
            user = s.scalar(select(m.User).where(m.User.email == email))
            if user is None:
                raise SystemExit("The demo accounts are missing. Run: python -m app.seed --demo")
            self.tokens = _issue(s, user, uuid.uuid4(), "Sample data setup")
            self.id = str(user.id)
            audit.record(s, "auth.login", actor=user.email, actor_id=user.id, entity_type="user", entity_id=user.id, by="sample data setup")

    def __call__(self, method: str, path: str, body=None, **more):
        answer = self.send(method, path, body, **more)
        return answer.json() if answer.content else None

    def send(self, method: str, path: str, body=None, **more) -> httpx.Response:
        for _ in range(60):
            answer = self.http.request(method, API + path, headers={"Authorization": f"Bearer {self.tokens['access_token']}"}, **({"json": body} if body is not None else {}), **more)
            if answer.status_code == 401:
                renewed = self.http.post(f"{API}/auth/refresh", json={"refresh_token": self.tokens["refresh_token"]})
                if renewed.status_code != 200:
                    break
                self.tokens = renewed.json()
            elif answer.status_code == 429:
                time.sleep(min(20.0, float(answer.headers.get("retry-after") or 5)))
            else:
                break
        if answer.status_code >= 400:
            error = answer.json().get("error", {}) if "json" in answer.headers.get("content-type", "") else {}
            raise Refused(answer.status_code, error.get("code", "error"), error.get("message", answer.text[:200]), error.get("details"))
        return answer

    def leave(self) -> None:
        """Signs out. A long sample can take an hour, and until then the other accounts' access has run out."""
        with suppress(Refused):
            self("POST", "/auth/logout")

    def upload(self, name: str, data: bytes) -> str:
        found = self("POST", "/uploads", {"file_name": name, "size": len(data)})
        for at in range(0, len(data), found["part_size"]):
            found = self("PUT", f"/uploads/{found['id']}?offset={at}", content=data[at:at + found["part_size"]])
        return found["id"]

    def wait(self, job: dict | None, limit: int = 3600) -> dict:
        """Follows a job like the progress screen does."""
        started, seen = time.monotonic(), None
        while job and job["status"] in ("queued", "running"):
            if time.monotonic() - started > limit:
                raise SystemExit(f"“{job['label']}” takes too long. Is the worker running?")
            if (state := (job["stage"], job["progress"])) != seen:
                seen = state
            time.sleep(1.0)
            job = self("GET", f"/jobs/{job['id']}")
        if job and job["status"] != "succeeded":
            raise Refused(500, (job["error"] or {}).get("code", job["status"]), (job["error"] or {}).get("message", "The job did not finish."))
        return job or {}


# ---------------------------------------------------------------- the material

def moved(text: str, today: date) -> str:
    """The chat exports are from November 2026. Whole weeks are added, so that they look recent and weekdays still fit."""
    weeks = (today - timedelta(days=2) - date(2026, 11, 30)).days // 7
    if weeks <= 0:
        return text

    def later(match: re.Match) -> str:
        day = datetime.strptime(match[2], "%d/%m/%y") + timedelta(weeks=weeks)
        return f"{match[1]}{day:%d/%m/%y},"

    return re.sub(r"(?m)^(\[?)(\d{2}/\d{2}/\d{2}),", later, text)


def _days_ago(days: int) -> str:
    return f"{(datetime.now() - timedelta(days=days)):%Y-%m-%d}T11:30:00{IST}"


# ---------------------------------------------------------------- loading

class Loader:
    def __init__(self, http: httpx.Client, folder: Path, only: set[str] | None = None, say=print):
        self.http, self.folder, self.only, self.say = http, folder, only, say
        self.phones: dict[str, Phone] = {}
        self.staff = {p["name"]: p for p in self.as_("manager")("GET", "/staff?demo=true")["items"]}
        self.made: dict[str, str] = {}
        self.failed: list[str] = []
        self.skipped: list[str] = []
        self.there: dict[str, list[dict]] = {}
        self.complete = 0  # samples that an earlier run has loaded

    def as_(self, role: str) -> Phone:
        if role not in self.phones:
            self.phones[role] = Phone(self.http, f"demo.{role}@example.com")
        return self.phones[role]

    def wanted(self, name: str) -> bool:
        return name not in ONLY_WHEN_NAMED if self.only is None else name in self.only

    def already(self) -> dict[str, list[dict]]:
        """The samples that are there, by title, so that a second run only adds what is missing."""
        there, offset = {}, 0
        while True:
            found = self.as_("manager")("GET", f"/conversations?demo=true&limit=100&offset={offset}")
            for c in found["items"]:
                there.setdefault(c["title"], []).append(c)
            offset += 100
            if offset >= found["total"]:
                return there

    def missing(self, name: str, title: str, analysed: bool = True) -> bool:
        """Whether this run has to load a sample. What an earlier run could not finish is removed, so that it is there only once."""
        if not self.wanted(name):
            return False
        who, unfinished = self.as_("manager"), []
        for c in self.there.get(title, []):
            if c["job"]:  # the server has gone on with it after somebody stopped the loading
                with suppress(Refused):
                    who.wait(c["job"])
                c = who("GET", f"/conversations/{c['id']}")
            if c["status"] == "analysed" or (c["status"] == "needs_review" and not analysed):
                self.complete += 1
                self.decide(name, c["id"])
                return False
            unfinished.append(c["id"])
        for conversation in unfinished:
            who("POST", f"/conversations/{conversation}/delete", {"reason": "Sample data: an earlier run could not finish it, so it is loaded again"})
        return True

    def run(self) -> None:
        self.there = self.already()
        for name in CHATS:
            label = json.loads((self.folder / "whatsapp" / f"{name}.json").read_text("utf-8"))
            if self.missing(name, label["title"]):
                self.one(name, label["title"], lambda n=name, x=label: self.chat(n, x))
        for title, pictures, kind, person, customer, days in PICTURES:
            if (self.folder / "screenshots").is_dir() and self.missing(pictures[0], title, person is not None):
                self.one(pictures[0], title, lambda t=title, p=pictures, k=kind, s=person, c=customer, d=days: self.pictures(t, p, k, s, c, d))
        for name, kind, meet, title, person, customer, days in TALKS:
            if self.missing(name, title, person is not None):
                self.one(name, title, lambda n=name, k=kind, g=meet, t=title, s=person, c=customer, d=days: self.talk(n, k, g, t, s, c, d))

    def one(self, name: str, title: str, work) -> None:
        started = time.monotonic()
        try:
            self.made[name] = work()
            self.say(f"  {name}  {title}  ({time.monotonic() - started:.0f} s)")
        except Refused as problem:
            self.failed.append(name)
            self.say(f"  {name}  {title}: {problem}")
            return
        self.decide(name, self.made[name])

    def create(self, who: Phone, files: list[tuple[str, bytes]], **details) -> str:
        made = who("POST", "/conversations", {"upload_ids": [who.upload(n, d) for n, d in files], "is_demo": True, "allow_duplicate": True, **{k: v for k, v in details.items() if v is not None}})
        who.wait(made["job"])
        return made["conversation"]["id"]

    def person(self, name: str | None) -> str | None:
        return self.staff[name]["id"] if name in self.staff else None

    def analyse(self, who: Phone, conversation: str, unknown: bool = False) -> None:
        who.wait(who("POST", f"/conversations/{conversation}/analyse", {"accept_unknown_speakers": unknown})["job"])

    def chat(self, name: str, label: dict) -> str:
        who = self.as_("employee" if (label["team"] or "").startswith("Riya") else "manager")
        text = moved((self.folder / "whatsapp" / f"{name}.txt").read_text("utf-8"), date.today())
        found = self.create(who, [(f"WhatsApp Chat with {label['customer']}.txt", text.encode())], source="whatsapp", type=label["type"], title=label["title"])
        full = next((p for p in self.staff if label["team"] and p.split()[0] == label["team"].split()[0]), None)
        people = [{"speaker": label["customer"], "role": "customer"}] + ([{"speaker": label["team"], "role": "team"}] if label["team"] else [])
        names = {i["speaker"] for i in who("GET", f"/conversations/{found}/messages")["items"]}
        shown = {re.sub(r"\D", "", n)[-3:]: n for n in names if n and re.search(r"\d{3}$", n)}  # numbers are shortened when they are read
        for p in people:
            if p["speaker"] not in names and (short := shown.get(re.sub(r"\D", "", p["speaker"])[-3:])):
                p["speaker"] = short
        who("PUT", f"/conversations/{found}/speakers", {"assignments": people, **({"staff_id": self.person(full)} if full else {})})
        self.analyse(who, found)
        return found

    def pictures(self, title: str, names: list[str], kind: str, person: str | None, customer: str | None, days: int) -> str:
        who = self.as_("manager")
        files = [next((self.folder / "screenshots").glob(f"{n}.[pj][np]g")) for n in names]
        found = self.create(who, [(f.name, f.read_bytes()) for f in files], source="whatsapp", type=kind, title=title, occurred_at=_days_ago(days))
        if person:
            who("PUT", f"/conversations/{found}/speakers", {"phone_owner": "team", "staff_id": self.person(person), "customer_label": customer})
            self.analyse(who, found)
        return found

    def talk(self, name: str, kind: str, meet: bool, title: str, person: str | None, customer: str | None, days: int) -> str:
        who = self.as_("astrologer" if person == "Acharya Dev" else "manager")
        details = dict(type=kind, title=title, staff_id=self.person(person), customer_label=customer, occurred_at=_days_ago(days), google_meet=meet or None, consent_confirmed=True, consent_note=CONSENT)
        if name.startswith("a"):
            place = _file(self.folder, name)
            label = json.loads(place.with_suffix(".json").read_text("utf-8"))
            found = self.create(who, [(label["file"], place.read_bytes())], source="recording", speakers=label["speakers"], **details)
            people = _by_time(who("GET", f"/conversations/{found}/messages")["items"], label["lines"])
        else:
            label = json.loads((self.folder / "calls" / f"{name}.json").read_text("utf-8"))
            found = self.create(who, [(f"{title}.vtt", (self.folder / "calls" / f"{name}.vtt").read_bytes())], source="transcript", **details)
            people = {m_["name"]: m_["role"] for m_ in label["messages"] if m_.get("name") and m_["role"] in ("team", "customer")}
        if person is None:
            return found
        who("PUT", f"/conversations/{found}/speakers", {"assignments": [{"speaker": s, "role": r} for s, r in people.items()]})
        self.analyse(who, found, unknown=True)
        return found

    # ------------------------------------------------------------ what people decide

    def decide(self, name: str, conversation: str) -> None:
        """Finishes a few cases, so that approvals, closed flags and corrections can be seen too. Once for each, and at once: somebody may stop the loading before its end."""
        steps = {"au01": self._approved, "ca03": self._submitted, "ca06": self._sent_back, "wa02": self._escalated, "wa07": self._resolved, "wa08": self._expert, "wa01": self._corrected, "wa06": self._done}
        with session_scope() as s:
            if name not in steps or (s.get(m.Conversation, uuid.UUID(conversation)).options or {}).get("sample_decided"):
                return
        try:
            steps[name](conversation)
        except (Refused, StopIteration) as problem:
            self.skipped.append(name)
            self.say(f"  {name}: this decision was skipped ({str(problem) or 'nothing suitable was found'})")
        with session_scope() as s:
            c = s.get(m.Conversation, uuid.UUID(conversation))
            c.options = {**(c.options or {}), "sample_decided": True}

    def _submit(self, conversation: str, who: Phone) -> dict:
        return who("POST", f"/customer-reports/{who('GET', f'/conversations/{conversation}/customer-report')['id']}/submit")

    def _approved(self, conversation: str) -> None:
        report = self._submit(conversation, self.as_("astrologer"))
        self.as_("manager")("POST", f"/customer-reports/{report['id']}/approve", {"acknowledged": [c["id"] for c in report["checks"] if c["severity"] == "confirm"], "note": "Demonstration: compared with the recording."})

    def _submitted(self, conversation: str) -> None:
        self._submit(conversation, self.as_("reviewer"))

    def _sent_back(self, conversation: str) -> None:
        report = self._submit(conversation, self.as_("reviewer"))
        self.as_("manager")("POST", f"/customer-reports/{report['id']}/reject", {"note": "Demonstration: please leave out the promise about health before this goes to the customer."})

    def _finding(self, conversation: str, *kinds: str) -> dict:
        found = self.as_("reviewer")("GET", f"/conversations/{conversation}/analysis")["findings"]
        return next(f for f in found if f["category"] == "risk" and (not kinds or f["kind"] in kinds))

    def _escalated(self, conversation: str) -> None:
        self.as_("reviewer")("PATCH", f"/findings/{self._finding(conversation, 'guaranteed_result')['id']}", {"status": "escalated", "reason": "Demonstration: results must never be guaranteed. The manager should speak with the team member."})

    def _resolved(self, conversation: str) -> None:
        self.as_("reviewer")("PATCH", f"/findings/{self._finding(conversation)['id']}", {"status": "resolved", "reason": "Demonstration: the customer was called and given the right instruction."})

    def _expert(self, conversation: str) -> None:
        claims = self.as_("expert")("GET", "/claims?state=to_review&demo=true&limit=100")["items"]
        claim = next(c for c in claims if c["conversation_id"] == conversation and c["topic"] == "finger")
        self.as_("expert")("PUT", f"/claims/{claim['id']}/decision", {"decision": "correct", "reason": "Demonstration: right for opal. The approved wearing guide should say so too."})

    def _corrected(self, conversation: str) -> None:
        card = self.as_("reviewer")("GET", f"/conversations/{conversation}/analysis")
        score = next(s for s in card["scores"] if s["status"] == "assessed" and s["score"] and s["score"] >= 4)
        self.as_("reviewer")("PUT", f"/scores/{score['id']}", {"score": score["score"] - 1, "status": "assessed", "reason": "Demonstration: good, but one detail could have been explained more clearly."})

    def _done(self, conversation: str) -> None:
        who = self.as_("manager")
        tasks = [f for f in who("GET", "/follow-ups?demo=true&limit=100")["items"] if f["conversation_id"] == conversation]
        who("PATCH", f"/follow-ups/{tasks[0]['id']}" if tasks else "/follow-ups/none", {"status": "done", "note": "Demonstration: the customer was called back."})

    def close(self) -> None:
        for phone in self.phones.values():
            phone.leave()


def _file(folder: Path, name: str) -> Path:
    """The recording or transcript of a sample."""
    return next(f for where in ("audio", "audio/long", "calls") for f in (folder / where).glob(f"{name}.*") if f.suffix != ".json")


def _by_time(items: list[dict], lines: list[dict]) -> dict[str, str]:
    """Who is who in a recording: for each detected voice, the labelled speaker who talks at the same time."""
    shared: dict[str, dict[str, float]] = {}
    for i in items:
        if i["speaker"] and i["start_ms"] is not None:
            for line in lines:
                both = min(i["end_ms"] / 1000, line["end"]) - max(i["start_ms"] / 1000, line["start"])
                if both > 0:
                    shared.setdefault(i["speaker"], {}).setdefault(line["speaker"], 0.0)
                    shared[i["speaker"]][line["speaker"]] += both
    roles = {"A": "team", "C": "customer"}
    return {speaker: roles.get(max(found, key=found.get), "unknown") for speaker, found in shared.items()}


# ---------------------------------------------------------------- results as files

def _took(seconds: float) -> str:
    return "–" if not seconds else f"{seconds:.0f} s" if seconds < 100 else f"{seconds / 60:.1f} min"


def export(http: httpx.Client, folder: Path, target: Path, say=print) -> int:
    """Writes what this server made of each analysed sample: the text it read, the internal report and the customer's summary."""
    from .services.reports import clock, customer_text

    names = {json.loads((folder / "whatsapp" / f"{n}.json").read_text("utf-8"))["title"]: (n, f"whatsapp/{n}.txt") for n in CHATS}
    names |= {title: (files[0], ", ".join(f"screenshots/{f}.png" for f in files)) for title, files, *_ in PICTURES}
    names |= {title: (n, _file(folder, n).relative_to(folder).as_posix()) for n, _, _, title, *_ in TALKS}
    who, rows, model = Phone(http, "demo.manager@example.com"), [], None
    found = [c for c in who("GET", "/conversations?demo=true&status=analysed&limit=100")["items"] if c["title"] in names]
    spent: dict[tuple[str, bool], float] = {}
    for j in who("GET", "/jobs?status=succeeded&limit=100")["items"]:
        key = (j["conversation_id"], j["kind"] == "analyse")
        spent[key] = spent.get(key, 0) + (datetime.fromisoformat(j["finished_at"]) - datetime.fromisoformat(j["started_at"])).total_seconds()
    for c in sorted(found, key=lambda c: names[c["title"]][0]):
        name, source = names[c["title"]]
        place, path = target / name, f"/conversations/{c['id']}"
        place.mkdir(parents=True, exist_ok=True)
        lines = [f"{m_['ref']}  {clock(m_['start_ms']) or m_['time_text'] or ''}  {m_['speaker'] or 'Unknown speaker'} ({m_['role']}): {m_['text']}" + (f"   [{', '.join(m_['flags'])}]" if m_["flags"] else "") for m_ in who("GET", f"{path}/messages")["items"]]
        (place / "text-as-read.txt").write_text("\n".join([c["title"], "Sample data: invented people.", "", *lines, ""]), "utf-8")
        (place / "internal-report.pdf").write_bytes(who.send("GET", f"{path}/internal-report.pdf").content)
        card, made = who("GET", f"{path}/analysis"), ["text-as-read.txt", "internal-report.pdf"]
        model = card["produced_by"]["model"] or "fixed rules only"
        if c["type"] == "consultation":
            summary = who("GET", f"{path}/customer-report")
            if summary["status"] == "approved":
                (place / "customer-summary.pdf").write_bytes(who.send("GET", f"/customer-reports/{summary['id']}/pdf").content)
                (place / "customer-summary.txt").write_text(who("GET", f"/customer-reports/{summary['id']}/text")["text"] + "\n", "utf-8")
                made += ["customer-summary.pdf", "customer-summary.txt"]
            else:
                points = [f"- {x['message']}" for x in summary["checks"]]
                (place / "customer-summary-draft.txt").write_text("\n".join(["DRAFT. Not approved, so the app does not let anybody share it.", "", customer_text(summary["content"]), "", "Points to check before approval:", *(points or ["- none"]), ""]), "utf-8")
                made.append("customer-summary-draft.txt")
        score = "no overall score" if card["overall_score"] is None else f"{card['overall_score']:.1f}"
        rows.append(f"| {name} | {c['title']} | `datasets/{source}` | {score} | {card['evidence_coverage']:.0f}% | {_took(spent.get((c['id'], False), 0))} | {_took(spent.get((c['id'], True), 0))} | " + ", ".join(f"[{f}]({name}/{f})" for f in made) + " |")
        say(f"  {name}  {c['title']}: {score}")
    head = ["# What the system made of the samples", "", f"Written by `python -m app.demo export` on {date.today():%d %B %Y}. Version {get_settings().app_version}, language model: {model}.",
            "Every person, message and recording is invented. The results are not: they are exactly what the server produced, mistakes included.", "",
            "| Sample | Title | Input | Score | Evidence for | Reading took | Analysis took | Results |", "|---|---|---|---|---|---|---|---|"]
    target.mkdir(parents=True, exist_ok=True)
    (target / "README.md").write_text("\n".join([*head, *rows, ""]), "utf-8")
    who.leave()
    return len(rows)


def clear() -> int:
    """Deletes the sample conversations with their files, transcripts and reports. Real conversations are never touched."""
    from .services import pipeline

    with session_scope() as s:
        found = list(s.scalars(select(m.Conversation).where(m.Conversation.is_demo)))
        for c in found:
            pipeline.delete_conversation(s, c)
            audit.record(s, "conversation.deleted", actor="sample data setup", entity_type="conversation", entity_id=c.id, reason="Sample data removed", sample=True)
        s.commit()
        pipeline.erase_files(s)
    return len(found)


def connect(address: str) -> httpx.Client:
    """Trusts exactly the certificate of the local server, as the app does after the first sign-in."""
    from .localenv import TLS

    certificate = TLS / "server.crt"
    trust = ssl.create_default_context(cafile=str(certificate)) if certificate.is_file() and address.startswith("https://127.0.0.1") else True
    return httpx.Client(base_url=address, verify=trust, timeout=120)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["load", "export", "clear"])
    parser.add_argument("--server", default="https://127.0.0.1:8443")
    parser.add_argument("--only")
    parser.add_argument("--to", type=Path, help="folder for the results")
    args = parser.parse_args()
    if get_settings().environment == "production":
        raise SystemExit("Sample data belongs on a test server, not on the production server.")
    if args.action == "clear":
        print(f"{many(clear(), 'sample conversation', 'sample conversations')} deleted")
        return
    with connect(args.server) as http:
        try:
            http.get("/ready").raise_for_status()
        except httpx.HTTPError as problem:
            raise SystemExit(f"The server does not answer at {args.server}. Start it with scripts\\start.ps1. ({type(problem).__name__})") from problem
        if args.action == "export":
            if not args.to:
                raise SystemExit("Give the folder: python -m app.demo export --to results")
            print(f"{many(export(http, Path(get_settings().datasets_dir), args.to), 'result', 'results')} written to {args.to}")
            return
        loader = Loader(http, Path(get_settings().datasets_dir), set(args.only.split(",")) if args.only else None, lambda text: print(text, flush=True))
        try:
            loader.run()
            loader.close()
        except httpx.TransportError:
            raise SystemExit("The server no longer answers. Start it with scripts\\start.ps1, then run the same command again. It goes on with what is missing.") from None
        except KeyboardInterrupt:
            raise SystemExit("Stopped. Run the same command again to go on with what is missing.") from None
    print(f"{many(len(loader.made), 'sample conversation', 'sample conversations')} loaded" + (f", already there: {loader.complete}" if loader.complete else "")
          + (f", {len(loader.failed)} failed: {', '.join(loader.failed)}. Run the same command again to repeat what failed." if loader.failed else ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
