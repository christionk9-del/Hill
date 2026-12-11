"""Donchian 20/10 breakout rules. Pure functions: no I/O, no clock, no broker.

Definitions (signal day = the bar whose close is being judged):
  prior_high  = highest high of the `entry_lookback` sessions BEFORE the signal day
  prior_low   = lowest low of the `exit_lookback` sessions BEFORE the signal day
  entry       = close > prior_high and not held
  exit        = held and close < prior_low
  score       = (close - prior_high) / ATR, ATR = Wilder ATR(atr_period) as of the signal day
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

BAR_COLUMNS = ("open", "high", "low", "close")


def wilder_atr(df: pd.DataFrame, period: int) -> pd.Series:
    """Wilder's average true range.

    TR_t = max(high - low, |high - prev_close|, |low - prev_close|) (first bar: high - low).
    The first ATR value (at index period-1) is the simple mean of the first `period` TRs;
    after that ATR_t = (ATR_{t-1} * (period - 1) + TR_t) / period.
    """
    high, low, close = df["high"].to_numpy(float), df["low"].to_numpy(float), df["close"].to_numpy(float)
    n = len(df)
    tr = np.empty(n)
    if n:
        tr[0] = high[0] - low[0]
    if n > 1:
        prev = close[:-1]
        tr[1:] = np.maximum.reduce([high[1:] - low[1:], np.abs(high[1:] - prev), np.abs(low[1:] - prev)])
    atr = np.full(n, np.nan)
    if n >= period:
        atr[period - 1] = tr[:period].mean()
        for i in range(period, n):
            atr[i] = (atr[i - 1] * (period - 1) + tr[i]) / period
    return pd.Series(atr, index=df.index, name="atr")


def add_indicators(df: pd.DataFrame, entry_lookback: int = 20, exit_lookback: int = 10,
                   atr_period: int = 20) -> pd.DataFrame:
    """Return a copy of daily bars (index = session date, sorted) with indicator columns.

    shift(1) is what excludes the signal day from both channels.
    """
    out = df.sort_index().copy()
    out["prior_high"] = out["high"].rolling(entry_lookback, min_periods=entry_lookback).max().shift(1)
    out["prior_low"] = out["low"].rolling(exit_lookback, min_periods=exit_lookback).min().shift(1)
    out["atr"] = wilder_atr(out, atr_period)
    return out


@dataclass(frozen=True)
class SymbolState:
    symbol: str
    date: date | None
    close: float
    prior_high: float
    prior_low: float
    atr: float
    held: bool
    entry: bool
    exit: bool
    score: float  # (close - prior_high) / atr; NaN when not computable

    @property
    def pct_from_high(self) -> float:
        """Close relative to the prior 20-day high: -0.004 means 0.4% below it."""
        return self.close / self.prior_high - 1.0 if self.prior_high else float("nan")

    @property
    def trend(self) -> str:
        if self.exit:
            return "EXIT"
        if self.entry:
            return "BREAKOUT"
        if self.held:
            return "LONG"
        return "FLAT"


@dataclass
class Signals:
    date: date | None
    exits: list[str] = field(default_factory=list)
    entries: list[str] = field(default_factory=list)   # ranked, best first
    states: dict[str, SymbolState] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)   # no usable bar on the signal day

    def near_high(self, within: float = 0.01) -> list[str]:
        """Not-held, not-breaking-out funds whose close is within `within` of the prior high."""
        out = []
        for s in self.states.values():
            if s.held or s.entry or np.isnan(s.prior_high):
                continue
            if s.close >= s.prior_high * (1 - within):
                out.append(s.symbol)
        return sorted(out, key=lambda x: -self.states[x].pct_from_high)


def state_for(symbol: str, ind: pd.DataFrame, asof, held: bool) -> SymbolState | None:
    """State of one symbol on the signal day `asof` (must be a row of `ind`)."""
    if asof not in ind.index:
        return None
    row = ind.loc[asof]
    close, ph, pl, atr = float(row["close"]), float(row["prior_high"]), float(row["prior_low"]), float(row["atr"])
    if np.isnan(ph) or np.isnan(pl):
        return None
    entry = (not held) and close > ph
    exit_ = held and close < pl
    score = (close - ph) / atr if atr and not np.isnan(atr) and atr > 0 else float("nan")
    return SymbolState(symbol, asof, close, ph, pl, atr, held, entry, exit_, score)


def rank_entries(states: list[SymbolState]) -> list[str]:
    """Largest (close - prior_high) / ATR first; ties broken by symbol for determinism."""
    cands = [s for s in states if s.entry]
    cands.sort(key=lambda s: (-(s.score if not np.isnan(s.score) else -np.inf), s.symbol))
    return [s.symbol for s in cands]


def evaluate(indicators: dict[str, pd.DataFrame], held: set[str], asof) -> Signals:
    """Evaluate every symbol on the signal day. Exits are listed separately from entries;
    the caller processes exits before entries."""
    sig = Signals(date=asof)
    for sym, ind in indicators.items():
        st = state_for(sym, ind, asof, sym in held)
        if st is None:
            sig.missing.append(sym)
            continue
        sig.states[sym] = st
    sig.exits = sorted(s.symbol for s in sig.states.values() if s.exit)
    sig.entries = rank_entries(list(sig.states.values()))
    return sig


def select_entries(ranked: list[str], held_after_exits: int, max_positions: int) -> list[str]:
    """Take ranked entries while there are free slots."""
    free = max(0, max_positions - held_after_exits)
    return ranked[:free]


def opposite(symbol: str, pairs: dict[str, str]) -> str | None:
    """The other side of an inverse pair, in either direction."""
    if symbol in pairs:
        return pairs[symbol]
    for inv, bull in pairs.items():
        if bull == symbol:
            return inv
    return None


def filter_pairs(ranked: list[str], held_after_exits: set[str], pairs: dict[str, str]) -> tuple[list[str], list[str]]:
    """Drop entries whose opposite fund is held (and not exiting), or already chosen higher in the ranking.
    Returns (kept, reasons)."""
    kept, reasons, taken = [], [], set(held_after_exits)
    for s in ranked:
        o = opposite(s, pairs)
        if o and o in taken:
            reasons.append(f"{s}: breakout but its opposite fund {o} is held or chosen; not buying both sides")
            continue
        kept.append(s)
        taken.add(s)
    return kept, reasons
