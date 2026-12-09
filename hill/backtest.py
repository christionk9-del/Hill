"""Event-driven daily backtest of the $500 put-credit-spread plan.

Run:  python -m hill.backtest            (baseline + sensitivity grid)
      python -m hill.backtest --trades   (also write the trade log CSV)
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field, asdict, replace
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .pricing import call_delta, call_iv, put_delta, short_spread_mid, skewed_iv

DATA = Path(__file__).resolve().parent.parent / "data"
REPORTS = Path(__file__).resolve().parent.parent / "reports"


@dataclass(frozen=True)
class Config:
    side: str = "put"                    # "put" = bull put spread, "call" = bear call spread
    regime: str | None = None             # None, "sma50", "sma200" (per ticker) or "spy200" (market)
    bear_action: str = "call"             # in a downtrend: "call" spreads or "none" (sit out)
    tickers: tuple = ("XLF", "SLV", "XLE", "XLU", "XOP", "EWZ")
    start_equity: float = 500.0
    min_price: float = 20.0
    max_price: float = 60.0
    width: float = 1.0
    strike_step: float = 1.0
    target_delta: float = 0.25
    delta_band: tuple = (0.20, 0.30)
    high_vix: float = 25.0
    high_vix_delta: float = 0.18          # move short strike out when VIX is high
    high_vix_max_positions: int = 1
    min_credit: float = 0.30              # per share, after slippage
    max_loss: float = 75.0                # dollars per trade
    max_positions: int = 2
    dte_min: int = 30
    dte_max: int = 45
    take_profit: float = 0.50             # close at 50% of credit
    late_take_profit: float = 0.25        # accept 25% under late_dte
    late_dte: int = 25
    exit_dte: int = 21
    stop_multiple: float = 2.0            # close if buyback >= 2x credit
    selloff_5d: float = -0.05             # skip entries after a 5-day drop this big
    pause_equity: float = 425.0           # stop opening trades below this
    pause_is_permanent: bool = True
    slippage: float = 0.02                # per spread per side, vs model mid
    fee_per_contract: float = 0.04        # regulatory fees (Robinhood: $0 commission)
    iv_scale: float = 1.0                 # stress the premium model
    start: str = "2016-03-01"
    end: str = "2026-12-04"


def third_friday(y: int, m: int) -> date:
    d = date(y, m, 1)
    d += timedelta(days=(4 - d.weekday()) % 7)
    return d + timedelta(days=14)


def monthly_expiries(start: date, end: date):
    out, y, m = [], start.year, start.month
    while date(y, m, 1) <= end + timedelta(days=60):
        out.append(third_friday(y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def load_market(tickers):
    vix = pd.read_csv(DATA / "VIX.csv", parse_dates=["date"]).set_index("date")["close"]
    spy = pd.read_csv(DATA / "SPY.csv", parse_dates=["date"]).set_index("date")
    spy_rv60 = np.log(spy.close).diff().rolling(60).std().median() * np.sqrt(252)
    mk = {}
    for t in tickers:
        df = pd.read_csv(DATA / f"{t}.csv", parse_dates=["date"]).set_index("date")
        ret = np.log(df.close).diff()
        k = ret.rolling(60).std().median() * np.sqrt(252) / spy_rv60
        rv20 = ret.rolling(20).std() * np.sqrt(252)
        out = pd.DataFrame(index=df.index)
        out["adj"] = df.close
        out["factor"] = df.raw_close / df.close        # adj -> raw (splits)
        out["raw"] = df.raw_close
        out["ret5"] = df.close.pct_change(5)
        out["vix"] = vix.reindex(df.index).ffill()
        out["iv_atm"] = 0.5 * (out.vix / 100 * k) + 0.5 * (rv20 * 1.10)
        mk[t] = out.dropna()
        for n in (50, 200):  # trend columns; NaN during warm-up (start regime runs after 2016-10)
            mk[t][f"bull{n}"] = (df.close > df.close.rolling(n).mean()).where(df.close.rolling(n).count() == n).reindex(mk[t].index)
        mk[t]["spy_bull200"] = (spy.close > spy.close.rolling(200).mean()).where(spy.close.rolling(200).count() == 200).reindex(mk[t].index)
    idx = sorted(set.intersection(*[set(v.index) for v in mk.values()]))
    return {t: v.reindex(idx) for t, v in mk.items()}, pd.DatetimeIndex(idx)


@dataclass
class Position:
    ticker: str
    opened: pd.Timestamp
    expiry: date
    k_short: float
    k_long: float
    credit: float          # per share, net of slippage
    entry_adj: float       # adjusted price at entry
    entry_raw: float
    max_loss: float
    vix_entry: float
    delta_entry: float
    side: str = "put"


def _raw_path_price(row, pos: Position) -> float:
    # follow real (split-adjusted) returns from the raw entry price, so a split
    # mid-trade does not look like a crash
    return pos.entry_raw * row.adj / pos.entry_adj


def _cost(c: Config) -> float:
    return 2 * c.fee_per_contract  # two legs, one side


def run(c: Config, mk=None, idx=None, keep_trades=False):
    if mk is None:
        mk, idx = load_market(c.tickers)
    days = idx[(idx >= c.start) & (idx <= c.end)]
    exps = monthly_expiries(days[0].date(), days[-1].date())
    equity = c.start_equity
    open_pos: list[Position] = []
    trades, curve = [], []
    paused = False
    for d in days:
        today = d.date()
        # ---- manage open positions (daily close) ----
        still = []
        for p in open_pos:
            row = mk[p.ticker].loc[d]
            S = _raw_path_price(row, p)
            dte = (p.expiry - today).days
            T = max(dte, 0) / 365
            mid = short_spread_mid(p.side, S, p.k_short, p.k_long, T, row.iv_atm * c.iv_scale)
            buyback = min(mid + c.slippage, abs(p.k_short - p.k_long))
            reason = None
            target = c.take_profit if dte > c.late_dte else min(c.take_profit, c.late_take_profit)
            if buyback <= p.credit * (1 - target):
                reason = "profit"
            elif buyback >= p.credit * c.stop_multiple:
                reason = "stop"
            elif dte <= c.exit_dte:
                reason = "time"
            if reason:
                pnl = (p.credit - buyback) * 100 - 2 * _cost(c)
                equity += pnl
                if keep_trades:
                    trades.append(dict(asdict(p), closed=d, exit=reason, buyback=round(buyback, 3),
                                       pnl=round(pnl, 2), days_held=(today - p.opened.date()).days,
                                       move=round(S / p.entry_raw - 1, 4)))
                else:
                    trades.append(dict(pnl=pnl, exit=reason))
            else:
                still.append(p)
        open_pos = still
        mtm = 0.0  # mark-to-market for the curve
        for p in open_pos:
            row = mk[p.ticker].loc[d]
            S = _raw_path_price(row, p)
            mid = short_spread_mid(p.side, S, p.k_short, p.k_long, (p.expiry - today).days / 365, row.iv_atm * c.iv_scale)
            mtm += (p.credit - mid) * 100
        curve.append((d, equity, equity + mtm))
        if equity < c.pause_equity:
            paused = True
        elif not c.pause_is_permanent:
            paused = False
        if paused:
            continue
        # ---- entries: at most one per day ----
        vix = mk[c.tickers[0]].loc[d].vix
        high = vix > c.high_vix
        cap = min(c.max_positions, c.high_vix_max_positions) if high else c.max_positions
        if len(open_pos) >= cap:
            continue
        exp = next((e for e in exps if c.dte_min <= (e - today).days <= c.dte_max), None)
        if exp is None:
            continue
        T = (exp - today).days / 365
        tgt = c.high_vix_delta if high else c.target_delta
        lo, hi = (c.high_vix_delta - 0.04, c.high_vix_delta + 0.04) if high else c.delta_band
        held = {p.ticker for p in open_pos}
        best = None
        for t in c.tickers:
            if t in held:
                continue
            row = mk[t].loc[d]
            S = row.raw
            if c.regime is None:
                side = c.side
            else:
                bull = row[{"sma50": "bull50", "sma200": "bull200", "spy200": "spy_bull200"}[c.regime]]
                if pd.isna(bull):
                    continue
                side = "put" if bull else c.bear_action
                if side == "none":
                    continue
            chase = row.ret5 <= c.selloff_5d if side == "put" else row.ret5 >= -c.selloff_5d
            if not (c.min_price <= S <= c.max_price) or chase:
                continue
            iv = row.iv_atm * c.iv_scale
            if side == "put":
                ks = np.arange(np.floor(S * 0.70), np.floor(S) + c.strike_step, c.strike_step)
                dfun = lambda k: -put_delta(S, k, T, skewed_iv(iv, S, k))
            else:
                ks = np.arange(np.ceil(S), np.ceil(S * 1.30) + c.strike_step, c.strike_step)
                dfun = lambda k: call_delta(S, k, T, call_iv(iv, S, k))
            cand = [(abs(dfun(k) - tgt), k) for k in ks]
            dist, k_s = min(cand)
            dlt = dfun(k_s)
            if not (lo <= dlt <= hi):
                continue
            k_l = k_s - c.width if side == "put" else k_s + c.width
            credit = short_spread_mid(side, S, k_s, k_l, T, iv) - c.slippage
            ml = (c.width - credit) * 100 + 2 * _cost(c)
            if credit < c.min_credit or ml > c.max_loss:
                continue
            score = credit / c.width
            if best is None or score > best[0]:
                best = (score, Position(t, d, exp, k_s, k_l, credit, row.adj, S, ml, vix, dlt, side))
        if best and best[1].max_loss + sum(p.max_loss for p in open_pos) <= equity:
            open_pos.append(best[1])
    return trades, pd.DataFrame(curve, columns=["date", "realized", "marked"]).set_index("date")


def summarize(trades, curve, c: Config) -> dict:
    pnl = np.array([t["pnl"] for t in trades]) if trades else np.array([0.0])
    years = (curve.index[-1] - curve.index[0]).days / 365.25
    weeks = years * 52.18
    eq = curve.marked
    dd = (eq / eq.cummax() - 1).min()
    final = curve.realized.iloc[-1]
    wins = pnl[pnl > 0]
    losses = pnl[pnl <= 0]
    yearly = curve.realized.resample("YE").last().diff()
    yearly.iloc[0] = curve.realized.resample("YE").last().iloc[0] - c.start_equity
    exits = pd.Series([t["exit"] for t in trades]).value_counts().to_dict() if trades else {}
    paused_on = None
    below = curve.index[curve.realized < c.pause_equity]
    if len(below):
        paused_on = str(below[0].date())
    return {
        "trades": len(trades),
        "win_rate": round(float((pnl > 0).mean()), 3),
        "avg_win": round(float(wins.mean()), 2) if len(wins) else 0,
        "avg_loss": round(float(losses.mean()), 2) if len(losses) else 0,
        "worst_trade": round(float(pnl.min()), 2),
        "net_pnl": round(float(final - c.start_equity), 2),
        "final_equity": round(float(final), 2),
        "net_per_week": round(float((final - c.start_equity) / weeks), 2),
        "cagr": round(float((max(final, 1) / c.start_equity) ** (1 / years) - 1), 4),
        "max_drawdown": round(float(dd), 3),
        "trades_per_month": round(len(trades) / (years * 12), 2),
        "exits": exits,
        "paused_on": paused_on,
        "yearly_pnl": {str(k.year): round(float(v), 2) for k, v in yearly.items()},
    }


NOPAUSE = {"pause_is_permanent": False, "pause_equity": 0.0}
# "repaired": the written rules cannot coexist (a 25-delta $1-wide spread pays
# ~$0.15-0.20, not $0.30), so drop the credit floor and allow $90 max loss.
REPAIRED = {"min_credit": 0.10, "max_loss": 90.0}
SCENARIOS = {
    "A. plan as written": {},
    "B. repaired 25-delta (pause at $425)": {**REPAIRED},
    "C. repaired, no pause": {**REPAIRED, **NOPAUSE},
    "D. C + $0.01 slippage": {**REPAIRED, **NOPAUSE, "slippage": 0.01},
    "E. C + perfect mid fills": {**REPAIRED, **NOPAUSE, "slippage": 0.0},
    "F. E + premium 15% richer": {**REPAIRED, **NOPAUSE, "slippage": 0.0, "iv_scale": 1.15},
    "G. E + premium 30% richer": {**REPAIRED, **NOPAUSE, "slippage": 0.0, "iv_scale": 1.30},
    "H. D + premium 30% richer": {**REPAIRED, **NOPAUSE, "slippage": 0.01, "iv_scale": 1.30},
    "I. 16-delta, no pause": {**REPAIRED, **NOPAUSE, "target_delta": 0.16, "delta_band": (0.12, 0.20), "high_vix_delta": 0.12},
    "J. near-ATM 45-delta, credit>=0.30, no pause": {**NOPAUSE, "target_delta": 0.45, "delta_band": (0.40, 0.50), "high_vix_delta": 0.38, "max_loss": 75.0},
    "K. XLF only, $0.01 slip, no pause": {**REPAIRED, **NOPAUSE, "slippage": 0.01, "tickers": ("XLF",)},
    "L. no 2x stop, no pause": {**REPAIRED, **NOPAUSE, "stop_multiple": 99.0},
    # ---- call credit spreads (bear call spreads), same rules mirrored ----
    "CA. calls: plan as written": {"side": "call"},
    "CB. calls: repaired 25-delta (pause at $425)": {"side": "call", **REPAIRED},
    "CC. calls: repaired, no pause": {"side": "call", **REPAIRED, **NOPAUSE},
    "CD. calls: CC + $0.01 slippage": {"side": "call", **REPAIRED, **NOPAUSE, "slippage": 0.01},
    "CE. calls: CC + perfect mid fills": {"side": "call", **REPAIRED, **NOPAUSE, "slippage": 0.0},
    "CF. calls: CE + premium 15% richer": {"side": "call", **REPAIRED, **NOPAUSE, "slippage": 0.0, "iv_scale": 1.15},
    "CI. calls: 16-delta, no pause": {"side": "call", **REPAIRED, **NOPAUSE, "target_delta": 0.16, "delta_band": (0.12, 0.20), "high_vix_delta": 0.12},
    "CK. calls: XLF only, $0.01 slip, no pause": {"side": "call", **REPAIRED, **NOPAUSE, "slippage": 0.01, "tickers": ("XLF",)},
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", action="store_true")
    a = ap.parse_args()
    REPORTS.mkdir(exist_ok=True)
    base = Config()
    mk, idx = load_market(base.tickers)
    results = {}
    for name, ov in SCENARIOS.items():
        c = replace(base, **ov)
        m, i = (mk, idx) if c.tickers == base.tickers else load_market(c.tickers)
        tr, cv = run(c, m, i, keep_trades=a.trades)
        results[name] = summarize(tr, cv, c)
        if name.startswith("C."):
            cv.to_csv(REPORTS / "equity_curve.csv")
            if a.trades:
                pd.DataFrame(tr).to_csv(REPORTS / "trades.csv", index=False)
        r = results[name]
        print(f"{name:46s} n={r['trades']:4d} win={r['win_rate']:.0%} net=${r['net_pnl']:8.2f} "
              f"$/wk={r['net_per_week']:6.2f} maxDD={r['max_drawdown']:.0%} paused={r['paused_on']}")
    (REPORTS / "results.json").write_text(json.dumps(results, indent=2, default=str))


if __name__ == "__main__":
    main()


def yearly_fresh_start(overrides: dict, label: str):
    """Fresh $500 each Jan 1, trade 12 months: removes path-dependence."""
    c0 = replace(Config(), **overrides)
    mk, idx = load_market(c0.tickers)
    out = {}
    for y in range(2016, 2027):
        c = replace(c0, start=f"{y}-01-01" if y > 2016 else c0.start, end=f"{y}-12-31")
        tr, cv = run(c, mk, idx)
        out[y] = (len(tr), round(cv.realized.iloc[-1] - c.start_equity, 2))
    print(label, out)
    return out
