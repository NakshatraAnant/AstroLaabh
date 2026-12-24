"""Shared shapes for extracted conversations, whatever they came from."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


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


def mask_phone(text: str) -> str:
    """+91 98765 43210 -> +91 98••••••10. Phone numbers used as contact names are masked everywhere."""
    digits = [i for i, c in enumerate(text) if c.isdigit()]
    if len(digits) < 8:
        return text
    chars = list(text)
    for i in digits[4:-2]:
        chars[i] = "•"
    return "".join(chars)
