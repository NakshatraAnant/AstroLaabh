"""Suggests who is from AstroLaabh. Only a suggestion: a person confirms it before anything is analysed."""
from __future__ import annotations

import re
from collections import defaultdict

from ..domain import glossary as g
from ..domain import language, slots
from .extraction import Item

_COMPANY = re.compile(r"astro\s*laa?bh", re.IGNORECASE)
_INTRODUCES = re.compile(r"(?:welcome to|calling from|this is|i am|main|speaking from|se bol)\b[^.?!]{0,40}astro\s*laa?bh|astro\s*laa?bh\s+(?:se|team|support|sales)", re.IGNORECASE)
_MINE = re.compile(r"\b(?:my|mera|meri|mere|mujhe|main)\b|मेर[ाीे]|मुझे", re.IGNORECASE)
_YOURS = re.compile(r"\b(?:your|aapka|aapki|aapke|aapko)\b|आपक[ाीे]|आपको", re.IGNORECASE)

_PLACEHOLDER = re.compile(
    r"(?:unknown|unnamed|unidentified)(?: (?:speaker|caller|person|user))?|(?:speaker|person|participant|voice|user|guest)(?:[ _-]?\d+|[ _-]\w)?"
    r"|(?:the )?(?:customer|client|caller|host|astrologer|agent|employee|consultant|support|sales|team(?: member)?|admin|owner|me|you)(?: \d+)?", re.IGNORECASE)


def placeholder(label: str | None) -> bool:
    """"Speaker 2" or "Customer" says nothing about who it was."""
    return bool(_PLACEHOLDER.fullmatch(" ".join((label or "").split()).strip(" .:,-")))


def real_name(label: str | None) -> str | None:
    """The label, if it can be a person's name. Nobody may be greeted as "Unknown", as "Speaker 2" or with a phone number."""
    name = _COMPANY.sub(" ", " ".join((label or "").split()))
    name = " ".join(name.split()).strip(" .:,-–|()")
    return name if any(c.isalpha() for c in name) and "@" not in name and sum(c.isdigit() for c in name) < 3 and not placeholder(name) else None


def _signs(text: str) -> float:
    """Above zero sounds like the company, below zero like a customer."""
    value = 0.0
    if _INTRODUCES.search(text):
        value += 4
    for sentence in language.sentences(text):
        asks = language.is_question(sentence)
        if language.recommends(sentence) and not asks:
            value += 1.0
        if language.NEXT_STEP.search(sentence) and not asks:
            value += 0.7
        if g.keys("planet", sentence) and not asks:
            value += 0.7
        if any(s.attribute.startswith("price") for s in slots.extract(sentence)) and not asks:
            value += 0.6
        if language.CONCERN.search(sentence):
            value -= 1.0
        if language.purchase_interest(sentence):
            value -= 1.0
        if asks and language.topic(sentence) in ("price", "delivery", "authenticity", "returns", "wearing", "benefit"):
            value -= 1.0
        elif language.is_request(sentence) and language.topic(sentence) in ("price", "delivery", "returns"):  # "Pukhraj ka rate"
            value -= 1.0
        if language.NEED.search(sentence) and asks:
            value += 0.8
        value += 0.25 * (bool(_YOURS.search(sentence)) - bool(_MINE.search(sentence)))
    return value


def suggest(items: list[Item], known: dict[str, str] | None = None) -> dict[str, dict]:
    """{speaker label: {"role", "confidence", "why"}}. known maps lower-case staff names and aliases to staff ids."""
    known = known or {}
    said: dict[str, list[str]] = defaultdict(list)
    for i in items:
        if i.speaker and i.role != "system":
            said[i.speaker].append(i.text)
    if not said:
        return {}
    out: dict[str, dict] = {}
    for name in said:
        if match := next((k for k in known if k and (k == name.lower() or re.search(rf"\b{re.escape(k)}\b", name.lower()))), None):
            out[name] = {"role": "team", "confidence": 0.95, "why": "The name matches a team member.", "staff_id": known[match]}
        elif _COMPANY.search(name):
            out[name] = {"role": "team", "confidence": 0.95, "why": "The name contains AstroLaabh."}
    if out and len(said) == len(out) + 1:
        other = next(n for n in said if n not in out)
        out[other] = {"role": "customer", "confidence": 0.8, "why": "The only other person in the conversation."}
    if len(said) >= 2 and not out:
        signs = {n: sum(map(_signs, texts)) for n, texts in said.items()}
        ranked = sorted(signs, key=signs.get, reverse=True)
        gap = signs[ranked[0]] - signs[ranked[-1]]
        if gap >= 2.5:
            sure = round(min(0.9, 0.55 + gap / 25), 2)
            out[ranked[0]] = {"role": "team", "confidence": sure, "why": "Advises, explains or quotes prices."}
            for n in ranked[1:]:
                out[n] = {"role": "customer", "confidence": sure if len(ranked) == 2 else 0.5, "why": "Asks questions or describes a concern."}
    for name in said:
        out.setdefault(name, {"role": "unknown", "confidence": 0.0, "why": "Could not be told from the conversation."})
    return out
