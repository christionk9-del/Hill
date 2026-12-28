"""US stock-market holidays and 1 PM closes. The strategy only uses regular stock-market hours, but MNQ
keeps trading on most holidays, so without this the bot would trade on days the backtest never saw.
Add new dates each year from the NYSE holiday page."""
HOLIDAYS = {
    "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05",
    "2027-09-06", "2027-11-25", "2027-12-24",
}
HALF_DAYS = {"2026-11-27", "2026-12-24", "2027-11-26"}      # indicators use the morning; no trades
LAST_YEAR = 2027


def closed(d):
    if d.year > LAST_YEAR:
        raise SystemExit(f"market_calendar.py has no holidays after {LAST_YEAR}; add them before trading")
    return d.weekday() >= 5 or d.isoformat() in HOLIDAYS or d.isoformat() in HALF_DAYS


def in_session(ts):
    day = ts.date().isoformat()
    if ts.weekday() >= 5 or day in HOLIDAYS:
        return False
    return not (day in HALF_DAYS and ts.hour >= 13)
