"""Reads transcripts made elsewhere: Google Meet (DOCX or TXT), captions (VTT, SRT) and plain "Name: text" files.

Times are kept only when the file states them for that passage. Nothing is estimated.
"""
from __future__ import annotations

import io
import re

from ..domain.wording import many
from .extraction import Extraction, ExtractionError, Item, check_office_file
from .whatsapp_export import decode

FORMATS = {".vtt", ".srt", ".txt", ".docx"}
_CLOCK = r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?:[.,](\d{1,3}))?"
_CUE = re.compile(rf"^\s*{_CLOCK}\s*-->\s*{_CLOCK}")
_TIME_ONLY = re.compile(rf"^\W*{_CLOCK}\W*$")
_NAME = r"([^\W\d][^:\[\]()<>\n]{0,58}?)"
_LEAD = re.compile(rf"^\[?\(?{_CLOCK}\)?\]?\s*[-–]?\s*{_NAME}\s*:\s*(.+)$", re.DOTALL)
_TRAIL = re.compile(rf"^{_NAME}\s*[\[(]?{_CLOCK}[\])]?\s*:?\s*(.*)$", re.DOTALL)
_PLAIN = re.compile(rf"^{_NAME}\s*:\s+(.+)$", re.DOTALL)
_VOICE = re.compile(r"<v(?:\.[^ >]*)?\s+([^>]+)>(.*?)(?:</v>|$)", re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
_NOISE = re.compile(r"^(?:webvtt|note\b|kind:|language:|attendees|transcript$|meeting (?:ended|started)|this editable transcript|transcription ended|recording|.{3,80} - transcript)", re.IGNORECASE)


def _ms(groups: tuple) -> int:
    hours, minutes, seconds, fraction = groups
    return ((int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int((fraction or "0").ljust(3, "0"))


def parse(data: bytes, suffix: str, max_messages: int = 1500) -> Extraction:
    if suffix not in FORMATS:
        raise ExtractionError("unsupported_format", f"Supported transcript files: {', '.join(sorted(FORMATS))}.")
    if suffix == ".docx":
        from docx import Document

        check_office_file(data)
        try:
            blocks = [p.text for p in Document(io.BytesIO(data)).paragraphs]
        except Exception as exc:
            raise ExtractionError("bad_document", "This Word document could not be opened.") from exc
        items, left = _script("\n".join(blocks))
    else:
        text = decode(data).replace("\r\n", "\n")
        cues = any(_CUE.match(line) for line in text.split("\n")[:60])
        items, left = _cues(text) if cues else _script(text)
    items = _join(items)
    if not items:
        raise ExtractionError("no_transcript", "No spoken passages were found. Use “Name: text” lines, or a VTT, SRT or Google Meet transcript.")
    if len(items) > max_messages:
        raise ExtractionError("too_many_messages", f"This transcript has {len(items)} passages; the limit is {max_messages}.")
    result = Extraction(items)
    speakers = list(dict.fromkeys(i.speaker for i in items if i.speaker))
    unknown = sum(i.speaker is None for i in items)
    timed = sum(i.start_ms is not None for i in items)
    result.quality.update(source="transcript_file", participants=[{"name": n, "messages": sum(i.speaker == n for i in items)} for n in speakers], messages=len(items), timed_passages=timed)
    if unknown:
        result.note("speakers_missing", f"{many(unknown, 'passage has', 'passages have')} no speaker name, which is marked as unknown.", "warning")
    if timed < len(items):
        result.note("times_missing", f"{many(len(items) - timed, 'passage has', 'passages have')} no exact time in this file, so none is shown.", "info")
    if left:
        result.note("text_left_out", f"{many(left, 'line', 'lines')} before the first passage, such as the title and attendee list, {'was' if left == 1 else 'were'} left out. The original file is kept.", "info")
    if len(speakers) == 1 and not unknown:
        result.note("one_sided", "Only one speaker is present in this transcript.", "warning")
    result.note("confirm_speakers", "Confirm which speaker is from AstroLaabh before analysis.", "action")
    return result


def _cues(text: str) -> tuple[list[Item], int]:
    items: list[Item] = []
    for block in re.split(r"\n\s*\n", text):
        lines = block.strip().split("\n")
        at = next((i for i, l in enumerate(lines) if _CUE.match(l)), None)
        if at is None:
            continue
        g = _CUE.match(lines[at]).groups()
        body = "\n".join(lines[at + 1:]).strip()
        voices = _VOICE.findall(body) or [(None, body)]
        for name, said in voices:
            said = " ".join(_TAG.sub("", said).split())
            if name is None and (m := _PLAIN.match(said)) and len(m.group(1).split()) <= 5:
                name, said = m.group(1), m.group(2)
            if said:
                items.append(_item(said, name, _ms(g[:4]), _ms(g[4:])))
    return items, 0


def _script(text: str) -> tuple[list[Item], int]:
    items: list[Item] = []
    left = 0
    section: str | None = None
    pending: tuple[str, int] | None = None
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            pending = None if pending and items and items[-1].start_ms == pending[1] else pending
            continue
        if m := _TIME_ONLY.match(line):  # Google Meet prints a time every few minutes; it is not the time of each passage
            section = m.group().strip(" []()")
            continue
        if _NOISE.match(line) and not items:
            left += 1
            continue
        if (m := _LEAD.match(line)):
            items.append(_item(m.group(6), m.group(5), _ms(m.groups()[:4])))
            pending = None
        elif (m := _TRAIL.match(line)) and len(m.group(1).split()) <= 5:
            start = _ms(m.groups()[1:5])
            if m.group(6).strip():
                items.append(_item(m.group(6), m.group(1), start))
            else:
                pending = (m.group(1).strip(), start)
        elif pending:
            items.append(_item(line, pending[0], pending[1]))
            pending = None
        elif (m := _PLAIN.match(line)) and len(m.group(1).split()) <= 5:
            items.append(_item(m.group(2), m.group(1)))
            if section:
                items[-1].time_text = f"after {section}"
        elif items:
            items[-1].text += " " + line
        else:
            left += 1
    return items, left


def _item(text: str, name: str | None, start: int | None = None, end: int | None = None) -> Item:
    name = " ".join(name.split()).strip(" -–") if name else None
    item = Item(text=" ".join(text.split()), speaker=name or None, speaker_confidence=1.0 if name else 0.0, confidence=1.0, start_ms=start, end_ms=end)
    if not name:
        item.flag("speaker_unknown")
    if re.search(r"\[(?:inaudible|unclear|crosstalk)[^\]]*\]|\(inaudible\)", item.text, re.IGNORECASE):
        item.flag("unclear")
        item.confidence = 0.4
    return item


def _join(items: list[Item]) -> list[Item]:
    """Captions break sentences into pieces; pieces by the same person that follow closely belong together."""
    out: list[Item] = []
    for i in items:
        last = out[-1] if out else None
        if (last and last.speaker == i.speaker and i.speaker and None not in (last.end_ms, i.start_ms, last.start_ms) and i.start_ms - last.end_ms < 1500
                and i.start_ms - last.start_ms < 25_000 and not last.text.endswith((".", "?", "!", "।"))):
            last.text += " " + i.text
            last.end_ms = i.end_ms
            last.flags = list(dict.fromkeys(last.flags + i.flags))
            last.confidence = min(last.confidence or 1, i.confidence or 1)
        else:
            out.append(i)
    return out
