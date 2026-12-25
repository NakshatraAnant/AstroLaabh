"""Management dashboards. All figures are counted live from processed conversations."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import select

from .. import models as m
from ..core.errors import not_found
from ..services import analytics
from .deps import Db, User, log, requires
from .schemas import Kind

router = APIRouter(prefix="/analytics", tags=["analytics"], dependencies=[requires("analytics.view")])


def filters(since: datetime | None = None, until: datetime | None = None, team: str | None = None, staff_id: uuid.UUID | None = None, type: Kind | None = None, source: Literal["whatsapp", "calls", "meet"] | None = None, risk: Literal["high", "medium", "low"] | None = None, demo: bool = False) -> analytics.Filter:
    return analytics.Filter(since, until, team or None, staff_id, type, source, risk, demo)


Chosen = Annotated[analytics.Filter, Depends(filters)]


@router.get("/dashboard")
def dashboard(f: Chosen, s: Db) -> dict:
    """Totals, averages, open work, weekly trend and recurring gaps, counted from stored results only."""
    return analytics.dashboard(s, f)


@router.get("/staff")
def staff(f: Chosen, s: Db, kind: Literal["employee", "astrologer"] | None = None) -> dict:
    """People in alphabetical order. Scores are not a ranking: conversations differ in type and difficulty."""
    return {"items": analytics.staff_list(s, f, kind), "minimum_for_average": analytics.ENOUGH, "teams": sorted(t for t in s.scalars(select(m.Staff.team).where(m.Staff.is_demo == f.demo, m.Staff.team.is_not(None)).distinct())), "outside_period": analytics.outside_period(s, f)}


@router.get("/staff/{staff_id}")
def person(staff_id: uuid.UUID, f: Chosen, s: Db) -> dict:
    """One person's results, with the conversations behind each recurring gap and the coaching advice that follows from it."""
    found = s.get(m.Staff, staff_id)
    if found is None:
        raise not_found("This person")
    return analytics.person(s, analytics.Filter(**{**f.__dict__, "demo": found.is_demo}), found)


@router.get("/customers")
def customers(f: Chosen, s: Db) -> dict:
    """What customers ask about, where answers are missing, their objections and complaints."""
    return {**analytics.customers(s, f), "outside_period": analytics.outside_period(s, f)}


@router.get("/opportunities")
def opportunities(f: Chosen, s: Db) -> dict:
    """Possible missed opportunities. These are signals in conversations, never an amount of money."""
    return {**analytics.opportunities(s, f), "outside_period": analytics.outside_period(s, f)}


@router.get("/gaps")
def gaps(f: Chosen, s: Db) -> dict:
    """Behaviours that are often missing, with how many conversations could be judged."""
    return {"items": analytics.gaps(s, f), "parameters": analytics.parameters(s, f), "outside_period": analytics.outside_period(s, f)}


@router.get("/export.csv")
def export(f: Chosen, user: User, s: Db) -> Response:
    """The filtered conversations as a table for a spreadsheet."""
    text = analytics.export_csv(s, f)
    log(s, user, "analytics.exported", None, None, demo=f.demo, rows=text.count("\n") - 1)
    return Response(text, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="astrolaabh-conversations.csv"', "Cache-Control": "private, no-store"})
