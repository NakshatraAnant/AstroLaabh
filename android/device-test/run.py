"""Installs the finished app on an Android phone and works through it as a person would, with a real server behind it.

Parts (each one starts from a fresh installation and can run alone):
  whatsapp      a screenshot and an exported chat: reading, correcting, scoring, evidence, follow-ups, dashboard
  consultation  a recording: transcript, speakers, scores, management report, customer summary up to the approved PDF
  knowledge     a new reference: statements before and after its approval, and the decision of an expert
  uncertainty   blurred, incomplete, unclear and contradictory material
  office        rubrics and their versions, corrections, quality tests, Google Meet, accounts, settings, histories
  management    the complete sample data, as in a live demonstration: averages, gaps, people, risks, summaries. It has to be on
                the server before: python -m app.demo load
  trouble       wrong address and password, no network, killed app, sharing, rotation, server away, what stays on the phone

Example, with a phone connected by USB and "USB debugging" switched on:
  python run.py --apk ../../release/AstroLaabh-Intelligence-1.0.0.apk --server 192.168.1.20:8443 --logins ../../.runtime/first-logins.txt --code 5F:FA:...

Use it only with a test server: it signs in with the demo accounts and uploads made-up conversations. Passwords are never printed.
Needs Python 3.12 and adb, nothing else. Results: pictures of every step, report.json and report.md in the folder given with --out.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import secrets
import statistics
import subprocess
import sys
import time
from pathlib import Path

from phone import APP, Journal, Missing, Phone

ROOT = Path(__file__).resolve().parents[2]
OWN = Path(__file__).resolve().parent / "files"
DATA = ROOT / "datasets"
FILES = {
    "sc01.png": DATA / "screenshots", "sc07.png": DATA / "screenshots", "sc09.png": DATA / "screenshots", "sc13.png": DATA / "screenshots", "wa02.txt": DATA / "whatsapp", "wa03.txt": DATA / "whatsapp", "wa08.txt": DATA / "whatsapp", "wa16.txt": DATA / "whatsapp",
    "ca02.vtt": DATA / "calls", "au01.mp3": DATA / "audio", "au05.mp3": DATA / "audio", "sample_new_arrivals_guide.pdf": DATA / "knowledge", "opal_chat.txt": OWN,
}
CHAT = ["Requirement understanding", "Communication clarity and accuracy", "Product knowledge", "Questions and objection handling", "Recommendation explanation", "Next steps and conversion guidance"]
TALK = ["Understanding customer concerns", "Communication and explanation", "Domain and product knowledge", "Recommendation reasoning", "Customer questions handling", "Practical instruction clarity", "Next steps and follow-up"]
DIAL = re.compile(r"^(Score \d+ of 100|No overall score)")
GRADE = re.compile(r"^((Poor|Below expectations|Satisfactory|Good|Excellent), \d of 5|Not observable|Insufficient context|Too little context)$")
REFS = re.compile(r"^M\d+( M\d+)*( and \d+ more)?$")
STATE = ["Not answered", "Answered in part", "Answered", "Unclear"]
OPAL = ("(?:Namaste Isha ji. )?Opal is worn .*set in silver", "Wear the opal on a Sunday morning", "Yes, all our opals come from Coober Pedy")  # how the statements in the sample chat begin. A source below them can hold the same words
CLAIMS = ["Verified against approved source", "Supported by available evidence", "Contradicted by available source", "Requires expert review", "Not verifiable", "Insufficient context"]
INTERNAL = re.compile(r"\bscore\b|\brubric\b|\bM\d+\b|coaching|not observable|high risk|performance|needs attention", re.I)
IN_ORDER = re.compile("^In alphabetical order, not ranked")
UNREACHABLE = re.compile(r"^The server cannot be reached")


def plain(text: str) -> str:
    return " ".join(re.sub(r"[^\w₹%]+", " ", text.lower()).split())


def alike(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, plain(a), plain(b), autojunk=False).ratio()


class App:
    """The app as the person holding the phone knows it."""

    def __init__(self, phone: Phone, journal: Journal, o: argparse.Namespace, logins: dict[str, tuple[str, str]]):
        self.phone, self.journal, self.o, self.logins = phone, journal, o, logins
        self.step = journal.step

    # ------------------------------------------------------------ moving around

    def home(self) -> None:
        """Goes back until the tabs at the bottom can be seen."""
        for _ in range(14):
            nodes = self.phone.screen()
            if nodes[0].package == APP and all(self.phone.pick(nodes, t) for t in ("Home", "Actions", "More")):
                return
            leave = self.phone.pick(nodes, "Leave without saving", press=True)
            if leave:
                self.phone.touch(leave)
            else:
                self.phone.back()
            time.sleep(0.5)
        raise Missing("The way back to the tabs was not found")

    def tab(self, name: str) -> None:
        self.home()
        self.phone.touch(self.phone.pick(self.phone.screen(), name))
        time.sleep(0.4)

    def more(self, link: str) -> None:
        self.tab("More")
        self.phone.go(link)
        time.sleep(0.4)

    def under(self, label: str | re.Pattern, option: str | re.Pattern) -> None:
        """Touches the first choice with these words below a label, so that the same words elsewhere do not matter."""
        self.phone.bring(label)
        for _ in range(6):
            nodes = self.phone.screen()
            at = next((i for i, n in enumerate(nodes) if n.says(label)), None)
            hit = next((n for n in nodes[at + 1:] if n.says(option) and n.control), None) if at is not None else None
            if hit:
                return self.phone.touch(hit)
            self.phone.swipe(True, nodes, share=0.2)
        raise Missing(f"“{option}” was not found below “{label}”")

    def after(self, text: str | re.Pattern, options: list[str], below: str | None = None) -> str | None:
        """The first of these words that follows a text on the page, such as the tag of a question. The same text can stand in several places, so [below] names the heading that is meant."""
        self.phone.bring(below or text)
        for _ in range(20 if below else 4):
            nodes = self.phone.screen()
            start = next((i for i, n in enumerate(nodes) if n.says(below)), -1) if below else -1  # once the heading has left the screen, everything on it comes later
            at = next((i for i, n in enumerate(nodes) if i > start and n.says(text)), None)
            found = next((n.text for n in nodes[at + 1:] if n.text in options), None) if at is not None else None
            if found:
                return found
            self.phone.swipe(True, nodes, share=0.2)
        return None

    def period(self, note: list[str], wanted: str | re.Pattern) -> None:
        """Management pages show the last 30 days and count the day of a conversation. When the samples are older, the page has to say so and offer them."""
        empty = re.compile("^Nothing in the last")
        n, node = self.phone.wait_any([empty, wanted], 40)
        if n == 0:
            note.append(f"“{node.text}”, so “Show all time” was used")
            self.phone.go("Show all time")
            self.phone.gone(empty)
            self.phone.wait(wanted, 40)

    # ------------------------------------------------------------ installation and sign-in

    def install(self, note: list[str]) -> None:
        p, apk = self.phone, Path(self.o.apk)
        if f"package:{APP}" in p.shell(f"pm list packages {APP}").split():
            if not self.o.replace:
                raise SystemExit("The app is already on this phone. Add --replace to remove it first. This signs you out on this phone.")
            p.adb("uninstall", APP, check=False)
        p.adb("install", str(apk), seconds=300)
        where = p.shell(f"pm path {APP}").splitlines()[0].removeprefix("package:")
        delivered, installed = (hashlib.sha256(d).hexdigest() for d in (apk.read_bytes(), p.adb("exec-out", f"cat {where}")))
        if delivered != installed:
            raise Missing("The installed file is not the delivered file")
        about = p.shell(f"dumpsys package {APP}")
        version, target = (re.search(rf"{k}=(\S+)", about)[1] for k in ("versionName", "targetSdk"))
        flags = re.search(r"\n\s+(?:pkgFlags|flags)=\[(.*?)\]", about)[1]
        if "DEBUGGABLE" in flags or "ALLOW_BACKUP" in flags:
            raise Missing(f"The app may be debugged or backed up: {flags}")
        if "not debuggable" not in p.shell(f"run-as {APP} ls 2>&1"):
            raise Missing("Other programs can look into the app's files with run-as")
        self.journal.facts |= {"file": apk.name, "sha256": delivered, "bytes": apk.stat().st_size, "version": version, "target": f"API {target}"}
        note.append(f"version {version}, SHA-256 {delivered[:16]}…, cannot be debugged, not part of backups")

    def connect(self) -> None:
        p = self.phone
        p.typed("Server address", self.o.server)
        p.go("Connect")
        n, _ = p.wait_any(["Is this your server?", "Email"], 60)
        if n == 0:
            code = (self.o.code or "").replace(":", "").upper()
            if not code:
                raise Missing("The server has its own certificate. Give its code with --code")
            if not any(plain(t).replace(" ", "").upper() == code for t in p.texts()):
                raise Missing("The app shows another code than the server's certificate has")
            p.go("The codes match")
        p.wait("Email", 40, field=True)

    def sign_in(self, role: str, seconds: float = 60) -> None:
        email, password = self.logins[role]
        p = self.phone
        p.typed("Email", email)
        p.typed("Password", password, secret=True)
        p.go("Sign in")
        n, node = p.wait_any(["Allow", "More"], seconds)
        if n == 0:  # Android 13 and newer ask whether notifications may be shown
            p.touch(node)
            p.wait("More", 30)

    def sign_out(self) -> None:
        self.tab("More")
        self.phone.go(re.compile("account and app settings$"))
        self.phone.wait("Account")
        self.phone.go("Sign out")
        self.phone.wait("Sign out?")
        self.phone.go("Sign out")
        self.phone.wait("Email", 40, field=True)

    def sample(self, on: bool = True) -> None:
        self.tab("More")
        switch = self.phone.bring("Show sample data").above("checkable")
        if ("checked" in switch.flags) != on:
            self.phone.touch(switch)
        banner = "Sample data, not real customers"
        self.phone.wait(banner) if on else self.phone.gone(banner)

    def begin(self, role: str = "manager") -> None:
        p = self.phone
        with self.step("Install the finished app", vital=True) as note:
            self.install(note)
        with self.step("Open it for the first time", vital=True) as note:
            note.append(f"visible after {p.start()} ms")
            p.wait("Server address", 60, field=True)
        with self.step("Connect to the server and compare the code of its certificate", vital=True):
            self.connect()
        with self.step(f"Sign in as {role}", vital=True):
            self.sign_in(role)
        with self.step("Switch to the sample data"):
            self.sample()

    # ------------------------------------------------------------ uploads and results

    def add(self, entry: str, button: str, file: str) -> None:
        self.tab("Add")
        self.phone.go(entry)
        self.phone.go(button)
        self.phone.choose(file)
        self.phone.wait("Upload", 30)
        self.phone.top()  # old versions of Android jump to the first field after a file was chosen
        self.phone.bring(file)

    def member(self, name: str) -> None:
        self.under("Team member (optional)", "Not known")
        self.phone.wait("Team member")
        self.phone.go(name)
        self.phone.bring(name)

    def consent(self) -> None:
        self.phone.go(re.compile("^Everyone in this (recording|call) agreed"))
        self.phone.typed("How was consent given? (optional)", "Announced at the start of the call")

    def send(self, title: str, seconds: float = 180) -> None:
        self.phone.typed("Title (optional)", title)
        self.phone.go("Upload")
        n, node = self.phone.wait_any(["Open the conversation", "Open the earlier one", "Try again"], seconds, press=True)
        if n:
            raise Missing(f"The upload did not arrive: {' | '.join(self.phone.texts())[:300]}")
        self.phone.touch(node)

    def ready(self, note: list[str], seconds: float = 240) -> None:
        """Waits until the server has read the file and a person may check the text."""
        started = time.monotonic()
        n, _ = self.phone.wait_any(["Check the text", "This did not work"], seconds)
        if n:
            raise Missing(f"The server could not read it: {' | '.join(self.phone.texts())[:400]}")
        note.append(f"read after {time.monotonic() - started:.0f} s")

    def analyse(self, note: list[str], button: str = "Start the analysis", seconds: float = 1500) -> None:
        p, started = self.phone, time.monotonic()
        p.go(button)
        n, _ = p.wait_any(["Some speakers are not known", "Analysing the conversation", "This did not work"], 60)
        if n == 0:
            note.append("The app says that some speakers are not known, and asks what to do")
            self.journal.shot("speakers")
            p.go("Analyse without them")
            p.wait_any(["Analysing the conversation", "Management report"], 60)
        p.gone("Analysing the conversation", seconds)
        if p.wait_any(["Management report", "This did not work"], 60)[0]:
            raise Missing(f"The analysis failed: {' | '.join(p.texts())[:400]}")
        note.append(f"analysed after {time.monotonic() - started:.0f} s")

    def calm(self) -> None:
        """Android 8 opens the keyboard by itself when the first thing of a page that can take the cursor is a text field."""
        if self.phone.keyboard:
            self.journal.shot("keyboard")
            raise Missing("The keyboard opened, although nobody touched a text field")

    def score(self) -> str:
        node = self.phone.bring(DIAL)
        return node.desc or node.text

    def averages(self) -> tuple[str, str]:
        """The two dials of the dashboard: conversations on the left, consultations on the right."""
        self.phone.bring(DIAL)
        found = sorted((n for n in self.phone.screen() if n.says(DIAL)), key=lambda n: n.box[0])
        if len(found) < 2 or found[0].box[0] == found[-1].box[0]:
            raise Missing(f"The dashboard shows {len(found)} dials instead of two")
        return tuple(n.desc or n.text for n in (found[0], found[-1]))

    def parameters(self, names: list[str], note: list[str]) -> None:
        """Opens every parameter: its score, what was looked for and the evidence."""
        for name in names:
            self.phone.go(name)
            self.phone.wait(re.compile("^Counts for"), 30)
            seen = self.phone.texts()  # the grade stands right above its weight. A single behaviour below may be "Not observable" as well
            grade = next((x for x in reversed(seen[:next(i for i, x in enumerate(seen) if x.startswith("Counts for"))]) if GRADE.match(x)), None)
            if not grade:
                raise Missing(f"The page of “{name}” shows no grade: {' | '.join(seen)[:300]}")
            self.phone.bring("What was looked for")
            self.phone.back()
            self.phone.gone("What was looked for", 30)  # the page behind it stays where it was, and nobody knows which part of it can be seen
            note.append(f"{name}: {grade}")

    def share(self, button: str, name: re.Pattern, title: str) -> str:
        """Presses a share button, looks at what Android offers to share, and goes back."""
        p = self.phone
        p.go(button)
        end = time.monotonic() + 60
        while p.front == APP:
            if time.monotonic() > end:
                raise Missing(f"“{button}” opened nothing. The screen shows: {' | '.join(p.texts())[:300]}")
            time.sleep(0.4)
        time.sleep(1.5)
        there = p.texts()
        found = next((t for t in there if name.search(t)), None) or next((t for t in there if t == title), None)  # before Android 10 only the title is shown
        if not found and "No apps can perform this action." in there:  # Android's own words on a phone without any app for such a file
            found = "nothing: this phone has no app for such a file, and Android says so"
        self.journal.shot("share")
        for _ in range(3):
            if p.front == APP:
                break
            p.back()
            time.sleep(0.8)
        if not found:
            raise Missing(f"The share list does not show the file. It shows: {' | '.join(there)[:300]}")
        return found


# ---------------------------------------------------------------- the parts


def whatsapp(a: App) -> None:
    p, truth = a.phone, json.loads((DATA / "screenshots" / "sc01.json").read_text(encoding="utf-8"))
    a.begin()
    with a.step("Choose a WhatsApp screenshot from the phone"):
        a.add("Screenshots", "Choose pictures or a PDF from files", "sc01.png")
        a.calm()
        p.go("The team's phone")
        a.member("Riya Sharma")
    with a.step("Upload it. The server reads the picture") as note:
        a.send("Yellow Sapphire for Rohan")
        a.ready(note)
    with a.step("Compare the messages with the picture, side by side") as note:
        p.go("Check the text")
        p.tap("Show the original")
        p.wait(re.compile("^(Original|Page 1 of 1)$"))
        time.sleep(1.5)
        a.journal.shot("original")
        p.tap("Close")
        lines, right = p.read(), 0
        messages = [m["text"] for m in truth["messages"] if m["side"] in ("left", "right")]
        for m in messages:
            best = max(alike(m, line) for line in lines)
            right += best > 0.93
            if best <= 0.93:
                note.append(f"not read correctly: {m}")
        note.append(f"{right} of {len(messages)} messages were read correctly")
        if right < len(messages) - 1:
            raise Missing("Too many messages differ from the picture")
    with a.step("Correct one message by hand"):
        p.go(re.compile(r"^ok\W*$", re.I))
        p.wait(re.compile(r"^Message M\d+$"))
        p.typed("Text", "Ok.")
        p.go("Save correction")
        p.gone("Save correction")
        p.bring("Checked by a person")
    with a.step("Confirm who wrote the messages on the right"):
        p.top()
        a.under("Who wrote the messages on the right?", "AstroLaabh")
        p.go("Confirm speakers")
        p.gone("Confirm speakers", 30)
    with a.step("Analyse the conversation") as note:
        a.analyse(note)
    with a.step("Read the report card") as note:
        first = a.score()
        note.append(first)
        note.append(p.bring(re.compile(r"^Evidence for \d+% of the rubric$")).text)
        lines = p.read()
        for title in ("Scores by parameter", "Customer questions", "Statements about products and remedies", "Recommended follow-ups", "What was discussed", "How this was made"):
            if title not in lines:
                raise Missing(f"“{title}” is missing on the report card")
        note.append("model: " + next((t for t in lines if "Qwen" in t), "not named"))
    with a.step("Open all six parameters with their reasons") as note:
        p.top()
        a.parameters(CHAT, note)
    with a.step("The question at the end, which has no reply in the picture, was found") as note:
        p.top()
        state = a.after(re.compile("delivery to Pune"), STATE, below="Customer questions")
        note.append(f"“And how many days for delivery to Pune?”: {state}")
        if state not in ("Not answered", "Unclear"):  # a picture cannot show whether a reply came later
            raise Missing(f"It was judged as: {state}")
        if state == "Unclear":
            note.append(p.bring(re.compile(r"^No reply follows this")).text)
        p.top()
        note.append("risk: " + p.bring("Last customer message has no reply").text)
    with a.step("Open the messages behind a finding"):
        p.top()
        p.go(REFS)
        p.wait(re.compile(r"^Messages? M\d+"), 30)
        a.journal.shot("evidence")
        p.go("Open the whole conversation")
        p.wait("Messages", 30)
        p.back()
        p.wait_any(["Reports", "Scores by parameter", "Customer questions", "Risks to look at"], 30)
    with a.step("Assign a follow-up to a colleague") as note:
        p.top()
        p.bring("Recommended follow-ups")
        p.go("Edit", up=False)
        p.wait("Follow-up")
        a.calm()
        a.under("Assigned to", "Nobody")
        p.wait("Assign to")
        p.go("Riya Sharma")
        p.wait("Follow-up")
        p.go("Save")
        p.gone("Follow-up", 30)
        a.tab("Actions")
        p.go("Follow-ups")
        p.bring("Riya Sharma")
        note.append("The list of follow-ups shows the person")
    with a.step("The dashboard counts exactly what was analysed") as note:
        a.tab("Home")
        p.wait("Overview")
        a.period(note, DIAL)
        shown, sessions = a.averages()
        note.append(f"conversations: {shown}; consultations: {sessions}")
        nodes = p.bring("WhatsApp chats") and p.screen()
        at = next(i for i, n in enumerate(nodes) if n.text == "WhatsApp chats")
        chats = next(n.text for n in reversed(nodes[:at]) if n.text.isdigit())
        note.append(f"WhatsApp chats: {chats}")
        if chats == "1" and shown.split(",")[0] != first.split(",")[0]:
            raise Missing(f"One conversation has {first}, but the dashboard shows {shown}")
        if not sessions.startswith("No overall score"):
            raise Missing(f"No consultation was analysed, but the dashboard shows {sessions}")
    with a.step("Look at the analytics and share them as a table") as note:
        a.more("Management analytics")
        a.period(note, "What is missed most often")
        a.journal.shot("gaps")
        p.go("Customers")
        time.sleep(2)
        a.journal.shot("customers")
        note.append("shares " + a.share("Export as a table", re.compile(r"analytics.*\.csv"), "Export analytics"))
    with a.step("Upload an exported chat") as note:
        a.add("Exported chat", "Choose the file", "wa02.txt")
        a.member("Kabir Mehta")
        a.send("Blue Sapphire for Neha")
        a.ready(note)
    with a.step("The order of the chat is kept and the speakers are suggested") as note:
        p.go("Check the text")
        lines = p.read()
        chat = [m["text"] for m in json.loads((DATA / "whatsapp" / "wa02.json").read_text(encoding="utf-8"))["messages"]]
        places = [max(range(len(lines)), key=lambda i, m=m: alike(m, lines[i])) for m in chat]
        if places != sorted(places) or any(alike(m, lines[i]) < 0.95 for m, i in zip(chat, places, strict=True)):
            raise Missing("Messages are missing or in another order")
        note.append(f"{len(chat)} messages in the right order")
        note.append(next((t for t in lines if t.startswith("Suggested: Team")), "no suggestion for the team"))
        p.top()
        p.go("Confirm speakers")
        p.gone("Confirm speakers", 30)
    with a.step("Analyse it: a forbidden promise becomes a high risk") as note:
        a.analyse(note)
        note.append(a.score())
        p.bring("Risks to look at")
        note.append(a.after("Risks to look at", ["High risk", "Medium risk", "Low risk"]) or "no level shown")
        p.bring("High risk")
    with a.step("Decide about the risk, with a reason"):
        p.go("Resolve", up=False)
        p.wait("Resolve this flag")
        p.typed("What was done", "Spoke with Kabir about promises")
        p.go("Save")
        p.gone("Resolve this flag", 30)
        p.bring("Resolved")
        p.bring(re.compile("^Reason: Spoke with Kabir"))
    with a.step("Read the notifications"):
        a.tab("Home")
        p.tap(re.compile("^Notifications"))
        p.wait("Notifications")
        p.bring(re.compile("Blue Sapphire for Neha|Yellow Sapphire for Rohan"))
    with a.step("Choose a picture with Android's photo picker") as note:
        a.tab("Add")
        p.go("Screenshots")
        p.go("Choose from photos")
        end = time.monotonic() + 30
        while p.front == APP and time.monotonic() < end:
            time.sleep(0.5)
        time.sleep(2)
        a.journal.shot("picker")
        wanted = re.compile(r"^(Photo|Media item|Image) taken|^sc\d\d\.png$", re.I)
        p.wait_any([wanted, "Show roots"], 30)  # Android 8 has no picker for photos and shows its list of files instead
        photo = p.bring(wanted)
        p.touch(photo)
        time.sleep(1)
        done = p.look(re.compile(r"^(Add|Done|Select|Open)( \(\d+\))?$", re.I), press=True)
        if done:
            p.touch(done)
        n, node = p.wait_any([re.compile(r"^Remove .+\.(png|jpe?g)$")], 30)
        note.append(f"chosen: {(node.desc or node.text).removeprefix('Remove ')}")


def consultation(a: App) -> None:
    p, truth = a.phone, json.loads((DATA / "audio" / "au01.json").read_text(encoding="utf-8"))
    mantra = next(x["text"] for x in truth["lines"] if x["text"].startswith("Chant"))
    a.begin()
    with a.step("Choose a recording. Without consent it cannot be uploaded"):
        a.add("Recording", "Choose the recording", "au01.mp3")
        nodes = p.screen()
        if p.pick(nodes, "Upload", press=True) or not p.pick(nodes, "Confirm the consent below the details to continue."):
            raise Missing("The upload is possible without consent")
        a.journal.shot("no-consent")
        a.member("Acharya Dev")
        a.consent()
    with a.step("Upload it. The server writes the transcript") as note:
        a.send("Career consultation with Anita")
        a.ready(note, 1500)
        note.append(f"the recording is {truth['seconds']:.0f} s long")
    with a.step("Read the transcript: times, speakers and unclear passages") as note:
        p.go("Check the text")
        lines = p.read()
        found = sum(max(alike(x["text"], line) for line in lines) > 0.8 for x in truth["lines"])
        times = sum(bool(re.fullmatch(r"\d+:\d\d", t)) for t in lines)
        note.append(f"{found} of {len(truth['lines'])} spoken passages are found, {times} different times are shown")
        note.append("chips: " + ", ".join(t for t in lines if re.match(r"^(All|Unclear|Speaker not certain|Removed) \d+$", t)))
        if found < len(truth["lines"]) * 0.7 or times < 10:
            raise Missing("The transcript differs too much from what was said")
    with a.step("Listen to the recording") as note:
        p.top()
        button = p.wait("Play recording", 30, press=True)
        p.touch(button)
        time.sleep(7)  # the page moves all the time while it plays, so it is not read until it stops
        p.touch(button)
        where = p.wait(re.compile(r"^\d+:\d\d of \d+:\d\d$"), 40).text
        note.append(f"stopped at {where}")
        if where.startswith("0:00"):
            raise Missing("The recording did not play")
    with a.step("Correct the mantra, which the server cannot know") as note:
        node = p.bring(re.compile("(chant|namah|namaha|brihas).{0,200}", re.I), press=True)
        heard = node.text
        said = max((mantra, mantra.split(". ")[0] + "."), key=lambda t: alike(t, heard))
        note.append(f"heard: {heard}")
        p.touch(node)
        p.wait(re.compile(r"^Message M\d+$"))
        p.typed("Text", said)
        p.go("Save correction")
        p.gone("Save correction", 30)
        p.bring("Checked by a person")
    with a.step("Confirm which voice belongs to the astrologer") as note:
        p.top()
        p.bring(re.compile("welcome to", re.I))
        nodes = p.screen()
        at = next(i for i, n in enumerate(nodes) if re.search("welcome to", n.text, re.I))
        voice = next(n.text for n in reversed(nodes[:at]) if re.match(r"Speaker \d+$", n.text))
        p.top()
        other = "Speaker 2" if voice == "Speaker 1" else "Speaker 1"
        for who, role in ((voice, "Team"), (other, "Customer")):
            a.under(re.compile(f"^{who}, "), role)
        note.append(f"{voice} is the astrologer")
        p.go("Confirm speakers")
        p.gone("Confirm speakers", 30)
    with a.step("Analyse the consultation") as note:
        a.analyse(note)
        note.append(a.score())
    with a.step("Open all seven parameters with their reasons") as note:
        a.parameters(TALK, note)
    with a.step("The recommendation, its reason and the wearing instructions are found") as note:
        p.top()
        p.bring("Gemstones, mantras and remedies")
        p.bring(re.compile("^Yellow sapphire", re.I), up=False)
        state = a.after(re.compile("^Yellow sapphire", re.I), ["Recommended", "Only discussed", "Advised against", "Not clear if recommended"])
        reason = p.bring(re.compile("stone of Jupiter", re.I)).text
        note += [f"Yellow sapphire: {state}", f"reason: {reason}"]
        if state != "Recommended":
            raise Missing(f"The yellow sapphire is shown as: {state}")
    with a.step("Open the passage behind it, with the recording"):
        p.go(REFS)
        p.wait(re.compile(r"^Messages? M\d+"), 30)
        p.bring("Play recording")
        a.journal.shot("evidence")
        p.back()
    with a.step("Read the internal management report") as note:
        p.top()
        p.go("Management report")
        p.wait("Internal. Do not share this with customers.", 40)
        lines = p.read()
        wanted = ["Key discussion points", "Did the astrologer understand and address the concerns?", "Gemstones, rituals and remedies discussed", "Communication quality and clarity", "Were the reasons for recommendations explained?",
                  "Customer questions left open", "Needs clarification, follow-up or expert review", "Scores by parameter"]
        missing = [w for w in wanted if w not in lines]
        if missing or not any(DIAL.match(t) for t in lines) or not any(REFS.match(t) for t in lines):
            raise Missing(f"The report lacks: {', '.join(missing) or 'the score or the passages'}")
        note.append(f"{len(wanted)} required sections, the score and the passages are there")
        note.append("shares " + a.share("Share PDF", re.compile(r"Internal report.*\.pdf"), "Share the internal report"))
        p.back()
    with a.step("Write the separate summary for the customer") as note:
        p.top()
        p.go("Customer summary")
        n, node = p.wait_any(["Write the draft", "Submit"], 60, press=True)
        if n == 0:
            p.touch(node)
            p.wait("Submit", 180)
        lines = p.read()
        text = " ".join(lines)
        for wanted in ("Yellow sapphire", "Jupiter", "Thursday"):
            if wanted.lower() not in text.lower():
                raise Missing(f"The summary does not mention “{wanted}”")
        note.append("sections: " + ", ".join(t for t in ("Observations shared by the astrologer", "Recommended gemstones", "Mantras and rituals", "Other remedies", "Next steps", "To confirm with the astrologer") if t in lines))
    with a.step("Edit the summary"):
        p.go("Edit")
        p.wait("Edit summary", 30)
        p.typed("Overview", " The next talk is planned after forty days.", clear=False, end=True)
        p.go("Save")
        p.wait("Customer summary", 40)
        p.top()
        p.bring("Edited by a person")
    with a.step("Submit it, check the open points and approve it") as note:
        p.go("Submit")
        p.wait("Waiting for approval", 40)
        p.go("Approve")
        p.wait("Approve this summary?")
        before: list = []
        ticked = 0
        while True:
            nodes = p.screen()
            box = next((n for n in nodes if "checkable" in n.flags and "checked" not in n.flags), None)
            if box:
                p.touch(box)
                ticked += 1
                time.sleep(0.3)
                continue
            now = [(n.text, n.box) for n in nodes if n.text]
            if now == before:
                break
            before = now
            p.swipe(True, nodes)
        note.append(f"{ticked} points ticked by hand")
        a.journal.shot("approve")
        p.go("Approve")
        p.wait("Approved", 40)
    with a.step("Copy the text. It holds nothing internal") as note:
        p.go("Copy text")
        time.sleep(2)
        a.tab("Add")
        p.go("Exported chat")
        field = p.bring("Or paste the chat", field=True)
        p.touch(field)
        p.wait_focus("Or paste the chat")
        for keys in ("input keyevent 279", "input keycombination 113 50"):
            p.shell(keys)
            time.sleep(1)
            text = max((n.text for n in p.screen() if n.kind == "EditText"), key=len, default="")  # a long text moves the name of the field out of sight
            if len(text) > 100:
                break
        p.hide_keyboard()
        if len(text) < 100:
            raise Missing("The copied text could not be pasted")
        if not text.lstrip().startswith("Namaste"):
            raise Missing(f"The copied text does not begin like a message: {text[:80]}")
        inside = INTERNAL.search(text)
        if inside:
            raise Missing(f"The customer's text contains “{inside[0]}”")
        for wanted in ("yellow sapphire", "forty days"):
            if wanted not in text.lower():
                raise Missing(f"The copied text lacks “{wanted}”")
        note.append(f"{len(text)} characters, with the edited sentence and without internal words")
    with a.step("Share and open the approved PDF") as note:
        a.more("Customer summaries")
        p.go("Approved")
        p.go("Career consultation with Anita")
        p.wait("Share PDF", 40)
        note.append("shares " + a.share("Share PDF", re.compile(r"Consultation summary.*\.pdf"), "Share the customer summary"))
        p.go("Open the PDF")
        end = time.monotonic() + 25
        while time.monotonic() < end:
            if p.front != APP:
                time.sleep(3)
                note.append(f"opened in {p.front}")
                a.journal.shot("pdf")
                p.back()
                break
            if p.look(re.compile("^No app on this phone can open this file")):
                note.append("this phone has no app for PDF files, and the app says so")
                break
        else:
            raise Missing("Nothing happened after “Open the PDF”")
    with a.step("The astrologer appears in the overview of astrologers") as note:
        a.more("Astrologers")
        a.period(note, IN_ORDER)
        note.append(p.wait(IN_ORDER).text)
        p.bring("Acharya Dev")


def knowledge(a: App) -> None:
    p = a.phone
    a.begin()
    with a.step("Analyse a chat about opals while no reference knows opals") as note:
        a.add("Exported chat", "Choose the file", "opal_chat.txt")
        a.member("Riya Sharma")
        a.send("Opal for Isha")
        a.ready(note)
        p.go("Check the text")
        p.bring("Confirm speakers")
        p.go("Confirm speakers")
        p.gone("Confirm speakers", 30)
        a.analyse(note)
    with a.step("Nothing is called right or wrong without a reference") as note:
        for said in OPAL:
            p.top()
            state = a.after(re.compile(f"^“{said}"), CLAIMS, below="Statements about products and remedies")
            note.append(f"“{said}…”: {state}")
            if state not in ("Not verifiable", "Requires expert review"):
                raise Missing(f"“{said}” is shown as: {state}")
    with a.step("Add a new wearing guide") as note:
        a.tab("Add")
        p.go("Catalogue, guide or policy")
        p.go("Choose the file")
        p.choose("sample_new_arrivals_guide.pdf")
        p.wait("sample_new_arrivals_guide.pdf", 30)
        p.typed("Title", "New arrivals wearing guide")
        p.go("Wearing instructions")
        p.go("This is sample data")
        p.go("Upload")
        p.tap("Open the document", 180)
        p.wait("Approve", 180, press=True)
        note.append("status: " + p.bring("Waiting for approval").text)
    with a.step("Compare what was read with the document, then approve it") as note:
        lines = p.read()
        if not any("Opal is worn on the ring finger" in t for t in lines):
            raise Missing("The text of the guide is not shown")
        note.append(next((t for t in lines if re.match(r"^Facts \d+$", t)), "no facts"))
        p.go("Approve")
        p.wait("Approve this document?")
        warned = p.look(re.compile("^I have checked"))
        if warned:
            p.touch(warned)
        p.typed(next(n for n in ("Note (optional)", "Note") if p.look(n, field=True)), "Checked line by line")
        p.go("Approve")
        p.gone("Approve this document?", 30)
        p.top()
        p.bring("Approved")
    with a.step("Analyse the chat again. The first result stays in the history") as note:
        a.tab("Conversations")
        p.go("Opal for Isha")
        p.wait("Management report", 40)
        p.tap("More actions")
        a.analyse(note, "Analyse again")
        p.bring(re.compile("^Version 1, score"))
    with a.step("The right statement is verified and the wrong one is found") as note:
        expected = {OPAL[0]: ("Verified against approved source", "Supported by available evidence"), OPAL[1]: ("Contradicted by available source",), OPAL[2]: ("Not verifiable", "Requires expert review")}
        for said, states in expected.items():
            p.top()
            state = a.after(re.compile(f"^“{said}"), CLAIMS, below="Statements about products and remedies")
            note.append(f"“{said}…”: {state}")
            if state not in states:
                raise Missing(f"“{said}” is shown as: {state}")
    with a.step("Open the exact reference"):
        p.top()
        p.bring("Contradicted by available source")
        p.go("Open the reference", up=False)
        p.wait("New arrivals wearing guide", 40)
        a.journal.shot("reference")
        p.back()
    with a.step("Search the approved references in plain language") as note:
        a.more("Knowledge base")
        p.go("Search")
        p.typed("Search approved references", "which finger for opal")
        hit = p.wait(re.compile("^New arrivals wearing guide.*page 1"), 60)
        note.append(hit.text)
        p.go("Products")
        p.wait(re.compile("₹"), 40)
        a.journal.shot("products")
    with a.step("Sign out, and sign in as the expert"):
        a.sign_out()
        a.sign_in("expert")
        a.sample()
    with a.step("The expert decides about the contradicted statement") as note:
        a.tab("Conversations")
        p.go("Opal for Isha")
        p.wait("Management report", 40)
        p.bring("Contradicted by available source")
        a.under("Contradicted by available source", "Decide as an expert")
        p.wait("Is this statement right?")
        p.go("Incorrect")
        p.typed("Reason", "The approved guide says Friday")
        p.go("Save decision")
        p.gone("Is this statement right?", 30)
        note.append(p.bring("Expert: Incorrect").text)


def uncertainty(a: App) -> None:
    p = a.phone
    a.begin()
    with a.step("A screenshot that nobody can read is refused, not guessed") as note:
        a.add("Screenshots", "Choose pictures or a PDF from files", "sc09.png")
        a.send("Blurred beyond reading")
        p.wait("This did not work", 240)
        note.append(p.bring(re.compile("too blurred")).text)
    with a.step("A slightly blurred screenshot is read, with a warning to check it") as note:
        a.add("Screenshots", "Choose pictures or a PDF from files", "sc07.png")
        p.go("The team's phone")
        a.send("Blurred screenshot")
        a.ready(note)
        p.go("Check the text")
        note.append(p.bring(re.compile("blurred or low quality")).text)
        a.journal.shot("warning")
        note.append(p.bring(re.compile("Our budget is around 30,000")).text)
    with a.step("A screenshot that ends in the middle: what is missing is marked, not invented") as note:
        a.add("Screenshots", "Choose pictures or a PDF from files", "sc13.png")
        p.go("The team's phone")
        a.send("Ends in the middle")
        a.ready(note)
        p.go("Check the text")
        note.append(p.bring(re.compile("cut off at the bottom, so later messages are missing")).text)
        note.append("Marks: " + p.bring("Time not visible").text + ", " + p.bring("Cut off at the bottom").text)
    with a.step("A chat that has hardly begun gets no overall score") as note:
        a.add("Exported chat", "Choose the file", "wa16.txt")
        a.send("Only a greeting")
        a.ready(note)
        p.go("Check the text")
        p.go("Confirm speakers")
        p.gone("Confirm speakers", 30)
        a.analyse(note)
        shown = a.score()
        note.append(shown)
        if not shown.startswith("No overall score"):
            raise Missing("Two greetings were given a score")
        states = [t for t in p.read() if t in ("Not observable", "Too little context") or t.startswith("Left out")]
        note.append(f"shown instead: {', '.join(dict.fromkeys(states))}")
    with a.step("A product that no approved reference knows is left to an expert") as note:
        a.add("Exported chat", "Choose the file", "wa08.txt")
        a.send("Opal for Lakshmi")
        a.ready(note)
        p.go("Check the text")
        p.go("Confirm speakers")
        p.gone("Confirm speakers", 30)
        a.analyse(note)
        state = a.after("Statements about products and remedies", CLAIMS)
        note.append(f"first statement: {state}")
        if state not in ("Not verifiable", "Requires expert review"):
            raise Missing(f"It is shown as: {state}")
    with a.step("Contradictory instructions are shown, not smoothed over") as note:
        a.add("Transcript", "Choose the transcript", "ca02.vtt")
        a.consent()
        a.send("Marriage consultation with Rahul")
        a.ready(note)
        p.go("Check the text")
        p.go("Confirm speakers")
        p.gone("Confirm speakers", 30)
        a.analyse(note)
        note.append(a.score())
        note.append(p.bring(re.compile("said in different ways")).text)
        p.top()
        p.go("Customer summary")
        n, node = p.wait_any(["Write the draft", "Submit"], 60)
        if n == 0:
            p.go("Write the draft")
            p.wait("Submit", 180)
        p.bring("To confirm with the astrologer")
        a.journal.shot("to-confirm")
    with a.step("A recording with unclear passages and a third voice") as note:
        a.add("Recording", "Choose the recording", "au05.mp3")
        a.under("How many people speak?", "3")
        a.consent()
        a.send("Unclear recording")
        a.ready(note, 1500)
        p.go("Check the text")
        lines = p.read()
        note.append("chips: " + ", ".join(t for t in lines if re.match(r"^(All|Unclear|Speaker not certain|Removed) \d+$", t)))
        if not any(re.match(r"^Unclear \d+$", t) for t in lines):
            raise Missing("No passage is marked as unclear")
    with a.step("Nothing is analysed before somebody says who is from AstroLaabh") as note:
        p.go("Start the analysis")
        note.append(p.wait("Say who is from AstroLaabh before starting the analysis.", 30).text)
        p.wait("Who is who", 20)
    with a.step("It is analysed only after a person accepts the unknown speakers") as note:
        voices = {}
        for role, words in (("Team", "Let us see the chart"), ("Customer", "should I wait for (one|1) more year")):
            p.top()
            p.bring(re.compile(words, re.I))
            nodes = p.screen()
            at = next(i for i, n in enumerate(nodes) if re.search(words, n.text, re.I))
            voices[role] = next(n.text for n in reversed(nodes[:at]) if re.match(r"Speaker \d+$", n.text))
        p.top()
        for role, who in voices.items():
            a.under(re.compile(f"^{who}, "), role)
        note.append(f"Team: {voices['Team']}, customer: {voices['Customer']}, the third voice stays open")
        p.go("Confirm speakers")
        p.gone("Confirm speakers", 30)
        a.analyse(note)
        note.append(a.score())
        p.bring("What this result cannot show")


def office(a: App) -> None:
    p, reason = a.phone, "Clear, but one answer was very long"
    a.begin()
    with a.step("Weights that do not add up to 100% cannot be saved") as note:
        a.more("Scoring rubrics")
        a.under("WhatsApp conversation", re.compile("^Version 1$"))
        p.wait("Points", 40)
        p.go("Change")
        p.wait("Change rubric", 30)
        p.typed("Weight (%)", "25", below=CHAT[0])
        note.append(p.wait(re.compile("^Weights add up to 105%")).text)
        if p.look("Save as a new version", press=True):
            raise Missing("A rubric with 105% could be saved")
    with a.step("Save the changed rubric as version 2 and put it into use") as note:
        p.typed("Weight (%)", "15", below=CHAT[2])
        p.wait(re.compile("^Weights add up to 100%$"))
        p.go("Save as a new version")
        p.typed("What changed, and why", "Understanding the customer counts more")
        p.go("Save")
        p.wait("Version 2", 40)
        note.append("saved as: " + p.bring("Draft").text)
        p.go("Use this version")
        p.wait("Use version 2 from now on?")
        p.go("Use this version")
        p.gone("Use version 2 from now on?")
        note.append("afterwards: " + p.wait("In use", 40).text)
    with a.step("A new analysis uses version 2") as note:
        a.add("Exported chat", "Choose the file", "wa03.txt")
        a.member("Meera Pillai")
        a.send("Yellow sapphire for Asha")
        a.ready(note)
        p.go("Check the text")
        p.go("Confirm speakers")
        p.gone("Confirm speakers", 30)
        a.analyse(note)
        note.append(a.score())
        p.bring("How this was made")
        note.append(p.bring(re.compile("version 2$", re.I), up=False).text)
    with a.step("A reviewer corrects one score and gives a reason") as note:
        p.top()
        p.go(CHAT[1])
        given = re.search(r"(\d) of 5", p.wait(GRADE, 30).text)
        better = "3 Satisfactory" if given and given[1] == "4" else "4 Good"
        p.go("Correct this score")
        p.wait(f"Correct {CHAT[1].lower()}")
        p.go(better)
        p.typed("Reason", reason)
        p.go("Save correction")
        note.append(p.wait(re.compile("^A reviewer changed this score"), 40).text)
        a.home()
    with a.step("Nobody can approve the own correction as an example for later tests") as note:
        a.more("Corrections")
        p.bring(reason)
        note.append(p.bring(re.compile("^This is your own correction")).text)
        if p.look("Use as example", press=True):
            raise Missing("The same person could approve the own correction")
    with a.step("Measure the fixed rules on the labelled cases") as note:
        a.more("AI quality tests")
        p.go("Run the tests")
        p.wait("Fixed rules only")
        p.go("Start")
        p.gone("Fixed rules only")
        end = time.monotonic() + 600
        while not (state := p.bring(re.compile("^(Waiting|Running|Finished|Failed)")).text).startswith("Finished"):
            if state.startswith("Failed") or time.monotonic() > end:
                raise Missing(f"The tests did not finish: {state}")
            time.sleep(3)
        note.append(state)
        p.go(re.compile("^Last run"))
        p.wait("Test run", 40)
        note += [f"{a_} {b_}" for a_, b_ in zip(p.texts(), p.texts()[1:], strict=False) if re.fullmatch(r"\d+ of \d+", b_)][:12]
        p.bring("All cases")
    with a.step("One conversation is not enough for an average of a person") as note:
        a.more("Employees")
        a.period(note, IN_ORDER)
        note.append(p.wait(IN_ORDER).text)
        p.go("Meera Pillai")
        p.wait_any(["Average by parameter", re.compile("^One conversation|^Strengths$|^Seen once$")], 40)
        lines = p.read()
        if any(re.fullmatch(r"\d\.\d of 5", t) for t in lines):
            raise Missing("An average is shown, although one conversation was scored")
        note.append("Meera Pillai: " + next(t for t in lines if re.search(r"^\d+ conversations?, \d+ scored$", t)) + ", no average")
        p.bring("Average by parameter")
        a.journal.shot("person")
    with a.step("Google Meet: the page says what works and what is still needed") as note:
        a.more("Google Meet consultations")
        p.bring("What works")
        lines = p.read()
        note += lines[lines.index("What works") + 1:][:6]
    if a.o.administrator not in a.logins:
        return print("No --administrator was given, so the accounts and settings are not tested")
    email, first = a.logins[a.o.administrator]
    own = f"Test-{secrets.token_hex(6)}"
    with a.step("The administrator must choose an own password at the first sign-in"):
        a.sign_out()
        p.typed("Email", email)
        p.typed("Password", first, secret=True)
        p.go("Sign in")
        p.wait("Choose your own password", 60)
        p.typed("Password you just used", first, secret=True)
        p.typed("New password", own, secret=True)
        p.typed("New password again", own, secret=True)
        p.go("Save password")
        p.wait("More", 60)
    with a.step("A second person approves the correction as an example for later tests") as note:
        a.more("Corrections")
        p.bring(reason)
        p.go("Use as example")
        p.gone(reason, 40)
        p.go("Approved")
        note.append("approved: " + p.wait(reason, 40).text)
    with a.step("Add an account. Its temporary password is shown once") as note:
        a.more("Accounts")
        p.go("Add an account")
        p.typed("Name", "Asha Verma")
        p.typed("Email", "asha.verma@example.com")
        p.go("Quality reviewer")
        p.go("Add")
        p.wait("Temporary password", 40)
        p.go("Done")
        note.append(p.bring(re.compile("asha.verma@example.com")).text)
    with a.step("Block that account"):
        p.go("Asha Verma")
        p.go("Block sign-in")
        p.bring("Cannot sign in")
    with a.step("Change how long conversations are kept") as note:
        a.more("Settings")
        p.typed("Keep conversations for (days)", "5")
        note.append(p.wait(re.compile("^Enter a whole number from")).text)
        p.typed("Keep conversations for (days)", "400")
        p.go("Save")
        p.gone("Save", 30)
        a.more("Settings")
        if p.bring("Keep conversations for (days)", field=True).text != "400":
            raise Missing("The setting was not kept")
    with a.step("Look at the state of the server and its AI models") as note:
        a.more("System state")
        p.wait("The server is processing uploads.", 40)
        lines = p.read()
        note += [t for t in lines if re.search("Qwen|Whisper|Hinglish|e5|Paddle|PP-OCR|pyannote", t)][:8]
    with a.step("The history of the server's work"):
        a.more("Processing history")
        p.wait("Finished", 40)
    with a.step("The audit history names every step, and nothing in it was changed") as note:
        a.more("Audit history")
        p.go("Check that nothing was changed")
        note.append(p.wait(re.compile("None was changed or removed"), 40).text)
        a.journal.shot("audit")


def management(a: App) -> None:
    p = a.phone
    a.begin()

    def entries() -> int:
        """How many entries the list on this page says it has, at its end. Long lists load their next part on the way."""
        for _ in range(20):
            end = p.bring(re.compile(r"^([\d,]+ entr(y|ies)|Loading more)$"), up=False, most=200).text
            if end != "Loading more":
                return int(re.match(r"[\d,]+", end)[0].replace(",", ""))
            time.sleep(0.5)
        raise Missing("The end of the list did not load")

    def people(kind: str, known: list[str]) -> None:
        a.more(kind)
        p.wait(IN_ORDER, 40)
        shown = [t for t in p.read() if t in known]
        note.append(", ".join(shown))
        if sorted(shown) != sorted(known) or shown != sorted(shown):
            raise Missing(f"Expected all of {', '.join(sorted(known))} in alphabetical order")

    with a.step("The overview shows both averages and what waits for a decision") as note:
        a.tab("Home")
        p.wait("Overview")
        p.go("30 days")
        p.wait("What to show")
        p.go("All time")
        p.go("Show results")
        p.gone("What to show")
        chats, talks = a.averages()
        note += [f"conversations: {chats}", f"consultations: {talks}"]
        if any(x.startswith("No overall score") for x in (chats, talks)):
            raise Missing("One of the two averages is missing")
        a.journal.shot("dials")
        lines = p.read()
        waiting = lines[lines.index("Needs attention") + 1:lines.index("Quality by week")]
        note += [t for t in waiting if t[0].isdigit()]
        note.append(next(t for t in lines if t.startswith("Average score by week")))
        note += [f"{number} {name}" for number, name in zip(lines, lines[1:], strict=False) if name in ("WhatsApp chats", "Calls", "Consultations") and number.isdigit()]
        p.bring("Quality by week")
        a.journal.shot("weeks")
    for one, title, link in (("open flag", "Risks", "open flags"), ("statement to verify", "Statements", "statements to verify"), ("follow-up waiting", "Follow-ups", "follow-ups waiting")):
        with a.step(f"The number of {link} on the overview is the length of the list behind it") as note:
            a.tab("Home")
            p.wait("Overview")  # the Home tab leads back from the list opened before
            p.top()
            line = p.bring(re.compile(rf"^\d+ ({one}|{link})$"))
            p.touch(line.above("clickable") or line)
            p.wait("Actions", 30)
            found = entries()
            note.append(f"overview: {line.text}, list: {found}")
            if found != int(line.text.split()[0]):
                raise Missing("The two numbers differ")
            p.top()
            a.journal.shot(title.lower())
    with a.step("What is missed most often, with the conversations behind it") as note:
        a.more("Management analytics")
        p.wait("What is missed most often", 40)
        a.journal.shot("gaps")
        p.go("Every customer question was answered.")
        note.append(p.wait(re.compile("^Missing in "), 30).text)
        p.wait("Conversations", 30)
        a.journal.shot("behind")
        p.back()
        p.gone(re.compile("^Missing in "))
    with a.step("What customers ask about, their objections and complaints") as note:
        p.top()
        p.go("Customers")
        p.wait("What customers ask about", 40)
        a.journal.shot("customers")
        lines = p.read()
        for title in ("Concerns and objections", "Complaints", "How customers sounded at the end"):
            if title not in lines:
                raise Missing(f"“{title}” is missing")
        note.append("concerns, for example " + lines[lines.index("In the customers' own words.") + 1])
    with a.step("Possible missed opportunities, without any invented revenue") as note:
        p.top()
        p.go("Opportunities")
        p.wait("Possible missed opportunities", 40)
        a.journal.shot("opportunities")
        lines = p.read()
        lines = lines[lines.index("Possible missed opportunities") + 1:]
        note += lines[:8]
        if any("₹" in t for t in lines):
            raise Missing("An amount of money is shown, although no sales are known")
    with a.step("Employees: in alphabetical order, with an average only from enough conversations") as note:
        people("Employees", ["Arjun Nair", "Kabir Mehta", "Meera Pillai", "Riya Sharma"])
        p.top()
        a.journal.shot("list")
        p.go("Kabir Mehta")
        p.wait("Show the conversations", 40)
        a.journal.shot("person")
        note.append(p.wait(re.compile(r"^\d+ conversations?, \d+ scored$")).text)
        p.bring("Coaching suggestions")
        a.journal.shot("coaching")
        lines = p.read()
        note.append("coaching: " + lines[lines.index("Coaching suggestions") + 1])
    with a.step("Astrologers: the same rules") as note:
        people("Astrologers", ["Acharya Dev", "Jyotishi Kavita", "Pandit Nilesh"])
        p.go("Pandit Nilesh")
        p.wait("Show the conversations", 40)
        note.append(p.wait(re.compile(r"^\d+ conversations?, \d+ scored$")).text)
        a.journal.shot("person")
    with a.step("Customer summaries: one waits, one was sent back, one is approved") as note:
        a.more("Customer summaries")
        for tab, title in (("To approve", "Consultation without a gemstone"), ("Sent back", "Consultation with a health promise"), ("Approved", "Career consultation, well explained")):
            p.top()
            p.go(tab)
            p.wait(title, 30)
            note.append(f"{tab}: {title}")
    with a.step("An escalated risk keeps the reason a reviewer gave") as note:
        a.tab("Actions")
        p.go("Risks")
        p.go("Escalated")
        note.append(p.bring(re.compile("results must never be guaranteed")).text)
        a.journal.shot("escalated")


def trouble(a: App) -> None:
    p = a.phone
    with a.step("Install the finished app", vital=True) as note:
        a.install(note)
        p.start()
        p.wait("Server address", 60, field=True)
    with a.step("Addresses that lead nowhere are explained") as note:
        for address, answer in (("not a server", re.compile("^Enter an address such as")), (a.o.server.split(":")[0] + ":9", UNREACHABLE)):
            p.typed("Server address", address)
            p.go("Connect")
            note.append(f"{address}: {p.wait(answer, 60).text}")
    if a.o.code:
        with a.step("A certificate with another code is not accepted"):
            p.typed("Server address", a.o.server)
            p.go("Connect")
            p.wait("Is this your server?", 60)
            p.go("They are different")
            p.wait("Server address", field=True)
    with a.step("A wrong password is refused, with the on-screen keyboard open") as note:
        a.connect()
        p.shell("settings put secure show_ime_with_hard_keyboard 1")
        p.typed("Email", a.logins["employee"][0])
        p.typed("Password", "wrong-password-1", secret=True)
        p.touch(p.bring("Password", field=True))
        time.sleep(2)
        note.append("the on-screen keyboard is " + ("open" if "mInputShown=true" in p.shell("dumpsys input_method") else "not available here"))
        a.journal.shot("keyboard")
        p.go("Sign in")
        p.wait("The email or password is not correct.", 30)
        p.hide_keyboard()
        p.shell("settings put secure show_ime_with_hard_keyboard 0")
    with a.step("An employee sees the own work, but no scores and no management pages") as note:
        a.sign_in("employee")
        a.sample()
        a.tab("Home")
        note.append(p.wait(re.compile("^Hello, ")).text)
        a.tab("More")
        lines = p.read()
        shown = [t for t in ("Management analytics", "Employees", "Risks and interventions", "Accounts", "Audit history") if t in lines]
        if shown:
            raise Missing(f"An employee can open: {', '.join(shown)}")
    with a.step("Without a network the app says so and keeps what is shown") as note:
        document = re.compile("Sample gemstone catalogue")
        p.network(False)
        time.sleep(3)
        try:
            a.more("Knowledge base")
            p.wait(UNREACHABLE, 60)
            p.network(True)
            end = time.monotonic() + 90
            while not p.look(document):  # the phone needs a moment to connect again
                again = p.look("Try again", press=True)
                if again:
                    p.touch(again)
                if time.monotonic() > end:
                    raise Missing("With the network back, “Try again” did not load the page")
                time.sleep(3)
            note.append("with the network back, “Try again” loads the page")
            p.network(False)
            time.sleep(3)
            for pulled in (1, 2, 3):  # a slow emulator does not notice every gesture
                p.swipe(down=False, share=0.6)  # pulls the page down, which loads it again
                try:
                    note.append(p.wait(UNREACHABLE, 20).text)
                    break
                except Missing:
                    if pulled == 3:
                        raise
            if pulled > 1:
                note.append(f"the page was pulled {pulled} times")
            note.append("still there: " + p.wait(document, 10).text)
        except Missing:
            p.network(True)
            raise
    with a.step("An upload waits without a network, survives the end of the app and then goes on") as note:
        p.network(False)
        try:
            a.add("Exported chat", "Choose the file", "wa16.txt")
            p.typed("Title (optional)", "Sent after a break")
            p.go("Upload")
            note.append("without a network: " + p.wait(re.compile("^Waiting for a connection"), 60).text)
            p.stop()
        finally:
            p.network(True)
        time.sleep(4)
        p.start()
        p.wait("More", 90)
        a.tab("Add")
        p.wait_any(["Sent from this phone", "Being sent"], 60)
        p.wait("Sent from this phone", 240)
        p.go("Sent after a break")
        a.ready(note)
    with a.step("The same file again is noticed"):
        a.add("Exported chat", "Choose the file", "wa16.txt")
        p.go("Upload")
        p.tap("Open the earlier one", 180)
        p.wait("Sent after a break", 40)
    with a.step("Share a chat from another app, as people do from WhatsApp") as note:
        manager = next(x for x in ("com.google.android.documentsui", "com.android.documentsui") if f"package:{x}" in p.shell("pm list packages documentsui").split())

        def share() -> bool:
            p.shell(f"am start -n {manager}/com.android.documentsui.files.FilesActivity")
            time.sleep(3)
            if not p.look("1 selected"):
                if not p.look("wa02.txt"):
                    p.downloads()
                p.touch(p.bring("wa02.txt"), hold=True)
                time.sleep(1)
            p.tap("Share")
            time.sleep(2)
            node = p.bring(re.compile("^(Analyse in )?AstroLaabh"), up=False)  # the first row holds the apps that were used most
            note.append(f"offered as “{node.text or node.desc}”")
            a.journal.shot("share-list")
            time.sleep(1.5)  # nobody presses while the list is still moving, and Android mixes up the two apps then
            p.touch(node)
            end = time.monotonic() + 20
            while time.monotonic() < end:
                if p.look("Add an exported chat"):
                    return True
                time.sleep(1)
            return p.front == APP

        if not share():  # seen once: Android opened the app, and half a second later the file manager was in front again
            note.append("Android had put the file manager back in front, so the file was shared a second time")
            share()
        p.wait("Add an exported chat", 40)
        p.wait("wa02.txt", 20)
        a.home()
    with a.step("Turning the phone keeps what was typed"):
        a.tab("Add")
        p.go("Exported chat")
        p.typed("Title (optional)", "Typed before turning")
        p.shell("settings put system accelerometer_rotation 0; settings put system user_rotation 1")
        time.sleep(3)
        try:
            if p.bring("Title (optional)", field=True).text != "Typed before turning":
                raise Missing("The text is gone after turning the phone")
            a.journal.shot("turned")
        finally:
            p.shell("settings put system user_rotation 0")
            time.sleep(2)
    with a.step("Large text and the dark appearance") as note:
        try:
            p.shell("settings put system font_scale 1.5; cmd uimode night yes")
            time.sleep(4)
            a.tab("Home")
            time.sleep(2)
            a.journal.shot("large-dark")
            a.tab("More")
            p.bring(re.compile("^AstroLaabh Intelligence 1"))
            note.append("every entry can still be reached")
        finally:
            p.shell("settings put system font_scale 1.0; cmd uimode night no")
            time.sleep(3)
    if a.o.server_stop and a.o.server_start:
        with a.step("The server is away for a while, and the app comes back by itself"):
            subprocess.run(a.o.server_stop, shell=True, check=True, capture_output=True, timeout=120)  # noqa: S602 - a command given by the person who runs this test
            try:
                p.stop()
                p.start()
                p.wait("Trying to reach the server", 90)
                a.journal.shot("server-away")
            finally:
                subprocess.run(a.o.server_start, shell=True, check=True, capture_output=True, timeout=300)  # noqa: S602
            p.wait("More", 120)
    with a.step("Start time and memory") as note:
        times = []
        for _ in range(5):
            p.stop()
            time.sleep(1)
            times.append(p.start())
            p.wait("More", 60)
        memory = re.search(r"TOTAL(?: PSS)?:?\s+(\d+)", p.shell(f"dumpsys meminfo {APP}"))
        a.journal.facts |= {"cold_start_ms": sorted(times), "memory_mb": round(int(memory[1]) / 1024) if memory else None}
        note.append(f"five cold starts: middle {statistics.median(times):.0f} ms, longest {max(times)} ms. Memory: {a.journal.facts['memory_mb']} MB" + (" (emulator)" if p.emulator else ""))
    if p.emulator:
        with a.step("What stays on the phone: no readable token, no password, no copies of uploads") as note:
            p.adb("root", check=False)
            time.sleep(4)
            p.adb("wait-for-device")
            folder = f"/data/data/{APP}"
            files = p.shell(f"find {folder} -type f").splitlines()
            if not files:
                raise Missing("The app's files could not be read, so nothing was checked")
            secrets = [f for f in p.shell(f"grep -rlaE 'eyJ[A-Za-z0-9_-]{{10,}}' {folder}").splitlines() if f]
            word = a.logins["employee"][1]
            secrets += [f for f in p.shell(f"grep -rlaF {word} {folder}").splitlines() if f]
            copies = [f for f in files if re.search(r"\.(txt|png|mp3|pdf|vtt)$", f)]
            log = p.shell("logcat -d")
            if secrets or copies or word in log or re.search(r"eyJ[\w-]{10,}\.", log):
                raise Missing(f"Found: {', '.join(secrets + copies) or 'a secret in the log'}")
            note.append(f"{len(files)} files looked at")
    with a.step("After signing out nothing opens without the password"):
        p.start()
        p.wait("More", 60)
        a.sign_out()
        p.stop()
        p.start()
        p.wait("Email", 60, field=True)


PARTS = {f.__name__: f for f in (whatsapp, consultation, knowledge, uncertainty, office, management, trouble)}


def crashes(a: App) -> None:
    """The system keeps a list of crashes and of times when an app did not react."""
    with a.step("No crash and no freeze during this part") as note:
        log = a.phone.shell("logcat -d -b crash")
        if APP in log:
            raise Missing(log[max(0, log.index(APP) - 200):][:3000])
        if a.phone.level >= 30:
            ends = re.findall(r"reason=(\d+) \(([A-Z ]+)\)", a.phone.shell(f"dumpsys activity exit-info {APP}"))
            bad = [name for code, name in ends if code in ("4", "5", "6")]
            if bad:
                raise Missing(f"Android ended the app because of: {', '.join(bad)}")
            note.append(f"{len(ends)} ends of the app, none by a crash or a freeze")


def write(journal: Journal) -> None:
    """The same results as a table that people can read."""
    lines = [f"# Phone test: {journal.phone.about}", "", f"{'An emulator, not a real phone. ' if journal.phone.emulator else ''}{sum(r['ok'] for r in journal.rows)} of {len(journal.rows)} steps passed.", ""]
    lines += [f"- {k}: {v}" for k, v in journal.facts.items()] + [""]
    for area in dict.fromkeys(r["part"] for r in journal.rows):
        lines += [f"## {area}", "", "| Step | Result | Seconds | Notes |", "|---|---|---:|---|"]
        for r in (r for r in journal.rows if r["part"] == area):
            notes = "<br>".join([*r["notes"], *([r["problem"][:400]] if not r["ok"] else [])]).replace("|", "/").replace("\n", " ")
            lines.append(f"| {r['step']} | {'passed' if r['ok'] else '**failed**'} | {r['seconds']:.0f} | {notes} |")
        lines.append("")
    if journal.phone.interruptions:
        lines += ["Windows of Android that were in the way: " + "; ".join(sorted(set(journal.phone.interruptions))), ""]
    (journal.folder / "report.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def tell_github(journal: Journal) -> None:
    """Shows failed steps on the page of the run, so nobody has to wait for the other phones to read them."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    def one_line(text: str) -> str:
        return text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    bad = [r for r in journal.rows if not r["ok"]]
    for r in bad[:9]:
        print(f"::error title={one_line(r['step']).replace(',', '%2C').replace(':', '%3A')}::{one_line(r['problem'][:700])}")
    print(f"::notice title={journal.phone.about.replace(',', '%2C')}::{len(journal.rows) - len(bad)} of {len(journal.rows)} steps passed", flush=True)


def read_logins(file: str, administrator: str | None) -> dict[str, tuple[str, str]]:
    """Only the demo accounts, so that this test never signs in as a real person, and the administrator if one is named."""
    found = {}
    for line in Path(file).read_text(encoding="utf-8").splitlines():
        m = re.search(r"\b(demo\.(\w+)@example\.com)\s+(\S+)\s*$", line)
        if m:
            found[m[2]] = (m[1], m[3])
        elif administrator and (m := re.search(rf"(?:^|\s)({re.escape(administrator)})\s+(\S+)\s*$", line)):
            found[administrator] = (m[1], m[2])
    if not {"manager", "expert", "employee"} <= found.keys():
        raise SystemExit("The file with the first passwords has no demo accounts. This test only runs against a server with sample data.")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apk", required=True)
    parser.add_argument("--server", required=True, help="address as a person would type it on the phone")
    parser.add_argument("--logins", required=True, help="the file first-logins.txt of the test server")
    parser.add_argument("--code", help="SHA-256 code of the server's own certificate")
    parser.add_argument("--administrator", help="only for a server that is thrown away after the test: signs in as this new administrator and chooses a password that nobody knows")
    parser.add_argument("--serial", help="which phone, if several are connected (adb devices)")
    parser.add_argument("--parts", default=",".join(PARTS))
    parser.add_argument("--out", default="device-results")
    parser.add_argument("--replace", action="store_true", help="removes an installed copy of the app first")
    parser.add_argument("--server-stop", help="command that stops the server for a moment")
    parser.add_argument("--server-start", help="command that starts it again")
    o = parser.parse_args()
    parts = [x.strip() for x in o.parts.split(",") if x.strip()]
    if unknown := set(parts) - PARTS.keys():
        parser.error(f"unknown parts: {', '.join(sorted(unknown))}")
    phone = Phone(o.serial)
    journal = Journal(Path(o.out), phone)
    app = App(phone, journal, o, read_logins(o.logins, o.administrator))
    print(f"{phone.about}, server {o.server}", flush=True)
    journal.area = parts[0]
    try:
        with journal.step("Copy the sample files to the phone", vital=True):
            phone.settle()
            phone.put(*(folder / name for name, folder in FILES.items()))
    except Exception:  # noqa: BLE001 - the report says what went wrong
        write(journal)
        tell_github(journal)
        return 1
    for part in parts:
        journal.area = part
        phone.shell("logcat -b all -c")
        o.replace = o.replace or part != parts[0]  # what this run installed may be removed by this run
        try:
            PARTS[part](app)
        except Exception as e:  # noqa: BLE001 - one part must not stop the others
            print(f"Part “{part}” stopped: {type(e).__name__}", flush=True)
        try:
            crashes(app)
        except Exception as e:  # noqa: BLE001
            print(f"Part “{part}”: {str(e)[:200]}", flush=True)
        (journal.folder / f"phone-{part}.log").write_text(phone.own_log(), encoding="utf-8")
        write(journal)
    tell_github(journal)
    failed = sum(not r["ok"] for r in journal.rows)
    print(f"\n{len(journal.rows) - failed} of {len(journal.rows)} steps passed. Results: {journal.folder}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
