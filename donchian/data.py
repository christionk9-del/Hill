"""Daily bars: fetch from the Webull Market Data API and cache to CSV (data/bars/<SYMBOL>.csv).

Webull facts used here (Market Data API FAQ / List Stock Historical Bars):
  * daily bars are forward-adjusted (split-adjusted); `time` is the trading date of the bar
  * default session is RTH (regular trading hours) only
  * up to 20 symbols and 1,200 bars per request; daily bars go back at most 1,825 days
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

import pandas as pd

log = logging.getLogger(__name__)

COLUMNS = ["open", "high", "low", "close", "volume"]
MAX_SYMBOLS_PER_REQUEST = 20
MAX_BARS_PER_REQUEST = 1200
MAX_DAILY_LOOKBACK_DAYS = 1825


class BarSource(Protocol):
    def get_daily_bars(self, symbols: list[str], count: int, end_time_ms: int | None = None) -> dict[str, pd.DataFrame]:
        ...


def bars_from_api_result(payload: dict) -> dict[str, pd.DataFrame]:
    """Parse the /market-data/stocks/bars/list response into {symbol: DataFrame indexed by date}."""
    out: dict[str, pd.DataFrame] = {}
    for item in payload.get("result", []) if isinstance(payload, dict) else payload:
        sym = item.get("symbol")
        rows = item.get("result") or []
        if not sym:
            continue
        recs = []
        for r in rows:
            d = str(r["time"])[:10]  # trading date of the bar
            recs.append({"date": d, **{c: float(r[c]) for c in COLUMNS if r.get(c) not in (None, "")}})
        df = pd.DataFrame.from_records(recs, columns=["date"] + COLUMNS)
        if not df.empty:
            df["date"] = pd.to_datetime(df["date"]).dt.date
            df = df.drop_duplicates("date", keep="last").set_index("date").sort_index()
        out[sym] = df
    return out


def cache_path(data_dir: Path, symbol: str) -> Path:
    return Path(data_dir) / f"{symbol.upper()}.csv"


def load_cached(data_dir: Path, symbols) -> dict[str, pd.DataFrame]:
    out = {}
    for s in symbols:
        p = cache_path(data_dir, s)
        if not p.exists():
            continue
        df = pd.read_csv(p, parse_dates=["date"])
        df["date"] = df["date"].dt.date
        out[s] = df.set_index("date").sort_index()[COLUMNS]
    return out


def save_cached(data_dir: Path, symbol: str, df: pd.DataFrame) -> None:
    p = cache_path(data_dir, symbol)
    p.parent.mkdir(parents=True, exist_ok=True)
    df.sort_index().reset_index().rename(columns={"index": "date"}).to_csv(p, index=False, float_format="%.6f")


def drop_after(df: pd.DataFrame, last_day: date) -> pd.DataFrame:
    """Keep bars up to and including `last_day` (drops today's still-forming bar)."""
    return df[df.index <= last_day]


def _ms(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, 23, 59, tzinfo=timezone.utc).timestamp() * 1000)


def fetch_history(source: BarSource, symbols: list[str], start: date, end: date) -> dict[str, pd.DataFrame]:
    """Fetch daily bars from `start` to `end`, paging backwards 1,200 bars at a time."""
    earliest_allowed = end - timedelta(days=MAX_DAILY_LOOKBACK_DAYS - 5)
    if start < earliest_allowed:
        log.warning("Webull keeps 5 years of daily bars; starting at %s instead of %s", earliest_allowed, start)
        start = earliest_allowed
    out: dict[str, pd.DataFrame] = {s: pd.DataFrame(columns=COLUMNS) for s in symbols}
    for i in range(0, len(symbols), MAX_SYMBOLS_PER_REQUEST):
        batch = symbols[i:i + MAX_SYMBOLS_PER_REQUEST]
        cursor = end
        while cursor >= start:
            got = source.get_daily_bars(batch, MAX_BARS_PER_REQUEST, end_time_ms=_ms(cursor))
            oldest = None
            for s in batch:
                df = got.get(s)
                if df is None or df.empty:
                    continue
                df = df[(df.index >= start) & (df.index <= end)]
                out[s] = pd.concat([out[s], df]) if not out[s].empty else df
                o = df.index.min() if not df.empty else None
                if o is not None:
                    oldest = o if oldest is None else min(oldest, o)
            if oldest is None or oldest <= start:
                break
            nxt = oldest - timedelta(days=1)
            if nxt >= cursor:
                break
            cursor = nxt
    for s in symbols:
        df = out[s]
        if not df.empty:
            out[s] = df[~df.index.duplicated(keep="last")].sort_index()
    return out


def update_cache(source: BarSource, data_dir: Path, symbols: list[str], start: date, end: date) -> dict[str, pd.DataFrame]:
    """Refresh the CSV cache. Because bars are forward-adjusted, a split or adjustment changes
    old prices: if recent bars disagree with the cache by more than 0.5%, the symbol is
    re-downloaded in full."""
    cached = load_cached(data_dir, symbols)
    need_full = [s for s in symbols if s not in cached or cached[s].empty or cached[s].index.min() > start]
    incremental = [s for s in symbols if s not in need_full]
    result: dict[str, pd.DataFrame] = {}
    if incremental:
        recent = {}
        for i in range(0, len(incremental), MAX_SYMBOLS_PER_REQUEST):
            batch = incremental[i:i + MAX_SYMBOLS_PER_REQUEST]
            recent.update(source.get_daily_bars(batch, 60, end_time_ms=_ms(end)))
        for s in incremental:
            new = recent.get(s, pd.DataFrame(columns=COLUMNS))
            old = cached[s]
            overlap = old.index.intersection(new.index)
            if len(overlap):
                diff = (old.loc[overlap, "close"] / new.loc[overlap, "close"] - 1).abs().max()
                if diff > 0.005:
                    log.warning("%s: cached prices differ from fresh data by %.2f%% (split/adjustment?); re-downloading",
                                s, diff * 100)
                    need_full.append(s)
                    continue
            gap_start = old.index.max()
            if len(new) and new.index.min() > gap_start:
                log.warning("%s: gap between cache and fresh data; re-downloading", s)
                need_full.append(s)
                continue
            merged = pd.concat([old[~old.index.isin(new.index)], new]).sort_index()
            result[s] = merged
    if need_full:
        full = fetch_history(source, need_full, start, end)
        result.update(full)
    for s, df in result.items():
        if df is not None and not df.empty:
            save_cached(data_dir, s, df[COLUMNS])
    return {s: result.get(s, cached.get(s)) for s in symbols}


def check_fresh(bars: dict[str, pd.DataFrame], expected_last: date) -> list[str]:
    """Symbols whose latest bar is not `expected_last`."""
    return [s for s, df in bars.items() if df is None or df.empty or df.index.max() != expected_last]
