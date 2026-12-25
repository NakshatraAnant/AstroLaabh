"""Small helpers for sentences that people read."""
from __future__ import annotations


def many(count: int, one: str, more: str) -> str:
    """many(1, "message was", "messages were") is "1 message was", with 3 it is "3 messages were"."""
    return f"{count} {one if count == 1 else more}"
