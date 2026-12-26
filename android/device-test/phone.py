"""A phone seen from outside: its screen is read as text, touched, typed on and photographed.

Only adb is used, Android's own tool. Nothing is built into the app for these tests, so the file that people install is the file that is tested.
"""
from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
import time
import traceback
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path

APP = "com.astrolaabh.intelligence"
DUMP = "/data/local/tmp/astro-screen.xml"
FLAGS = ("clickable", "enabled", "checked", "checkable", "selected", "focused", "scrollable", "password")


class Missing(AssertionError):
    """Something that a person would expect to see or to be able to press is not there."""


class Node:
    """One element of the screen."""

    def __init__(self, xml: ET.Element, parent: Node | None):
        a = xml.attrib
        self.text, self.desc, self.package = " ".join(a.get("text", "").split()), " ".join(a.get("content-desc", "").split()), a.get("package", "")
        self.kind, self.id = a.get("class", "").rsplit(".", 1)[-1], a.get("resource-id", "").rsplit("/", 1)[-1]
        self.flags = {f for f in FLAGS if a.get(f) == "true"}
        self.box = tuple(int(n) for n in re.findall(r"-?\d+", a.get("bounds", ""))) or (0, 0, 0, 0)
        self.parent = parent

    @property
    def middle(self) -> tuple[int, int]:
        return (self.box[0] + self.box[2]) // 2, (self.box[1] + self.box[3]) // 2

    @property
    def visible(self) -> bool:
        return self.box[2] - self.box[0] > 2 and self.box[3] - self.box[1] > 2

    def above(self, flag: str) -> Node | None:
        """This element, or the nearest one around it, that can be pressed, scrolled and so on."""
        node: Node | None = self
        while node and flag not in node.flags:
            node = node.parent
        return node

    @property
    def control(self) -> Node | None:
        """What a touch here would work on. A tab that is already open and a chosen option count too, although Android does not call them clickable."""
        return self.above("clickable") or self.above("checkable") or self.above("selected")

    def says(self, wanted: str | re.Pattern) -> bool:
        return any(wanted.search(v) if isinstance(wanted, re.Pattern) else v == wanted for v in (self.text, self.desc) if v)


def name(wanted: str | re.Pattern) -> str:
    return f"“{wanted.pattern if isinstance(wanted, re.Pattern) else wanted}”"


class Phone:
    def __init__(self, serial: str | None = None, adb: str | None = None):
        local = Path(__file__).resolve().parents[2] / ".toolchain" / "android-sdk" / "platform-tools"
        self.program = adb or shutil.which("adb") or next((str(p) for p in (local / "adb.exe", local / "adb") if p.exists()), "adb")
        self.chosen = ["-s", serial] if serial else []
        self.interruptions: list[str] = []  # windows of the system that got in the way, for the report
        self.notes: list[str] = []  # what the report of the current step has to mention
        self.level = int(self.shell("getprop ro.build.version.sdk"))
        self.about = f"{self.shell('getprop ro.product.manufacturer')} {self.shell('getprop ro.product.model')}, Android {self.shell('getprop ro.build.version.release')} (API {self.level})"
        self.emulator = self.shell("getprop ro.kernel.qemu") == "1" or self.shell("getprop ro.boot.qemu") == "1"

    # ------------------------------------------------------------ adb

    def adb(self, *parts: str, seconds: float = 90, check: bool = True) -> bytes:
        done = subprocess.run([self.program, *self.chosen, *parts], capture_output=True, timeout=seconds)  # noqa: S603 - our own arguments
        if check and done.returncode:
            raise RuntimeError(f"adb {parts[0]} failed: {(done.stderr or done.stdout).decode(errors='replace').strip()[:400]}")
        return done.stdout

    def settle(self, seconds: float = 300) -> None:
        """Waits for a phone that has just been switched on: its storage and its list of apps can take a minute longer than its screen."""
        end = time.monotonic() + seconds
        while True:
            try:
                told = self.shell("mkdir -p /sdcard/Download && touch /sdcard/Download/astro-test && rm /sdcard/Download/astro-test && pm path android && echo ready 2>&1")
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                told = str(e)
            if told.endswith("ready"):
                return
            if time.monotonic() > end:
                raise Missing(f"The phone's storage is not ready after {seconds:.0f} s: {told[:300]}")
            time.sleep(3)

    def shell(self, command: str, seconds: float = 60, check: bool = False) -> str:
        return self.adb("shell", command, seconds=seconds, check=check).decode("utf-8", "replace").replace("\r", "").strip()

    # ------------------------------------------------------------ reading the screen

    def screen(self) -> list[Node]:
        """Everything that can be seen now, from top to bottom."""
        for attempt in range(8):
            raw = self.adb("exec-out", f"rm -f {DUMP}; uiautomator dump {DUMP} 2>&1; cat {DUMP} 2>/dev/null", check=False).decode("utf-8", "replace")
            if "<hierarchy" in raw:
                nodes: list[Node] = []

                def walk(xml: ET.Element, parent: Node | None, found: list[Node] = nodes) -> Node:
                    node = Node(xml, parent)
                    found.append(node)
                    inner = [walk(child, node) for child in xml]
                    if node.kind == "EditText" and not node.desc:  # Compose tells the name of a field on an element inside it
                        node.desc = next((i.desc for i in inner if i.desc and i.box == node.box), "")
                    return node

                for child in ET.fromstring(raw[raw.index("<"):raw.rindex(">") + 1]):  # noqa: S314 - written by the phone's own tool
                    walk(child, None)
                stuck = next((n for n in nodes if re.search(r"isn.t responding|keeps stopping|has stopped", n.text)), None)
                if stuck:
                    self.interruptions.append(stuck.text)
                    if re.search("AstroLaabh", stuck.text):
                        raise Missing(f"Android says: {stuck.text}")
                    choice = next((n for n in nodes if n.text in ("Wait", "Close app", "OK")), None)
                    if choice:
                        self.touch(choice)
                    continue
                if any(n.visible for n in nodes):
                    return [n for n in nodes if n.visible]
            if "could not get idle state" in raw and not self.leave_field():
                self.interruptions.append("the screen did not come to rest")
            time.sleep(0.4 + attempt / 4)
        raise Missing(f"The screen could not be read. Android says: {' '.join(raw.split())[:200]}")

    def leave_field(self) -> bool:
        """Android 9 reports a change with every blink of the cursor, and its tool describes a screen only after a second without changes.
        So the cursor has to leave the field first: the keyboard is closed and the focus moves on. Nothing is pressed or typed by that."""
        if self.level != 28:
            return False
        self.hide_keyboard()
        # After a touch only text fields can have the focus. "End of the line" is a harmless key that ends this state.
        # "Next field" then goes on to a button, or to another text field, and then the next attempt moves on from there.
        self.shell("input keyevent 123 261")
        return True

    def texts(self) -> list[str]:
        return [t for n in self.screen() for t in (n.text or n.desc,) if t]

    @property
    def front(self) -> str:
        """The app that is shown now."""
        return self.screen()[0].package

    @staticmethod
    def pick(nodes: list[Node], wanted: str | re.Pattern, press: bool = False, field: bool = False) -> Node | None:
        """The last match is the deepest one: a button below a heading with the same words, or the tab below the page title."""
        found = [n for n in nodes if n.says(wanted) and (n.kind == "EditText") == field]
        if press:
            found = [n for n in found if n.control and "enabled" in n.control.flags]
        return found[-1] if found else None

    def look(self, wanted: str | re.Pattern, press: bool = False, field: bool = False) -> Node | None:
        return self.pick(self.screen(), wanted, press, field)

    def wait(self, wanted: str | re.Pattern, seconds: float = 20, press: bool = False, field: bool = False) -> Node:
        return self.wait_any([wanted], seconds, press, field)[1]

    def wait_any(self, wanted: list[str | re.Pattern], seconds: float = 20, press: bool = False, field: bool = False) -> tuple[int, Node]:
        """Waits until one of these is on the screen, and says which."""
        started = time.monotonic()
        while True:
            nodes = self.screen()
            for n, one in enumerate(wanted):
                node = self.pick(nodes, one, press, field)
                if node:
                    return n, node
            passed = time.monotonic() - started
            if passed > seconds:
                there = [n.text or n.desc for n in nodes if n.text or n.desc]
                raise Missing(f"{' or '.join(map(name, wanted))} {'cannot be pressed' if press else 'is not on the screen'} after {seconds:.0f} s. The screen shows: {' | '.join(there)[:700]}")
            time.sleep(min(6.0, 0.3 + passed / 15))  # looking costs the phone time, so long waits look less often

    def gone(self, wanted: str | re.Pattern, seconds: float = 20) -> None:
        end = time.monotonic() + seconds
        while self.look(wanted):
            if time.monotonic() > end:
                raise Missing(f"{name(wanted)} is still on the screen after {seconds:.0f} s")
            time.sleep(0.3)

    # ------------------------------------------------------------ touching

    def touch(self, node: Node, hold: bool = False) -> None:
        x, y = node.middle
        self.shell(f"input swipe {x} {y} {x} {y} 900" if hold else f"input tap {x} {y}")

    def tap(self, wanted: str | re.Pattern, seconds: float = 20, hold: bool = False) -> Node:
        node = self.wait(wanted, seconds, press=True)
        self.touch(node, hold)
        return node

    def swipe(self, down: bool = True, nodes: list[Node] | None = None, share: float = 0.42, ms: int = 650) -> None:
        """Moves the longest list on the screen by less than its height, slowly enough that it does not run on."""
        nodes = nodes or self.screen()
        lists = sorted((n for n in nodes if "scrollable" in n.flags and n.box[3] - n.box[1] > 200), key=lambda n: n.box[3] - n.box[1])
        left, top, right, bottom = lists[-1].box if lists else (0, nodes[0].box[1], nodes[0].box[2], nodes[0].box[3])
        x, high, low = left + (right - left) * 9 // 10, top + int((bottom - top) * (0.5 - share / 2)), top + int((bottom - top) * (0.5 + share / 2))
        self.shell(f"input swipe {x} {low if down else high} {x} {high if down else low} {ms}")

    def pull(self) -> None:
        """Pulls a page down, which loads it again. Slowly: Android's tool waits for the app after every step, and a busy app would get too short a gesture."""
        self.swipe(down=False, share=0.6, ms=1800)

    def connections(self) -> list[str]:
        """The connections to the test server that are open on the phone."""
        return [" → ".join(line.split()[-2:]) for line in self.shell("ss -tn 2>/dev/null | grep ESTAB | grep 8443").splitlines()]

    @staticmethod
    def _sign(nodes: list[Node]) -> list:
        return [(n.text, n.desc, n.box) for n in nodes if n.text or n.desc]

    def bring(self, wanted: str | re.Pattern, press: bool = False, field: bool = False, up: bool = True, most: int = 40) -> Node:
        """Scrolls until it can be seen: first down to the end, then up to the start."""
        for down in (True, False) if up else (True,):
            before: list = []
            for _ in range(most):
                nodes = self.screen()
                node = self.pick(nodes, wanted, press, field)
                if node:
                    return node
                now = self._sign(nodes)
                if now == before:
                    break
                before = now
                self.swipe(down, nodes)
        raise Missing(f"{name(wanted)} is nowhere on this page{', or it cannot be pressed' if press else ''}. Visible now: {' | '.join(self.texts())[:500]}")

    def go(self, wanted: str | re.Pattern, up: bool = True) -> Node:
        """Scrolls to it and presses it."""
        node = self.bring(wanted, press=True, up=up)
        self.touch(node)
        return node

    def top(self) -> None:
        before: list = []
        for _ in range(40):
            nodes = self.screen()
            now = self._sign(nodes)
            if now == before:
                return
            before = now
            self.swipe(False, nodes, share=0.6)

    def read(self) -> list[str]:
        """The whole page as text, from the first line to the last."""
        self.top()
        found: list[str] = []
        before: list = []
        for _ in range(60):
            nodes = self.screen()
            now = self._sign(nodes)
            if now == before:
                break
            before = now
            for n in nodes:
                for t in {n.text, n.desc}:
                    if t and t not in found[-80:]:
                        found.append(t)
            self.swipe(True, nodes)
        return found

    def back(self) -> None:
        self.shell("input keyevent 4")

    # ------------------------------------------------------------ typing

    def field(self, label: str, below: str | None = None) -> Node:
        """The field with this label. When several have the same label, the first one below a heading is meant."""
        if below is None:
            return self.bring(label, field=True)
        self.bring(below)
        for _ in range(6):
            nodes = self.screen()
            at = next((i for i, n in enumerate(nodes) if n.says(below) and n.kind != "EditText"), None)
            hit = next((n for n in nodes[at + 1:] if n.kind == "EditText" and n.says(label)), None) if at is not None else None
            if hit:
                return hit
            self.swipe(True, nodes, share=0.2)
        raise Missing(f"The field “{label}” was not found below “{below}”")

    def typed(self, label: str, text: str, clear: bool = True, secret: bool = False, end: bool = False, below: str | None = None) -> None:
        """Types into the field with this label and checks that the text has arrived. Only plain Latin letters can be typed through adb.

        A text field counts several moves of the cursor between two pictures as one. These keys come faster than any person could press them, and a
        slow phone draws seldom, so a part of the old text can stay. Then the field is filled once more, and the report says so."""
        wanted = " ".join(text.split())
        for _ in range(3):
            shown = self._fill(label, text, clear, end, below)
            if len(shown) == len(text) if secret else shown == wanted if clear else shown.endswith(wanted) if end else wanted in shown:
                return
            if not clear:
                break
            self.notes.append(f"“{label}” was filled again: it held {len(shown)} characters instead of {len(text)}")
        raise Missing(f"The field “{label}” holds {len(shown)} characters instead of {len(text)}" if secret else f"The field “{label}” shows “{shown}” instead of “{text}”")

    def _fill(self, label: str, text: str, clear: bool, end: bool, below: str | None) -> str:
        """Types once, and returns what the field shows afterwards."""
        field = self.field(label, below)
        if end:  # the cursor goes where the finger is
            self.shell(f"input tap {field.box[2] - 24} {field.box[3] - 24}")
        else:
            self.touch(field)
        if self.level == 28:
            self.wait_keyboard(label)
        else:
            self.wait_focus(label)
        if clear and field.text and self.level >= 31:
            self.shell("input keycombination 113 29; sleep 0.5; input keyevent 67")  # Ctrl+A marks everything, then it is deleted
        elif end or (clear and field.text):
            self.shell(f"for i in {' '.join(map(str, range(6 if end else 12)))}; do input keyevent 20; done; input keyevent 123")  # line by line to the end of the last one
            if clear:
                self.shell("input keyevent " + " ".join(["67"] * (len(field.text) + 2)))
        for at in range(0, len(text), 60):  # long lines get lost on slow phones
            self.shell("input text " + shlex.quote(text[at:at + 60].replace(" ", "%s")))
        self.hide_keyboard()
        self.leave_field()
        return (self.field(label, below) if below else self.wait(label, field=True)).text

    def wait_focus(self, label: str) -> None:
        end = time.monotonic() + 8
        while time.monotonic() < end:
            if any(n.kind == "EditText" and "focused" in n.flags and n.says(label) for n in self.screen()):
                return
            time.sleep(0.3)
        raise Missing(f"The field “{label}” does not accept text")

    def wait_keyboard(self, label: str) -> None:
        """On Android 9 the screen cannot be read while a field has the focus. The keyboard tells that it has."""
        end = time.monotonic() + 8
        while time.monotonic() < end:
            if self.keyboard:
                time.sleep(0.7)  # until it has slid in, letters can get lost
                return
            time.sleep(0.3)
        raise Missing(f"The field “{label}” does not accept text")

    @property
    def keyboard(self) -> bool:
        return "mInputShown=true" in self.shell("dumpsys input_method")

    def hide_keyboard(self) -> None:
        if self.keyboard:
            self.back()
            time.sleep(0.5)

    # ------------------------------------------------------------ files, pictures and settings

    def put(self, *files: Path) -> None:
        """Copies files into the phone's Download folder, where people keep what they received."""
        for f in files:
            for attempt in range(4):
                try:
                    self.adb("push", str(f), f"/sdcard/Download/{f.name}", seconds=180)
                    break
                except (RuntimeError, subprocess.TimeoutExpired):
                    if attempt == 3:
                        raise
                    time.sleep(5)
            self.shell(f"touch /sdcard/Download/{shlex.quote(f.name)}")
            if self.level < 30:
                self.shell(f"am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d {shlex.quote('file:///sdcard/Download/' + f.name)}")
        for attempt in range(3 if self.level >= 30 else 0):  # a phone that was just switched on is still busy with a search of its own
            try:
                self.shell("content call --uri content://media --method scan_volume --arg external_primary", seconds=150)
                break
            except subprocess.TimeoutExpired:
                if attempt == 2:
                    raise

    def choose(self, file: str) -> None:
        """Finds a file in Android's own file picker."""
        end = time.monotonic() + 20
        while "documentsui" not in self.front:
            if time.monotonic() > end:
                raise Missing("Android's file picker did not open")
            time.sleep(0.3)
        node = self.look(file)
        if not node:
            self.downloads()
            node = self.bring(file)
        self.touch(node)
        end = time.monotonic() + 15
        while "documentsui" in self.front:
            if time.monotonic() > end:
                raise Missing(f"The file picker is still open after touching {file}")
            time.sleep(0.3)

    def downloads(self) -> None:
        """Opens the Download folder in Android's file app. Its entries can be pressed, but Android does not say so."""
        self.tap(re.compile("^Show roots$"))
        self.wait(re.compile("^Downloads$"), 20)
        time.sleep(0.6)  # the drawer slides in
        self.touch(self.wait(re.compile("^Downloads$"), 20))
        time.sleep(1.2)

    def picture(self, file: Path) -> None:
        file.write_bytes(self.adb("exec-out", "screencap -p", check=False))

    def start(self) -> int:
        """Opens the app and returns how long it took, in milliseconds."""
        out = self.shell(f"am start -W -n {APP}/.MainActivity")
        return int((re.search(r"TotalTime: (\d+)", out) or [0, 0])[1])

    def stop(self) -> None:
        self.shell(f"am force-stop {APP}")

    def own_log(self) -> str:
        """What Android wrote about the app: lines of its processes, lines of the system that name it, and which app was brought to the front, and why."""
        log = self.adb("logcat", "-d", "-v", "time", "-b", "main,system,crash,events", check=False).decode("utf-8", "replace").replace("\r", "")
        own = {n for pair in re.findall(rf"(?:Start proc (\d+):{re.escape(APP)}/|\bpid[= ](\d+)[^\n]{{0,40}}{re.escape(APP)}\b)", log) for n in pair if n} | set(self.shell(f"pidof {APP}").split())
        return "\n".join(line for line in log.splitlines() if APP in line or re.search(r" [A-Z]/(?:wm_|ActivityTaskManager|WindowManagerShell)", line) or (m := re.search(r"\(\s*(\d+)\):", line)) and m[1] in own)

    def network(self, on: bool, wifi: bool = True) -> None:
        """Switches Wi-Fi and mobile data, and waits until Android itself says so. A slow emulator needs a while, and forgets an order that comes too early."""
        end = time.monotonic() + 45
        while time.monotonic() < end:
            self.shell(f"svc wifi {'enable' if on and wifi else 'disable'}; svc data {'enable' if on else 'disable'}")
            for _ in range(8):
                now = re.search(r"Active default network: (\S+)", self.shell("dumpsys connectivity | grep -m 1 'Active default network'"))
                if not now or (now[1] != "none") == on:
                    return
                time.sleep(1)


class Journal:
    """What was done, how long it took, a picture of every step, and what went wrong."""

    def __init__(self, folder: Path, phone: Phone):
        self.folder, self.phone, self.rows, self.facts = folder, phone, [], {}
        folder.mkdir(parents=True, exist_ok=True)
        self.area = ""

    @contextmanager
    def step(self, title: str, vital: bool = False):
        """One step. When it fails, the next ones are still tried, because each says something of its own. Without a vital one nothing else makes sense."""
        row = {"part": self.area, "step": title, "ok": False, "seconds": 0.0, "picture": f"{len(self.rows) + 1:03d}-{self.area}.png", "notes": []}
        self.rows.append(row)
        started = time.monotonic()
        try:
            yield row["notes"]
            row["ok"] = True
        except Exception as e:
            row["problem"] = str(e) or type(e).__name__
            stem = row["picture"].removesuffix(".png")
            (self.folder / f"{stem}-problem.txt").write_text(
                traceback.format_exc() + "\n\nScreen:\n" + self.phone.adb("exec-out", f"cat {DUMP}", check=False).decode("utf-8", "replace") + "\n\nCrashes:\n" + self.phone.shell("logcat -d -b crash -t 200"), encoding="utf-8")
            if vital:
                raise
        finally:
            row["seconds"] = round(time.monotonic() - started, 1)
            row["notes"] += self.phone.notes
            self.phone.notes = []
            try:
                self.phone.picture(self.folder / row["picture"])
            except Exception as e:  # noqa: BLE001 - a missing picture must not hide the result
                row["notes"].append(f"no picture: {e}")
            print(f"{'ok  ' if row['ok'] else 'FAIL'} {row['seconds']:6.1f} s  {self.area}: {title}" + "".join(f"\n              {n}" for n in row["notes"]) + (f"\n              {row['problem']}" if not row["ok"] else ""), flush=True)
            self.save()

    def shot(self, name: str) -> None:
        """One more picture in the middle of a step."""
        self.phone.picture(self.folder / f"{len(self.rows):03d}-{self.area}-{name}.png")

    def save(self) -> None:
        good = sum(r["ok"] for r in self.rows)
        result = {"phone": self.phone.about, "emulator": self.phone.emulator, "facts": self.facts, "passed": good, "failed": len(self.rows) - good, "interruptions": self.phone.interruptions, "steps": self.rows}
        (self.folder / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
