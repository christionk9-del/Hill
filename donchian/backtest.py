"""Daily backtest of the Donchian 20/10 rules with next-open execution.

Timeline for each session d:
  1. at d's open: fill yesterday's exits (sell at open * (1 - slippage)), then entries (open * (1 + slippage))
  2. at d's close: mark to market
  3. after d's close: compute signals, size entries with the same `size_entries` the live bot uses

Cash from sales is available for next-day buys by default (settlement_lag=0); with
settlement_lag=1 it only becomes available one session later, like settled cash in the live bot.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from .config import Settings
from .portfolio import size_entries
from .strategy import add_indicators, evaluate, filter_pairs, select_entries


@dataclass
class Trade:
    symbol: str
    entry_date: date
    entry_price: float
    qty: float
    cost: float
    exit_date: date | None = None
    exit_price: float | None = None
    proceeds: float | None = None

    @property
    def pnl(self) -> float:
        return (self.proceeds or 0.0) - self.cost

    @property
    def closed(self) -> bool:
        return self.exit_date is not None


@dataclass
class BacktestResult:
    equity: pd.Series
    trades: list[Trade]
    initial: float
    skipped: list[str] = field(default_factory=list)

    @property
    def closed_trades(self) -> list[Trade]:
        return [t for t in self.trades if t.closed]

    @property
    def ending_value(self) -> float:
        return float(self.equity.iloc[-1])

    @property
    def cagr(self) -> float:
        days = (self.equity.index[-1] - self.equity.index[0]).days
        if days <= 0:
            return 0.0
        return (self.ending_value / self.initial) ** (365.25 / days) - 1

    @staticmethod
    def _max_dd(eq: pd.Series) -> float:
        peak = eq.cummax()
        return float((eq / peak - 1).min()) if len(eq) else 0.0

    @property
    def max_drawdown(self) -> float:
        return self._max_dd(self.equity)

    @property
    def win_rate(self) -> float:
        c = self.closed_trades
        return sum(t.pnl > 0 for t in c) / len(c) if c else float("nan")

    def per_year(self) -> pd.DataFrame:
        rows = []
        eq = self.equity
        years = sorted({d.year for d in eq.index})
        prev_end = self.initial
        for y in years:
            e = eq[[d.year == y for d in eq.index]]
            closed = [t for t in self.closed_trades if t.exit_date.year == y]
            rows.append({
                "year": y, "start": prev_end, "end": float(e.iloc[-1]),
                "return_pct": (float(e.iloc[-1]) / prev_end - 1) * 100,
                "max_dd_pct": self._max_dd(pd.concat([pd.Series([prev_end]), e.reset_index(drop=True)])) * 100,
                "trades_closed": len(closed),
                "win_rate_pct": (sum(t.pnl > 0 for t in closed) / len(closed) * 100) if closed else float("nan"),
            })
            prev_end = float(e.iloc[-1])
        return pd.DataFrame(rows).set_index("year")

    def report(self) -> str:
        c = self.closed_trades
        lines = [
            f"Period          {self.equity.index[0]} -> {self.equity.index[-1]}",
            f"Start value     ${self.initial:,.2f}",
            f"Ending value    ${self.ending_value:,.2f}",
            f"CAGR            {self.cagr * 100:.2f}%",
            f"Max drawdown    {self.max_drawdown * 100:.2f}%",
            f"Trades          {len(self.trades)} entries, {len(c)} closed, {len(self.trades) - len(c)} still open",
            f"Win rate        {self.win_rate * 100:.1f}% of closed trades" if c else "Win rate        n/a",
            f"Avg win / loss  ${np.mean([t.pnl for t in c if t.pnl > 0] or [0]):.2f} / "
            f"${np.mean([t.pnl for t in c if t.pnl <= 0] or [0]):.2f}",
            "",
            self.per_year().to_string(float_format=lambda x: f"{x:,.2f}"),
        ]
        return "\n".join(lines)


def run_backtest(bars: dict[str, pd.DataFrame], cfg: Settings, start: date, end: date | None = None,
                 initial: float | None = None, slippage: float | None = None,
                 settlement_lag: int = 0) -> BacktestResult:
    initial = cfg.backtest_initial_cash if initial is None else initial
    slip = cfg.backtest_slippage if slippage is None else slippage
    ind = {s: add_indicators(df, cfg.entry_lookback, cfg.exit_lookback, cfg.atr_period)
           for s, df in bars.items() if df is not None and not df.empty}
    all_days = sorted({d for df in ind.values() for d in df.index if d >= start and (end is None or d <= end)})
    if not all_days:
        raise ValueError("no bars in the backtest period")

    cash = initial
    unsettled: list[tuple[int, float]] = []    # (day index when it settles, amount)
    pos: dict[str, Trade] = {}
    trades: list[Trade] = []
    last_close: dict[str, float] = {}
    pending_exits: list[str] = []
    pending_entries: list[tuple[str, float]] = []
    equity = {}
    skipped: list[str] = []

    for i, d in enumerate(all_days):
        # settle cash
        cash += sum(a for k, a in unsettled if k <= i)
        unsettled = [(k, a) for k, a in unsettled if k > i]

        # 1) next-open execution: exits first
        for sym in pending_exits:
            df = ind[sym]
            if d not in df.index or sym not in pos:
                continue  # no bar today: the exit waits for the next one
            px = float(df.at[d, "open"]) * (1 - slip)
            t = pos.pop(sym)
            t.exit_date, t.exit_price, t.proceeds = d, px, t.qty * px
            if settlement_lag:
                unsettled.append((i + settlement_lag, t.proceeds))
            else:
                cash += t.proceeds
        pending_exits = [s for s in pending_exits if s in pos]
        for sym, dollars in pending_entries:
            df = ind[sym]
            if d not in df.index or sym in pos:
                continue
            spend = min(dollars, cash)
            if spend < cfg.min_order_usd:
                skipped.append(f"{d} {sym}: only ${spend:.2f} cash at the open")
                continue
            px = float(df.at[d, "open"]) * (1 + slip)
            t = Trade(sym, d, px, spend / px, spend)
            pos[sym] = t
            trades.append(t)
            cash -= spend
        pending_entries = []

        # 2) mark to market at the close
        for sym, df in ind.items():
            if d in df.index:
                last_close[sym] = float(df.at[d, "close"])
        mv = {s: t.qty * last_close.get(s, t.entry_price) for s, t in pos.items()}
        eq = cash + sum(a for _, a in unsettled) + sum(mv.values())
        equity[d] = eq

        # 3) signals after the close, orders for the next open
        if i == len(all_days) - 1:
            break
        sig = evaluate({s: df for s, df in ind.items() if d in df.index}, set(pos), d)
        exits = [s for s in sig.exits if s in pos]
        pending_exits = exits + [s for s in pending_exits if s not in exits]
        held_after = len(pos) - len(exits)
        ranked, _ = filter_pairs([s for s in sig.entries if s not in pos], set(pos) - set(exits),
                                 {k: v for k, v in cfg.pairs.items() if k in ind and v in ind})
        selected = select_entries(ranked, held_after, cfg.max_positions)
        # cash expected to be usable at the next open
        exit_cash = sum(mv[s] * (1 - slip) for s in exits) if settlement_lag == 0 else 0.0
        avail = cash + exit_cash + sum(a for k, a in unsettled if k <= i + 1)
        invested = sum(v for s, v in mv.items() if s not in exits)
        sized, why = size_entries(selected, eq, avail, invested, cfg)
        skipped.extend(f"{d} {w}" for w in why)
        pending_entries = sized

    return BacktestResult(pd.Series(equity), trades, initial, skipped)
