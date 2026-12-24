"""Decides what an uploaded file really is from its first bytes. File names and declared types are not trusted."""
from __future__ import annotations

import logging
import re
import socket
import struct
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from ..core.config import get_settings

log = logging.getLogger("astro.files")


@dataclass(frozen=True)
class FileType:
    kind: str  # image | pdf | text | audio | video | document
    mime: str
    suffix: str


_AUDIO = {
    ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".aac": "audio/aac", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".flac": "audio/flac", ".amr": "audio/amr",
}
_VIDEO = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".mkv": "video/x-matroska", ".3gp": "video/3gpp", ".avi": "video/x-msvideo"}
RECORDING_FORMATS = sorted([*_AUDIO, *_VIDEO])
WHATSAPP_FORMATS = [".png", ".jpg", ".jpeg", ".webp", ".pdf", ".txt", ".zip"]
TRANSCRIPT_FORMATS = [".vtt", ".srt", ".txt", ".docx"]
KNOWLEDGE_FORMATS = [".csv", ".xlsx", ".pdf", ".txt", ".md", ".docx"]


def sniff(head: bytes, name: str) -> FileType | None:
    """None means the content is not a type this product accepts."""
    suffix = Path(name).suffix.lower()
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return FileType("image", "image/png", ".png")
    if head.startswith(b"\xff\xd8\xff"):
        return FileType("image", "image/jpeg", ".jpg")
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return FileType("image", "image/webp", ".webp")
    if head.startswith(b"%PDF-"):
        return FileType("pdf", "application/pdf", ".pdf")
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return FileType("audio", "audio/wav", ".wav")
    if head[:4] == b"RIFF" and head[8:12] == b"AVI ":
        return FileType("video", "video/x-msvideo", ".avi")
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"M4A ", b"M4B ") or suffix == ".m4a":
            return FileType("audio", "audio/mp4", ".m4a")
        found = ".mov" if brand == b"qt  " else ".3gp" if brand[:2] == b"3g" else ".mp4"
        return FileType("video", _VIDEO[found], found)
    if head[4:8] in (b"moov", b"mdat", b"wide", b"free") and suffix == ".mov":
        return FileType("video", "video/quicktime", ".mov")
    if head.startswith(b"OggS"):
        return FileType("audio", "audio/ogg", ".opus" if b"OpusHead" in head[:64] else ".ogg")
    if head.startswith(b"fLaC"):
        return FileType("audio", "audio/flac", ".flac")
    if head.startswith(b"#!AMR"):
        return FileType("audio", "audio/amr", ".amr")
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        found = ".webm" if b"webm" in head[:80] else ".mkv"
        return FileType("video", _VIDEO[found], found)
    if head.startswith(b"ID3") or (len(head) > 2 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        layer = (head[1] >> 1) & 3 if not head.startswith(b"ID3") else 1
        return FileType("audio", "audio/aac", ".aac") if layer == 0 else FileType("audio", "audio/mpeg", ".mp3")
    if head.startswith(b"PK\x03\x04"):
        if suffix == ".docx" or b"word/" in head:
            return FileType("document", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx")
        if suffix == ".xlsx" or b"xl/" in head:
            return FileType("document", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx")
        return FileType("text", "application/zip", ".zip")
    if _is_text(head):
        kept = suffix if suffix in (".txt", ".csv", ".md", ".vtt", ".srt") else ".txt"
        if head.lstrip(b"\xef\xbb\xbf")[:6] == b"WEBVTT":
            kept = ".vtt"
        return FileType("text", {".csv": "text/csv", ".vtt": "text/vtt"}.get(kept, "text/plain"), kept)
    return None


def _is_text(head: bytes) -> bool:
    if head[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return True
    if not head or b"\x00" in head:
        return False
    for cut in range(4):  # the sample may end in the middle of a character
        try:
            text = head[:len(head) - cut].decode("utf-8")
            break
        except UnicodeDecodeError:
            continue
    else:
        text = head.decode("latin-1")
    control = sum(c < " " and c not in "\r\n\t\f" for c in text)
    return control <= len(text) * 0.01


def clean_name(name: str) -> str:
    """Keeps a readable file name without folders or characters that could be misused."""
    base = re.split(r"[\\/]", name)[-1]
    base = re.sub(r"[\x00-\x1f\x7f<>:\"|?*\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", base).strip(" .")
    if len(base) > 160:
        base = base[:150] + Path(base).suffix[:10]
    return base or "file"


def scan(chunks: Iterable[bytes]) -> tuple[bool, str]:
    """(clean, note). Uses a ClamAV server when one is configured, and says so honestly when it is not."""
    settings = get_settings()
    if not settings.clamav_host:
        return True, "not_scanned"
    with socket.create_connection((settings.clamav_host, settings.clamav_port), timeout=60) as sock:
        sock.sendall(b"zINSTREAM\0")
        for chunk in chunks:
            sock.sendall(struct.pack(">I", len(chunk)) + chunk)
        sock.sendall(struct.pack(">I", 0))
        reply = sock.recv(4096).decode(errors="replace").strip("\0 \n")
    if reply.endswith("OK"):
        return True, "clean"
    if "FOUND" in reply:
        log.warning("upload rejected by virus scan: %s", reply)
        return False, reply.split(":", 1)[-1].replace("FOUND", "").strip()
    raise OSError(f"virus scanner answered: {reply[:200]}")
