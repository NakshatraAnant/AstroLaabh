"""AstroLaabh works in India. India has one time zone and no summer time, so a fixed distance to UTC is exact."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), "IST")
ZONE = "Asia/Kolkata"  # the same for the database


def india(value: datetime) -> datetime:
    """The same moment on an Indian clock. The server itself may run in any time zone."""
    return value.astimezone(IST)
