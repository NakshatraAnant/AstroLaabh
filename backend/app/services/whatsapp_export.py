"""Parses WhatsApp "Export chat" files from Android and iPhone.

Order in the file is always preserved. Anything assumed (such as day/month order) is recorded in the notes.
"""
from __future__ import annotations

import io
import re
import zipfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from itertools import pairwise

from ..domain.wording import many
from .extraction import MAX_UNZIPPED, Extraction, ExtractionError, Item, mask_phone

IST = timezone(timedelta(hours=5, minutes=30))
_DATE = r"(\d{1,4})[/.\-](\d{1,2})[/.\-](\d{1,4})"
_TIME = r"(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?\s*([AaPp]\.?\s?[Mm]\.?)?"
_ANDROID = re.compile(rf"^{_DATE},?\s+{_TIME}\s+[-–]\s+(.*)$")
_IPHONE = re.compile(rf"^\[{_DATE},?\s+{_TIME}\]\s*(.*)$")
_INVISIBLE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_MEDIA = re.compile(r"^<?(?P<a>media|image|photo|video|audio|sticker|gif|document|contact card|voice message)[^<>]*omitted>?$|\(file attached\)|<attached: ", re.IGNORECASE)
_DELETED = re.compile(r"^(?:this message was deleted|you deleted this message|यह संदेश हटा दिया गया)", re.IGNORECASE)
_EDITED = re.compile(r"\s*<this message was edited>\s*$", re.IGNORECASE)
_SYSTEM = re.compile(
    r"end-to-end encrypted|created (?:this )?group|added you|(?:^|\s)added (?!to cart)[^:]{1,60}$|\bleft$|changed (?:the|this|their|to)|security code|missed (?:voice|video) call|"
    r"^(?:voice|video) call|turned (?:on|off) disappearing|disappearing messages|is a contact|joined using|business account|blocked this contact|pinned a message|removed \+?\w",
    re.IGNORECASE,
)
# iPhone exports print notices as if a person had sent them.
_NOTICE = re.compile(r"^(?:messages and calls are end-to-end encrypted|this chat is with a business account|(?:missed )?(?:voice|video) call\b|you (?:created|added|removed|changed|turned|blocked|unblocked)\b|.{1,60} (?:created|changed|turned (?:on|off)|joined using|added) (?:this |the |disappearing )?(?:group|subject|icon|messages|invite))", re.IGNORECASE)
SESSION_GAP = timedelta(hours=24)


def decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def text_from_zip(data: bytes) -> tuple[bytes, list[str]]:
    """Reads only the chat text from an export ZIP; media names are listed, not opened."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [i for i in archive.infolist() if not i.is_dir()]
            chats = [i for i in names if i.filename.lower().endswith(".txt")]
            chats.sort(key=lambda i: (not i.filename.lower().endswith("_chat.txt"), "whatsapp" not in i.filename.lower(), -i.file_size))
            if not chats:
                raise ExtractionError("no_chat_in_zip", "This ZIP has no chat text file. Export the chat from WhatsApp and upload that ZIP or TXT.")
            chosen = chats[0]
            if chosen.file_size > MAX_UNZIPPED or chosen.file_size > 200 * max(chosen.compress_size, 1):
                raise ExtractionError("zip_too_large", "The chat file inside this ZIP is too large to open safely.")
            with archive.open(chosen) as fh:
                content = fh.read(MAX_UNZIPPED + 1)
            return content, [i.filename.rsplit("/", 1)[-1] for i in names if i is not chosen][:200]
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise ExtractionError("bad_zip", "This ZIP file is damaged or password-protected.") from exc


def _date_order(parts: list[tuple[int, int, int]]) -> tuple[str, bool]:
    """Returns (order, certain). 03/04/26 is ambiguous; use the evidence in the whole file before assuming."""
    if any(a > 31 for a, _, _ in parts):
        return "ymd", True
    if any(a > 12 for a, _, _ in parts):
        return "dmy", True
    if any(b > 12 for _, b, _ in parts):
        return "mdy", True

    def disorder(order: str) -> tuple[int, int]:
        days = [d for p in parts if (d := _to_date(p, order))]
        back = sum(1 for x, y in pairwise(days) if y < x)
        return back, (max(days) - min(days)).days if days else 0

    dmy, mdy = disorder("dmy"), disorder("mdy")
    if dmy[0] != mdy[0]:
        return ("dmy", True) if dmy[0] < mdy[0] else ("mdy", True)
    return "dmy", len(set(parts)) == 1 and parts[0][0] == parts[0][1]


def _to_date(parts: tuple[int, int, int], order: str) -> datetime | None:
    a, b, c = parts
    year, month, day = (a, b, c) if order == "ymd" else (c, b, a) if order == "dmy" else (c, a, b)
    try:
        return datetime(year + 2000 if year < 100 else year, month, day)
    except ValueError:
        return None


def parse(data: bytes, max_messages: int = 1500) -> Extraction:
    text = _INVISIBLE.sub("", decode(data)).replace("\u202f", " ").replace("\u00a0", " ")
    raw: list[dict] = []
    preamble = 0
    for line in text.splitlines():
        m = _ANDROID.match(line) or _IPHONE.match(line)
        if m:
            raw.append({"date": tuple(int(x) for x in m.group(1, 2, 3)), "time": m.group(4, 5, 6, 7), "rest": m.group(8)})
        elif raw:
            raw[-1]["rest"] += "\n" + line
        elif line.strip():
            preamble += 1
    if not raw:
        raise ExtractionError("not_whatsapp_export", "No WhatsApp messages were found. Use “Export chat” in WhatsApp and upload the TXT or ZIP it creates.")
    if len(raw) > max_messages:
        raise ExtractionError("too_many_messages", f"This export has {len(raw)} messages; the limit is {max_messages}. Export a shorter period or split the file.")

    order, certain = _date_order([r["date"] for r in raw])
    result = Extraction([])
    if preamble:
        result.note("text_before_first_message", f"{many(preamble, 'line', 'lines')} before the first dated message could not be placed and {'was' if preamble == 1 else 'were'} left out. The original file is kept.", "warning")
    previous: datetime | None = None
    sessions: list[dict] = []
    for r in raw:
        body = r["rest"].strip()
        item = Item(text=body, confidence=1.0, time_text=_time_text(r))
        item.sent_at = _timestamp(r, order)
        if item.sent_at is None:
            item.flag("timestamp_unreadable")
        elif previous and item.sent_at < previous - timedelta(minutes=1):
            item.flag("out_of_order")
        if item.sent_at:
            if previous is None or item.sent_at - previous > SESSION_GAP:
                sessions.append({"start": item.sent_at.isoformat(), "messages": 0})
            previous = max(previous, item.sent_at) if previous else item.sent_at
        if sessions:
            sessions[-1]["messages"] += 1
            sessions[-1]["end"] = item.sent_at.isoformat() if item.sent_at else sessions[-1].get("end")
        sender, message = _split_sender(body)
        if sender is None or _NOTICE.match(message):
            item.text = message
            item.role, item.speaker = "system", "WhatsApp"
        else:
            item.speaker, item.text, item.speaker_confidence = mask_phone(sender), message, 1.0
            _mark_content(item)
        result.items.append(item)

    people = Counter(i.speaker for i in result.items if i.role != "system")
    result.quality.update(
        source="whatsapp_export", date_order=order, date_order_certain=certain, timezone_assumed="Asia/Kolkata", sessions=sessions,
        participants=[{"name": n, "messages": c} for n, c in people.most_common()], messages=sum(people.values()),
        out_of_order=sum("out_of_order" in i.flags for i in result.items), media_missing=sum("media_not_included" in i.flags for i in result.items),
    )
    if not certain:
        result.note("date_order_assumed", "Dates could be read as day/month or month/day. Day/month was assumed. Message order is not affected.")
    if result.quality["out_of_order"]:
        result.note("timestamps_out_of_order", "Some timestamps go backwards. The order in the file was kept; please check it.", "warning")
    if result.quality["media_missing"]:
        result.note("media_missing", f"{many(result.quality['media_missing'], 'photo, voice or document message is', 'photo, voice or document messages are')} not in the export, so the content cannot be assessed.", "warning")
    if len(sessions) > 1:
        result.note("several_sessions", f"This export covers {len(sessions)} separate conversations (gaps of more than 24 hours).")
    if len(people) > 2:
        result.note("group_chat", f"{len(people)} people take part. Check who is from AstroLaabh.", "warning")
    if len(people) == 1:
        result.note("one_sided", "Only one person's messages are present, so replies cannot be assessed.", "warning")
    if not people:
        raise ExtractionError("no_messages", "This export contains only WhatsApp system notices, no messages.")
    return result


def _split_sender(body: str) -> tuple[str | None, str]:
    first = body.split("\n", 1)[0]
    colon = first.find(":")
    if colon == -1:
        return None, body
    sender = first[:colon].strip()
    if not sender or len(sender) > 80 or (_SYSTEM.search(first) and _SYSTEM.search(sender)):
        return None, body
    return sender.lstrip("~").strip(), body[colon + 1:].strip()


def _mark_content(item: Item) -> None:
    if _EDITED.search(item.text):
        item.text = _EDITED.sub("", item.text)
        item.flag("edited_in_whatsapp")
    if _DELETED.match(item.text):
        item.flag("deleted")
        item.text = "[deleted message]"
    elif m := _MEDIA.search(item.text):
        item.flag("media_not_included")
        kind = (m.group("a") or "").lower()
        caption = re.sub(r"^.*\(file attached\)\s*|<attached: [^>]*>\s*", "", item.text, flags=re.IGNORECASE).strip() if not kind else ""
        item.meta["media"] = kind or "file"
        item.text = f"[{kind if kind and kind != 'media' else 'photo, video or file'} not included in export]" + (f" {caption}" if caption else "")
    elif not item.text:
        item.flag("empty")
        item.text = "[empty message]"


def _time_text(r: dict) -> str:
    h, m, _, ampm = r["time"]
    return f"{'/'.join(str(x) for x in r['date'])} {h}:{m}{' ' + ampm.upper().replace('.', '').replace(' ', '') if ampm else ''}"


def _timestamp(r: dict, order: str) -> datetime | None:
    day = _to_date(r["date"], order)
    if day is None:
        return None
    hour, minute, second = int(r["time"][0]), int(r["time"][1]), int(r["time"][2] or 0)
    ampm = (r["time"][3] or "").lower().replace(".", "").replace(" ", "")
    if ampm:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if ampm == "pm" else 0)
    try:
        return day.replace(hour=hour, minute=minute, second=second, tzinfo=IST)
    except ValueError:
        return None
