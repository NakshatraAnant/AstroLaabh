"""Turns the labelled cases into the files the app accepts: WhatsApp exports, transcripts and label files."""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cases_calls  # noqa: E402
import cases_whatsapp  # noqa: E402

_LINE = re.compile(r"^([CT]) (?:(\d{2}/\d{2}/\d{4}) )?(\d{2}:\d{2}) (.*)$")
_TALK = re.compile(r"^([ACU]) (.*)$")


def chat_messages(case: dict) -> list[dict]:
    out, day = [], case["date"]
    for raw in case["chat"].strip().splitlines():
        who, date, clock, text = _LINE.match(raw).groups()
        day = date or day
        when = datetime.strptime(f"{day} {clock}", "%d/%m/%Y %H:%M")
        out.append({"ref": f"M{len(out) + 1}", "role": "customer" if who == "C" else "team", "name": case["customer"] if who == "C" else case["team"], "at": when.isoformat(), "text": text})
    return out


def export(case: dict, messages: list[dict]) -> str:
    """The exact layouts WhatsApp uses: Android (12-hour) and iPhone (bracketed, 24-hour)."""
    notice = "Messages and calls are end-to-end encrypted. Only people in this chat can read, listen to, or share them."
    lines, iphone = [], case.get("export") == "iphone"
    for i, m in enumerate(messages):
        when = datetime.fromisoformat(m["at"])
        stamp = f"[{when:%d/%m/%y}, {when:%H:%M}:{(i * 7) % 60:02d}]" if iphone else f"{when:%d/%m/%y}, {when.hour % 12 or 12}:{when:%M}\u202f{'pm' if when.hour >= 12 else 'am'} -"
        if i == 0:
            lines.append(f"{stamp} {m['name'] + ': ' + chr(0x200e) if iphone else ''}{notice}")
        lines.append(f"{stamp} {m['name']}: {m['text']}")
    return "\n".join(lines) + "\n"


def talk_turns(case: dict) -> list[dict]:
    out, counts = [], {"A": 0, "C": 0, "U": 0}
    for i, raw in enumerate(case["talk"].strip().splitlines()):
        who, text = _TALK.match(raw).groups()
        counts[who] += 1
        unclear = [float(x) for x in re.findall(r"\[unclear ([\d.]+)\]", text)]
        out.append({"ref": f"M{i + 1}", "label": f"{who}{counts[who]}", "role": {"A": "team", "C": "customer", "U": "unknown"}[who], "name": {"A": case["team"], "C": case["customer"], "U": None}[who],
                    "text": re.sub(r"\[unclear [\d.]+\]", "[unclear]", text), "confidence": min(unclear, default=0.95)})
    return out


def relabel(case: dict, turns: list[dict]) -> dict:
    """Labels use A4 or C2 (4th thing the astrologer said); convert them to message ids."""
    ref = {t["label"]: t["ref"] for t in turns}
    out = dict(case)
    for key in ("questions", "claims"):
        out[key] = {re.sub(r"^[ACU]\d+", lambda m: ref[m.group()], k): v for k, v in case.get(key, {}).items()}
    return out


def build(root: Path) -> None:
    for folder, cases in (("whatsapp", cases_whatsapp.CASES), ("calls", cases_calls.CASES)):
        target = root / folder
        target.mkdir(parents=True, exist_ok=True)
        for case in cases:
            chat = folder == "whatsapp"
            messages = chat_messages(case) if chat else talk_turns(case)
            labels = {k: v for k, v in (case if chat else relabel(case, messages)).items() if k not in ("chat", "talk")}
            labels.setdefault("type", "sales")
            labels["synthetic"] = True
            (target / f"{case['id']}.json").write_text(json.dumps({**labels, "messages": messages}, ensure_ascii=False, indent=1), encoding="utf-8")
            if chat:
                (target / f"{case['id']}.txt").write_text(export(case, messages), encoding="utf-8")
    print(f"wrote {len(cases_whatsapp.CASES)} chats and {len(cases_calls.CASES)} call transcripts")


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1])
