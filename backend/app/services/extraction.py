"""Shared shapes for extracted conversations, whatever they came from."""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field, replace
from datetime import datetime

from ..domain.wording import many

MAX_UNZIPPED = 60 * 1024 * 1024
LONGEST = 3000  # characters in one message
MOST_TEXT = 400_000  # characters in one conversation


class ExtractionError(Exception):
    """A problem the user can act on. code is stable; message is shown in the app."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@dataclass
class Item:
    text: str
    role: str = "unknown"  # team | customer | system | unknown
    speaker: str | None = None
    speaker_confidence: float | None = None
    confidence: float | None = None
    sent_at: datetime | None = None
    time_text: str | None = None
    start_ms: int | None = None
    end_ms: int | None = None
    flags: list[str] = field(default_factory=list)
    media_index: int | None = None
    meta: dict = field(default_factory=dict)

    def flag(self, name: str) -> None:
        if name not in self.flags:
            self.flags.append(name)


@dataclass
class Extraction:
    items: list[Item]
    quality: dict = field(default_factory=dict)

    def note(self, code: str, message: str, severity: str = "info") -> None:
        self.quality.setdefault("notes", []).append({"code": code, "message": message, "severity": severity})


def divide_long(found: Extraction, most: int) -> None:
    """Divides a message as long as a letter, or a transcript without paragraphs, so that each part can be read, quoted and
    answered on its own. Refuses what no computer would finish in a reasonable time."""
    size = sum(len(i.text) for i in found.items)
    if size > MOST_TEXT:
        raise ExtractionError("too_much_text", f"This conversation has {size:,} characters; the limit is {MOST_TEXT:,}. Upload a shorter period or split the file.")
    long = sum(len(i.text) > LONGEST for i in found.items)
    if not long:
        return
    found.items = [replace(i, text=part, flags=list(i.flags), meta=dict(i.meta)) for i in found.items for part in _parts(i.text)]
    if len(found.items) > most:
        raise ExtractionError("too_many_messages", f"This conversation has {len(found.items)} messages after its longest ones were divided; the limit is {most}. Split the file.")
    found.note("long_messages_divided", f"{many(long, 'very long message was', 'very long messages were')} divided into parts of up to {LONGEST:,} characters. Nothing was left out.")


def _parts(text: str) -> list[str]:
    parts = []
    while len(text) > LONGEST:
        ends = (max((m.end() for m in re.finditer(sign, text[:LONGEST])), default=0) for sign in (r"\n", r"[.!?।]\s", r"\s"))
        cut = next((end for end in ends if end > LONGEST // 2), LONGEST)
        parts.append(text[:cut].strip())
        text = text[cut:].strip()
    return [*parts, text] if text or not parts else parts


def check_office_file(data: bytes) -> None:
    """Word and Excel files are ZIP archives. One that unpacks to an unreasonable amount of text is refused before anything opens it."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            size = sum(i.file_size for i in archive.infolist() if i.filename.lower().endswith((".xml", ".rels")))
    except zipfile.BadZipFile as exc:
        raise ExtractionError("bad_document", "This file could not be opened. It may be damaged or password-protected.") from exc
    if size > MAX_UNZIPPED:
        raise ExtractionError("document_too_large", "This file contains more text than can be opened safely. Split it into smaller files.")


def mask_phone(text: str) -> str:
    """+91 98765 43210 -> +91 98••••••10. Phone numbers used as contact names are masked everywhere."""
    digits = [i for i, c in enumerate(text) if c.isdigit()]
    if len(digits) < 8:
        return text
    chars = list(text)
    for i in digits[4:-2]:
        chars[i] = "•"
    return "".join(chars)
