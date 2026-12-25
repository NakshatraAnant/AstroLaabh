"""Shared request rules and small response helpers."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
Kind = Literal["sales", "support", "consultation"]


class Body(BaseModel):
    """Unknown fields are rejected, so a misspelt field is an error and not silently ignored."""
    model_config = ConfigDict(extra="forbid")


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def ident(value: uuid.UUID | None) -> str | None:
    return str(value) if value else None


def page(items: list, total: int, offset: int, limit: int) -> dict:
    return {"items": items, "total": total, "offset": offset, "limit": limit, "has_more": offset + len(items) < total}
