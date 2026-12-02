"""UT Bot Alerts (ATR trailing stop, stop-and-reverse) on 2-minute Nasdaq-100 bars, 1 MNQ.

Rules follow the public "UT Bot Alerts" TradingView indicator (key value a, ATR period c):
  trail = ATR trailing stop of the close with distance a * ATR(c)
  buy when close crosses above the trail, sell when it crosses below; always in the market.
Trading here: regular hours only (the data is the cash index), orders fill at the next bar's
open, flat at the close of the 15:58 bar, each day starts fresh (sampled days are not
consecutive), costs 1.12 points per round trip ($0.62 commission a side + 1 tick slippage a side).

Data: real 1-minute NDX bars for the days available (a 53-day sample from Jan 2025 to Mar 2026,
plus every Robinhood minute file saved in this session). Apr-Oct 2026 minute data does not exist
in the source, so those months are not covered.

    python ut_bot_lab.py [tool-results dir]
"""
import glob
import json
import sys

import numpy as np
import pandas as pd

NY, PT_USD, COST = "America/New_York", 2.0, 1.12
NDX_ID = "50c298f7-27a8-44a1-b049-ec153cf2892f"


def load(extra_dir=None):
    m = pd.read_csv("data/ndx_1min_sample.csv.gz")
    m["ts"] = pd.to_datetime(m.ts, utc=True)
    m = m.rename(columns=dict(o="open", h="high", l="low", c="close"))
    frames = [m[["ts", "open", "high", "low", "close"]]]
    for f in glob.glob(f"{extra_dir}/mcp-Robinhood-get_index_historicals-*.txt") if extra_dir else []:
        try:
            j = json.load(open(f))
        except Exception:
            continue
        for r in j.get("data", {}).get("results", []):
            if r.get("instrument_id") != NDX_ID or r.get("interval") != "minute":
                continue
            rows = [(b["begins_at"], float(b["open_value"]), float(b["high_value"]), float(b["low_value"]), float(b["close_value"]))
                    for b in r["bars"] if not b.get("interpolated")]
            if rows:
                d = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"])
                d["ts"] = pd.to_datetime(d.ts, utc=True)
                frames.append(d)
    d = pd.concat(frames).drop_duplicates("ts").sort_values("ts")
    d["ts"] = d.ts.dt.tz_convert(NY)
    d = d.set_index("ts")
    mins = d.index.hour * 60 + d.index.minute
    d = d[(mins >= 570) & (mins < 960)]
    n = d.groupby(d.index.date).size()
    full = n[n >= 380].index
    return d[np.isin(d.index.date, full)]


def two_min(day):
    g = day.resample("2min", label="left", closed="left")
    return pd.DataFrame(dict(open=g.open.first(), high=g.high.max(), low=g.low.min(), close=g.close.last())).dropna()


def ut_day(b, a=1.0, c=10, heikin=False):
    """Return (net points, trades) for one day of 2-minute bars."""
    o, h, l, cl = (b[k].to_numpy() for k in ("open", "high", "low", "close"))
    src = cl
    if heikin:
        src = (o + h + l + cl) / 4
    n = len(cl)
    pc = np.r_[cl[0], cl[:-1]]
    tr = np.maximum.reduce([h - l, np.abs(h - pc), np.abs(l - pc)])
    tr[0] = h[0] - l[0]
    atr = np.full(n, np.nan)
    if n > c:
        atr[c - 1] = tr[:c].mean()
        for i in range(c, n):
            atr[i] = (atr[i - 1] * (c - 1) + tr[i]) / c
    stop = np.full(n, np.nan)
    pos, entry, pnl, trades = 0, 0.0, 0.0, 0
    for i in range(n):
        if np.isnan(atr[i]):
            continue
        loss = a * atr[i]
        ps = stop[i - 1] if i > 0 and not np.isnan(stop[i - 1]) else 0.0
        if src[i] > ps and src[i - 1] > ps:
            stop[i] = max(ps, src[i] - loss)
        elif src[i] < ps and src[i - 1] < ps:
            stop[i] = min(ps, src[i] + loss)
        else:
            stop[i] = src[i] - loss if src[i] > ps else src[i] + loss
        if i == 0 or np.isnan(stop[i - 1]):
            continue
        buy = src[i] > stop[i] and src[i - 1] <= stop[i - 1]
        sell = src[i] < stop[i] and src[i - 1] >= stop[i - 1]
        if i + 1 >= n:
            break
        px = o[i + 1]
        if buy and pos <= 0:
            if pos < 0:
                pnl += entry - px - COST
                trades += 1
            pos, entry = 1, px
        elif sell and pos >= 0:
            if pos > 0:
                pnl += px - entry - COST
                trades += 1
            pos, entry = -1, px
    if pos:
        pnl += (cl[-1] - entry) * pos - COST
        trades += 1
    return pnl, trades


def stats(days, name):
    s = days.pnl * PT_USD
    eq = s.cumsum()
    dd = (eq.cummax() - eq).max()
    gw, gl = s[s > 0].sum(), -s[s < 0].sum()
    return dict(strategy=name, days=len(s), net=round(s.sum()), per_day=round(s.mean(), 1), per_year_est=round(s.mean() * 252),
                win_days=f"{(s > 0).mean():.0%}", pf=round(gw / gl, 2) if gl else np.inf, worst_day=round(s.min()), best_day=round(s.max()),
                max_dd=round(dd), trades_day=round(days.trades.mean(), 1), t=round(s.mean() / s.std() * np.sqrt(len(s)), 2))


def main():
    d = load(sys.argv[1] if len(sys.argv) > 1 else None)
    days = sorted(set(d.index.date))
    bars = {day: two_min(d[d.index.date == day]) for day in days}
    ref = pd.read_csv("live/intrabar_sample.csv", parse_dates=["date"]).set_index("date")["pes"]
    rows, per = [], {}
    for a in (1.0, 2.0, 3.0):
        for c in (10,):
            for hk in (False, True):
                name = f"UT a={a:g} c={c}{' HA' if hk else ''}"
                r = pd.DataFrame([dict(date=day, **dict(zip(("pnl", "trades"), ut_day(bars[day], a, c, hk)))) for day in days]).set_index("date")
                per[name] = r
                rows.append(stats(r, name))
                for yr, part in r.groupby(pd.to_datetime(r.index).year):
                    rows.append(stats(part, f"  {name} {yr}"))
    pd.set_option("display.width", 200)
    print(f"{len(days)} full days of real minute data: {days[0]} to {days[-1]}")
    print(pd.DataFrame(rows).to_string(index=False))
    j = per["UT a=1 c=10"].copy()
    j.index = pd.to_datetime(j.index)
    j = j.join(ref.rename("donchian"), how="inner")
    if len(j):
        print(f"\nSame {len(j)} sampled days: UT a=1 ${j.pnl.sum() * PT_USD:,.0f} vs Donchian variant (minute-resolved) ${j.donchian.sum():,.0f}; "
              f"daily correlation {np.corrcoef(j.pnl, j.donchian)[0, 1]:.2f}")
    out = pd.concat({k: v.pnl * PT_USD for k, v in per.items()}, axis=1)
    out.to_csv("ut_bot_daily.csv")


if __name__ == "__main__":
    main()
