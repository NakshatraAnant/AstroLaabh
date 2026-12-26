"""Rebuilds a conversation from WhatsApp screenshots.

Bubbles are found by colour and position, not guessed from the words. The right-hand side is always the phone's
owner; whether that is AstroLaabh or the customer is only known if the user says so or the chat header shows it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import cv2
import numpy as np
from rapidfuzz import fuzz

from ..core.clock import IST
from ..domain.wording import many
from .extraction import Extraction, ExtractionError, Item, mask_phone
from .ocr import TextLine, sharpness

LOW, UNREADABLE = 0.80, 0.50
# The ticks behind the time are read as letters or strokes: "10:04 am W", "10:04 am 1 W". A number alone may belong to the message and is kept.
_CLOCK = re.compile(r"(?<!\d)(\d{1,2})\s?[:.;]\s?(\d{2})\s*([AaPp]\s?\.?\s?[Mm]\.?)?(?:\s*[^\w\s]{0,3}|\s*[vVwWJjIl/\\]{1,3}|(?<=[Mm.])(?=[\s1]*[vVwWJjIl/\\|])(?:\s?[vVwWJjIl/\\|1]){1,4})?\s*$")
_FAINT_CLOCK = re.compile(r"^\W*(\d{1,2})\s?[:.;,]?\s?([0-5]\d)\s*([AaPp])\s?\.?\s?(?:[Mm]|[Rr]?[Nn])\.?(?:\s*\S{0,3})?$")  # "1010 am", "10:09 an"
_EDITED = re.compile(r"\bedited\s*$", re.IGNORECASE)
_DAY = re.compile(r"^(?:today|yesterday|(?:mon|tues|wednes|thurs|fri|satur|sun)day|\d{1,2}[ /.-](?:\d{1,2}|[a-z]{3,9})[ /.,-]+\d{2,4}|[a-z]{3,9} \d{1,2},? \d{4})$", re.IGNORECASE)
_SYSTEM = re.compile(r"end-to-end encrypted|disappearing|missed (?:voice|video) call|unread message|business account|security code|created group|\badded\b", re.IGNORECASE)
_CHROME = re.compile(r"^(?:online|typing.*|last seen.*|message|type a message|tap here for.*|business account|click here.*|\d{1,3}%?|\+)$", re.IGNORECASE)
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


@dataclass
class Bubble:
    x0: int
    y0: int
    x1: int
    y1: int
    lines: list[TextLine] = field(default_factory=list)
    quoted: list[TextLine] = field(default_factory=list)
    kind: str = "message"  # message | centre
    side: str | None = None
    side_confidence: float = 0.0
    cut_top: bool = False
    cut_bottom: bool = False

    @property
    def width(self) -> int:
        return self.x1 - self.x0


def _background(image: np.ndarray, line: TextLine) -> np.ndarray:
    """Colour behind a line of text: the most common colour in and just around it."""
    h, w = image.shape[:2]
    pad = max(2, int(line.height * 0.18))
    crop = image[max(0, int(line.y0) - pad):min(h, int(line.y1) + pad), max(0, int(line.x0) - pad):min(w, int(line.x1) + pad)].reshape(-1, 3)
    keys = (crop.astype(np.int32) >> 3) @ np.array([1 << 10, 1 << 5, 1])
    values, counts = np.unique(keys, return_counts=True)
    return np.median(crop[keys == values[counts.argmax()]], axis=0)


def _chat_area(image: np.ndarray) -> tuple[int, int]:
    """Top and bottom of the scrolling chat. Wallpaper is always visible at the very edges, beside the bubbles."""
    height, width = image.shape[:2]
    edges = np.concatenate([image[:, 1:max(3, width // 120)], image[:, -max(3, width // 120):-1]], axis=1).astype(np.int16)
    middle = np.median(edges[int(height * 0.25):int(height * 0.8)].reshape(-1, 3), axis=0)
    wall = np.median(np.abs(edges - middle).max(axis=2), axis=1) < 12
    if wall[int(height * 0.25):int(height * 0.8)].mean() < 0.8:
        return 0, height
    top = bottom = None
    for y in range(int(height * 0.25), -1, -1):
        if not wall[max(0, y - 4):y + 1].any():
            top = y + 1
            break
    for y in range(int(height * 0.8), height):
        if not wall[y:y + 5].any():
            bottom = y
            break
    return top or 0, bottom or height


def _regions(image: np.ndarray, lines: list[TextLine], top: int, bottom: int) -> list[tuple[tuple[int, int, int, int], list[TextLine], np.ndarray]]:
    """Groups lines that sit on the same connected patch of background colour."""
    height, width = image.shape[:2]
    cut = max(3, width // 110)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (cut, cut))
    smooth = cv2.medianBlur(image, 3)
    colours: list[np.ndarray] = []
    owner: list[int] = []
    for line in lines:
        colour = _background(image, line)
        match = next((i for i, c in enumerate(colours) if np.abs(c - colour).max() <= 7), None)
        if match is None:
            colours.append(colour)
            match = len(colours) - 1
        owner.append(match)
    groups: dict[tuple[int, int], list[TextLine]] = {}
    boxes: dict[tuple[int, int], tuple[int, int, int, int]] = {}
    for index, colour in enumerate(colours):
        members = [l for l, o in zip(lines, owner, strict=True) if o == index]
        low, high = np.clip(colour - 11, 0, 255), np.clip(colour + 11, 0, 255)
        mask = cv2.inRange(smooth, low.astype(np.uint8), high.astype(np.uint8))
        for l in members:  # letters are holes in the patch; fill them so one bubble stays one piece
            mask[max(0, int(l.y0)):int(l.y1) + 1, max(0, int(l.x0) - 2):int(l.x1) + 3] = 255
        mask[:top] = 0
        mask[bottom:] = 0
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)  # wallpaper drawings must not link two bubbles
        _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
        for l in members:
            label = int(labels[min(height - 1, int(l.cy)), min(width - 1, int(l.cx))])
            key = (index, label)
            groups.setdefault(key, []).append(l)
            x, y, w, h, _area = stats[label]
            boxes[key] = (int(x), int(y), int(x + w), int(y + h))
    return [(boxes[k], groups[k], colours[k[0]]) for k in groups]


def _rows(lines: list[TextLine]) -> list[list[TextLine]]:
    rows: list[list[TextLine]] = []
    for line in sorted(lines, key=lambda l: l.cy):
        if rows and abs(line.cy - np.mean([l.cy for l in rows[-1]])) < 0.55 * max(line.height, rows[-1][0].height):
            rows[-1].append(line)
        else:
            rows.append([line])
    return [sorted(r, key=lambda l: l.x0) for r in rows]


@dataclass
class Page:
    items: list[Item]
    title: str | None
    day: date | None
    sharpness: float
    unplaced: list[str]
    layout_found: bool
    average: float
    cut_top: bool = False
    cut_bottom: bool = False


def read_page(image: np.ndarray, lines: list[TextLine], index: int, today: date | None = None) -> Page:
    height, width = image.shape[:2]
    lines = [l for l in lines if l.text.strip()]
    average = round(float(np.mean([l.score for l in lines])), 3) if lines else 0.0
    clear = sharpness(image, lines)
    top, bottom = _chat_area(image)
    outside = [l for l in lines if not top <= l.cy < bottom]
    box_hint = [l for l in lines if l.cy > 0.86 * height and _CHROME.match(l.text.strip())]  # the "Message" box
    regions = _regions(image, [l for l in lines if l not in outside and l not in box_hint], top, bottom)
    bubbles: list[Bubble] = []
    loose: list[TextLine] = outside + box_hint
    body = float(np.median([l.height for l in lines])) if lines else 20
    for (x0, y0, x1, y1), members, _colour in regions:
        w, h = x1 - x0, y1 - y0
        whole_width = w > 0.94 * width
        inner = h > 0.75 * height or (whole_width and h > 0.05 * height) or w < 1.2 * body
        if inner:
            loose += members  # header, wallpaper or input bar
            continue
        bubbles.append(Bubble(x0, y0, x1, y1, list(members)))
    # A reply quotes an earlier message in a tinted box inside the bubble: keep it apart from the new text.
    bubbles.sort(key=lambda b: -(b.width * (b.y1 - b.y0)))
    outer: list[Bubble] = []
    for b in bubbles:
        parent = next((o for o in outer if b.x0 >= o.x0 - 3 and b.x1 <= o.x1 + 3 and b.y0 >= o.y0 - 3 and b.y1 <= o.y1 + 3), None)
        if parent:
            parent.quoted += b.lines
        else:
            outer.append(b)
    outer.sort(key=lambda b: b.y0)

    header = [l for l in loose if l.cy < min(max(top, min((b.y0 for b in outer), default=height)) + 5, 0.16 * height) and l.x0 > 0.08 * width]
    names = [l for l in header if not _CLOCK.match(l.text) and not _CHROME.match(l.text.strip()) and l.cy > 0.028 * height and len(l.text) > 1 and l.x0 < 0.6 * width]
    title = mask_phone(max(names, key=lambda l: l.height).text.strip()) if names else None

    day: date | None = None
    items: list[Item] = []
    for b in outer:
        left, right = b.x0, width - b.x1
        text = " ".join(l.text for l in sorted(b.lines, key=lambda l: (l.y0, l.x0))).strip()
        centred = abs(left - right) < 0.07 * width and b.width < 0.9 * width and left > 0.06 * width
        if centred and (_DAY.match(text) or _SYSTEM.search(text) or not _CLOCK.search(text)):
            day = _day(text, today) or day
            items.append(Item(text=text, role="system", speaker="WhatsApp", confidence=round(min(l.score for l in b.lines), 3), media_index=index, meta={"box": [b.x0, b.y0, b.x1, b.y1]}))
            continue
        gap = (left - right) / width
        b.side = "right" if gap > 0 else "left"
        b.side_confidence = round(min(0.99, 0.6 + abs(gap) * 2.2), 2)
        b.cut_top, b.cut_bottom = _cut(image, b, top, bottom)
        items.append(_message(b, index, day))
        if "no_text" not in items[-1].flags and _emoji(image, b, body):
            items[-1].flag("emoji_not_read")
    placed = [i for i in items if i.role != "system"]
    if not placed and lines:
        rows = _rows(lines)
        items = [Item(text=" ".join(l.text for l in r), confidence=round(min(l.score for l in r), 3), media_index=index, flags=["layout_not_recognised", "speaker_unknown"]) for r in rows]
    unplaced = [l.text for l in loose if l not in header and not _CHROME.match(l.text.strip()) and not _CLOCK.match(l.text) and l.cy > 0.05 * height and len(l.text.strip()) > 2]
    return Page(items, title, day, clear, unplaced, bool(placed), average,
                bool(placed) and "cut_off_top" in placed[0].flags, bool(placed) and "cut_off_bottom" in placed[-1].flags)


def _cut(image: np.ndarray, b: Bubble, top: int, bottom: int) -> tuple[bool, bool]:
    """A whole bubble has rounded corners. If the first or last row is as wide as the middle, the edge was cut."""
    height = image.shape[0]

    def square(y_edge: int, y_in: int) -> bool:
        y_edge, y_in = int(np.clip(y_edge, 0, height - 1)), int(np.clip(y_in, 0, height - 1))
        x = b.x0 + 2 if b.side == "right" else b.x1 - 3  # the side without WhatsApp's little tail
        return bool(np.abs(image[y_edge, x].astype(int) - image[y_in, x].astype(int)).max() < 9)

    if b.y1 - b.y0 < 12:
        return False, False
    middle = (b.y0 + b.y1) // 2
    return b.y0 <= top + 3 and square(b.y0 + 1, middle), b.y1 >= bottom - 3 and square(b.y1 - 2, middle)


def _emoji(image: np.ndarray, b: Bubble, size: float) -> bool:
    """Text recognition passes over emojis without a word. Nearly all of them hold a compact patch of strong yellow, orange or red, which letters, ticks and the bar of a reply do not."""
    part = image[max(0, b.y0):b.y1, max(0, b.x0):b.x1].astype(int)
    if part.size == 0:
        return False
    blue, green, red = part[..., 0], part[..., 1], part[..., 2]
    warm = (red > 150) & (red >= green) & (green >= blue - 20) & (red - blue > 0.5 * red)
    count, _, boxes, _ = cv2.connectedComponentsWithStats(warm.astype(np.uint8), connectivity=8)
    return any(0.45 * size < w < 2.2 * size and 0.45 * size < h < 2.2 * size and area > 0.5 * w * h for _, _, w, h, area in boxes[1:count])


def _message(b: Bubble, index: int, day: date | None) -> Item:
    rows = _rows(b.lines)
    clock, flags = None, []
    body = [" ".join(l.text for l in r) for r in rows]
    if rows:
        faint = _FAINT_CLOCK.match(rows[-1][-1].text) if rows[-1][-1].x1 > b.x1 - 0.12 * b.width else None
        m = _CLOCK.search(body[-1])
        if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
            clock = f"{int(m.group(1))}:{m.group(2)}{' ' + re.sub(r'[^APMapm]', '', m.group(3)).upper() if m.group(3) else ''}"
            body[-1] = body[-1][:m.start()].rstrip()
        elif faint and 1 <= int(faint.group(1)) <= 12:
            clock = f"{int(faint.group(1))}:{faint.group(2)} {faint.group(3).upper()}M"
            body[-1] = " ".join(l.text for l in rows[-1][:-1])
        if clock and _EDITED.search(body[-1]):
            body[-1] = _EDITED.sub("", body[-1]).rstrip()
            flags.append("edited_in_whatsapp")
    text = " ".join(x for x in body if x).strip()
    scores = [l.score for l in b.lines]
    confidence = round(min(float(np.mean(scores)), min(scores) + 0.1), 3) if scores else 0.0
    item = Item(text=text or "[no readable text; possibly a photo, sticker, emoji or voice message]", speaker=b.side, speaker_confidence=b.side_confidence, confidence=confidence if text else 0.0,
                time_text=clock, media_index=index, flags=flags, meta={"box": [b.x0, b.y0, b.x1, b.y1], "side": b.side})
    if b.quoted:
        item.meta["quoted"] = " ".join(l.text for l in sorted(b.quoted, key=lambda l: (l.y0, l.x0)))
    if any(l.numbers_unclear for l in b.lines):
        item.flag("check_numbers")
    if not text:
        item.flag("no_text")
    elif confidence < UNREADABLE:
        item.flag("unclear_text")
    elif confidence < LOW:
        item.flag("low_confidence")
    if clock is None:
        item.flag("no_timestamp")
    elif day:
        item.sent_at = _at(day, clock)
    if b.cut_top:
        item.flag("cut_off_top")
    if b.cut_bottom:
        item.flag("cut_off_bottom")
    return item


def _day(text: str, today: date | None) -> date | None:
    """Only real calendar dates count. 'Today' says nothing about when the screenshot was taken."""
    t = text.strip().lower().replace(",", " ")
    m = re.match(r"^(\d{1,2})[ /.-]+([a-z]{3,9}|\d{1,2})[ /.-]+(\d{2,4})$", t) or None
    try:
        if m:
            month = _MONTHS.get(m.group(2)[:3]) if m.group(2).isalpha() else int(m.group(2))
            year = int(m.group(3)) + (2000 if int(m.group(3)) < 100 else 0)
            return date(year, month, int(m.group(1))) if month else None
        m = re.match(r"^([a-z]{3,9})\s+(\d{1,2})\s+(\d{4})$", t)
        if m and m.group(1)[:3] in _MONTHS:
            return date(int(m.group(3)), _MONTHS[m.group(1)[:3]], int(m.group(2)))
    except ValueError:
        return None
    if today and t in ("today", "yesterday"):
        return today - timedelta(days=t == "yesterday")
    return None


def _minutes(clock: str | None) -> int | None:
    m = re.match(r"(\d{1,2}):(\d{2})(?: (AM|PM))?", clock or "")
    if not m:
        return None
    hour = int(m.group(1)) % 12 + (12 if m.group(3) == "PM" else 0) if m.group(3) else int(m.group(1))
    return hour * 60 + int(m.group(2))


def _at(day: date, clock: str) -> datetime | None:
    minutes = _minutes(clock)
    return None if minutes is None else datetime(day.year, day.month, day.day, minutes // 60, minutes % 60, tzinfo=IST)


def _same(a: Item, b: Item) -> bool:
    """Is b (from the next screenshot) the same message as a? Either copy may be cut off by the screen edge."""
    if a.meta.get("side") != b.meta.get("side") or (a.time_text and b.time_text and a.time_text != b.time_text):
        return False
    if "cut_off_top" in b.flags and len(b.text) < len(a.text):
        return fuzz.ratio(a.text[-len(b.text):], b.text) >= 80
    if "cut_off_bottom" in a.flags and len(a.text) < len(b.text):
        return fuzz.ratio(b.text[:len(a.text)], a.text) >= 80
    return fuzz.ratio(a.text, b.text) >= 86


def _readable(page: Page) -> bool:
    return any(re.search(r"\w{2,}", i.text) and (i.confidence or 0) >= 0.3 and "no_text" not in i.flags for i in page.items)


def combine(pages: list[Page], owner: str = "unknown") -> Extraction:
    """Joins several screenshots in upload order, removes overlaps and applies what is known about who is who."""
    if not any(_readable(p) for p in pages):
        if any(p.sharpness < 0.26 for p in pages):
            raise ExtractionError("image_unreadable", "This screenshot is too blurred to read. Upload the original screenshot instead of a forwarded or photographed copy.")
        raise ExtractionError("no_text_found", "No messages were found in this image. Upload a WhatsApp screenshot.")
    result = Extraction([])
    merged = 0
    previous: list[Item] = []
    for n, page in enumerate(pages):
        items = page.items
        body = [i for i in items if i.role != "system"]
        if previous and body:
            for k in range(min(len(previous), len(body), 12), 0, -1):
                if all(_same(a, b) for a, b in zip(previous[-k:], body[:k], strict=True)):
                    drop = set(map(id, body[:k]))
                    first = items.index(body[k]) if k < len(body) else len(items)
                    items = [i for j, i in enumerate(items) if id(i) not in drop and not (i.role == "system" and j < first)]
                    merged += k
                    whole = body[k - 1]
                    if "cut_off_bottom" in previous[-1].flags and "cut_off_bottom" not in whole.flags:  # the next screenshot shows all of it
                        last = previous[-1]
                        last.text, last.time_text, last.sent_at, last.confidence, last.flags = whole.text, whole.time_text, whole.sent_at or last.sent_at, whole.confidence, list(whole.flags)
                    break
            else:
                a, b = _minutes(previous[-1].time_text), _minutes(body[0].time_text)
                dated = any(i.role == "system" and _DAY.match(i.text) for i in items[:2])
                if a is not None and b is not None and b < a - 1 and not dated:
                    result.note("screenshot_order_uncertain", f"Screenshot {n + 1} starts at an earlier time than screenshot {n} ends. Check that the screenshots are in the right order.", "warning")
                    for i in body[:1]:
                        i.flag("order_uncertain")
        result.items += items
        previous = body or previous

    title = next((p.title for p in pages if p.title), None)
    basis = "stated by the user"
    if owner == "unknown" and title and re.search(r"astro\s*laa?bh", title, re.IGNORECASE):
        owner, basis = "customer", "the chat header shows AstroLaabh as the contact"
    for i in result.items:
        side = i.meta.get("side")
        if i.role == "system" or side is None:
            continue
        if owner in ("team", "customer"):
            mine = side == "right"
            i.role = owner if mine else ("customer" if owner == "team" else "team")
            i.speaker = "Phone owner" if mine else (title or "Other person")
        else:
            i.role = "unknown"
            i.speaker = "Right side (phone owner)" if side == "right" else (title or "Left side")
            i.flag("speaker_unknown")

    messages = [i for i in result.items if i.role != "system"]
    weak = [i for i in messages if {"low_confidence", "unclear_text", "no_text"} & set(i.flags)]
    undated = [i for i in messages if i.sent_at is None]
    result.quality.update(
        source="whatsapp_screenshot", screenshots=len(pages), messages=len(messages), chat_title=title, phone_owner=owner, phone_owner_basis=basis if owner != "unknown" else None,
        average_confidence=round(float(np.mean([p.average for p in pages])), 3), sharpness=[p.sharpness for p in pages], overlapping_merged=merged,
        starts_mid_conversation=pages[0].cut_top, ends_mid_conversation=pages[-1].cut_bottom, unplaced_text=[{"screenshot": n + 1, "text": t} for n, p in enumerate(pages) for t in p.unplaced][:40],
    )
    note = result.note
    if owner == "unknown":
        note("phone_owner_unknown", "It is not clear whether this phone belongs to AstroLaabh or the customer. Choose who is on the right before analysing.", "action")
    if any(not p.layout_found for p in pages):
        note("layout_not_recognised", "Message bubbles could not be found in at least one image. The text is listed line by line, without speakers.", "action")
    if any(p.sharpness < 0.26 or p.average < 0.80 for p in pages):
        note("blurred", "At least one screenshot is blurred or low quality. Check the extracted text carefully.", "warning")
    if weak:
        note("unclear_messages", f"{many(len(weak), 'message was hard to read and is', 'messages were hard to read and are')} marked for checking.", "warning")
    if any("check_numbers" in i.flags for i in messages):
        note("check_numbers", "Two reading passes disagree about a number in at least one message. Compare it with the screenshot.", "warning")
    if undated:
        note("dates_missing", "Only the time of day is visible for some messages, so their dates are left blank.", "info")
    if any("no_timestamp" in i.flags for i in messages):
        note("times_missing", f"{many(sum('no_timestamp' in i.flags for i in messages), 'message has', 'messages have')} no readable time.", "info")
    if pages[0].cut_top:
        note("starts_mid_conversation", "The first message is cut off at the top, so earlier messages are missing.", "warning")
    if pages[-1].cut_bottom:
        note("ends_mid_conversation", "The last message is cut off at the bottom, so later messages are missing.", "warning")
    if merged:
        note("overlap_merged", f"{many(merged, 'message that appears on two screenshots was', 'messages that appear on two screenshots were')} merged.")
    if result.quality["unplaced_text"]:
        note("unplaced_text", f"{many(len(result.quality['unplaced_text']), 'piece', 'pieces')} of text could not be matched to a message. See the list below the messages.", "warning")
    return result
