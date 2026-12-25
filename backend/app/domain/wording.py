"""Small helpers for sentences that people read."""
from __future__ import annotations

import re


def many(count: int, one: str, more: str) -> str:
    """many(1, "message was", "messages were") is "1 message was", with 3 it is "3 messages were"."""
    return f"{count} {one if count == 1 else more}"


_WOMAN = re.compile(r"\b(?:wife|daughter\w*|mother|mom|mum|sister|aunt|niece|bride|girl|lady|woman|grandmother|fianc[eé]e)\b", re.IGNORECASE)
_MAN = re.compile(r"\b(?:husband|son|sons|father|dad|brother|uncle|nephew|groom|boy|man|grandfather|fianc[eé])\b", re.IGNORECASE)
_PRONOUN = re.compile(r"\b(she|he|her|his|him|hers|herself|himself)\b(?:(['’])s\b)?(?:(\s+(?:also|now|still|only|then|already|never|always|really|currently|recently|often|just|later)))?(\s+)?([a-z]+)?", re.IGNORECASE)
_AFTER_OBJECT = frozenset("that to of the a an how when what why where which who if and or but for with in on at about by as from not there this it first".split())
_VERB = {"is": "are", "was": "were", "has": "have", "does": "do", "goes": "go", "isn": "aren", "wasn": "weren", "hasn": "haven", "doesn": "don"}


def _with_they(verb: str) -> str:
    if verb in _VERB:
        return _VERB[verb]
    if re.search(r"(?:ss|sh|ch|x|zz)es$", verb):
        return verb[:-2]
    if len(verb) > 4 and verb.endswith("ies"):
        return verb[:-3] + "y"
    return verb[:-1] if len(verb) > 3 and re.search(r"[^siu]s$", verb) else verb


def neutral(text: str) -> str:
    """Notes written by the AI must not guess whether a customer is a man or a woman.

    "Her", "his", "he" and "she" stay only when the text has just named a wife, a son and so on."""
    out, last = [], 0
    for m in _PRONOUN.finditer(text):
        word, before = m.group(1).lower(), text[:m.start()]
        if (_WOMAN if word in ("she", "her", "hers", "herself") else _MAN).search(before):
            continue
        adverb, space, after = m.group(3) or "", m.group(4) or "", m.group(5) or ""
        if word in ("she", "he"):
            new, after = "they" + ("’re" if m.group(2) else ""), _with_they(after) if after.islower() and not m.group(2) else after
        elif word == "his" or (word == "her" and after and after.lower() not in _AFTER_OBJECT):
            new = "their"
        else:
            new = {"her": "them", "him": "them", "hers": "theirs", "herself": "themselves", "himself": "themselves"}[word]
        out += [text[last:m.start()], new.capitalize() if m.group(1)[0].isupper() else new, adverb, space, after]
        last = m.end()
    return "".join(out) + text[last:]


def short(text: str, limit: int = 200) -> str:
    """Cuts a long text between two words and shows that something is missing."""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:–-") + "…"
