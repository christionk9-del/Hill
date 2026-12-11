"""NYSE trading calendar (holidays and early closes) via exchange_calendars."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

import pandas as pd

ET = ZoneInfo("America/New_York")


@lru_cache(maxsize=1)
def _cal():
    import exchange_calendars as xc
    return xc.get_calendar("XNYS")


def now_et() -> datetime:
    return datetime.now(tz=ET)


def is_session(d: date) -> bool:
    return bool(_cal().is_session(pd.Timestamp(d)))


def previous_session(d: date) -> date:
    """Last session strictly before calendar day d."""
    c = _cal()
    ts = pd.Timestamp(d)
    if c.is_session(ts):
        return c.previous_session(ts).date()
    return c.date_to_session(ts, direction="previous").date()


def session_open_close(d: date) -> tuple[datetime, datetime]:
    c = _cal()
    ts = pd.Timestamp(d)
    o = c.session_open(ts).tz_convert(ET).to_pydatetime()
    cl = c.session_close(ts).tz_convert(ET).to_pydatetime()
    return o, cl


def last_completed_session(now: datetime) -> date:
    """The most recent session whose close (plus a 10-minute buffer) is at or before `now`."""
    today = now.astimezone(ET).date()
    if is_session(today):
        _, close = session_open_close(today)
        if now >= close + timedelta(minutes=10):
            return today
    return previous_session(today)


def next_session(d: date) -> date:
    """First session strictly after calendar day d."""
    c = _cal()
    ts = pd.Timestamp(d)
    if c.is_session(ts):
        return c.next_session(ts).date()
    return c.date_to_session(ts, direction="next").date()
