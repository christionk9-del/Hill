"""Classic Turtle trading rules on BTC-USD daily bars.

System 1: enter on 20-day breakout, exit on 10-day opposite breakout.
System 2: enter on 55-day breakout, exit on 20-day opposite breakout.
N = 20-day Wilder ATR. Unit = risk% of equity / N. Stop = 2N from last entry.
Add a unit every 0.5N in favour, up to 4 units. Optional cap on total notional
(max_lev=1.0 means no leverage). Fills at the breakout/stop level, or the open
if price gapped through it. Fee is charged per side on notional.
(The System 1 "skip after a winning trade" filter is not used.)
"""
import sys
import pandas as pd

def prep(df):
    df = df.copy()
    tr = pd.concat([df.high - df.low, (df.high - df.close.shift()).abs(),
                    (df.low - df.close.shift()).abs()], axis=1).max(axis=1)
    df["N"] = tr.ewm(alpha=1/20, adjust=False).mean().shift(1)  # known at open
    for n in (10, 20, 55):
        df[f"hi{n}"] = df.high.rolling(n).max().shift(1)
        df[f"lo{n}"] = df.low.rolling(n).min().shift(1)
    return df

def run(df, start, end=None, system=1, shorts=True, fee=0.001, risk=0.01,
        max_units=4, max_lev=None, capital=10_000, conservative=False):
    ent, ext = (20, 10) if system == 1 else (55, 20)
    d = df[(df.index >= start) & ((df.index < end) if end else True)]
    cash, side, units, stop, last_add = capital, 0, [], None, None
    trades, curve, max_expo = [], [], 0.0

    def equity_at(px):
        return cash + sum(side * q * (px - p) for p, q in units)

    def close_all(px, t):
        nonlocal cash, side, units
        q = sum(u[1] for u in units)
        pnl = sum(side * u[1] * (px - u[0]) for u in units) - q * px * fee
        cash += pnl
        trades.append(dict(side="long" if side > 0 else "short", entry_time=entry_time,
                           exit_time=t, units=len(units), avg_entry=sum(p*q for p, q in units)/q,
                           exit=px, pnl=pnl))
        side, units = 0, []

    def add_unit(px, N):
        nonlocal cash, stop, last_add
        eq = equity_at(px)
        q = risk * eq / N
        if max_lev is not None:
            room = max_lev * eq - sum(u[1] for u in units) * px
            q = min(q, max(room, 0) / px)
        if q <= 0:
            return False
        units.append((px, q)); cash -= q * px * fee
        stop = px - side * 2 * N; last_add = px
        return True

    for t, r in d.iterrows():
        N = r.N
        if side != 0:
            if side > 0:
                lvl = max(stop, r[f"lo{ext}"])
                if r.low <= lvl: close_all(min(r.open, lvl), t)
            else:
                lvl = min(stop, r[f"hi{ext}"])
                if r.high >= lvl: close_all(max(r.open, lvl), t)
        if side != 0:  # pyramid
            while len(units) < max_units:
                nxt = last_add + side * 0.5 * N
                if (side > 0 and r.high >= nxt) or (side < 0 and r.low <= nxt):
                    px = max(r.open, nxt) if side > 0 else min(r.open, nxt)
                    if not add_unit(px, N): break
                    if conservative and ((side > 0 and r.low <= stop) or (side < 0 and r.high >= stop)):
                        close_all(stop, t); break
                else:
                    break
        elif not (trades and trades[-1]["exit_time"] == t):
            up, dn = r.high > r[f"hi{ent}"], shorts and r.low < r[f"lo{ent}"]
            if up and not dn:
                side, entry_time = 1, t; add_unit(max(r.open, r[f"hi{ent}"]), N)
                if conservative and r.low <= stop: close_all(stop, t)
            elif dn and not up:
                side, entry_time = -1, t; add_unit(min(r.open, r[f"lo{ent}"]), N)
                if conservative and r.high >= stop: close_all(stop, t)
        eq = equity_at(r.close)
        if units: max_expo = max(max_expo, sum(u[1] for u in units) * r.close / eq)
        curve.append((t, eq))
    if units:
        close_all(d.close.iloc[-1], d.index[-1]); trades[-1]["open"] = True
    curve = pd.Series(dict(curve))
    tr = pd.DataFrame(trades)
    w = tr[tr.pnl > 0] if len(tr) else tr
    return dict(final=cash, ret=(cash / capital - 1) * 100, trades=len(tr),
                win=len(w) / len(tr) * 100 if len(tr) else 0,
                pf=w.pnl.sum() / -tr[tr.pnl <= 0].pnl.sum() if len(tr) and (tr.pnl <= 0).any() else float("nan"),
                dd=(curve / curve.cummax() - 1).min() * 100, expo=max_expo * 100,
                best=tr.pnl.max() if len(tr) else 0, worst=tr.pnl.min() if len(tr) else 0), tr, curve

if __name__ == "__main__":
    df = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "btc_1d.csv")
    df.index = pd.to_datetime(df.ts, unit="s", utc=True)
    df = prep(df)
    periods = {"2026 YTD": ("2026-01-01", None), "2018-2025": ("2018-01-01", "2026-01-01"),
               "2018-now": ("2018-01-01", None)}
    rows = []
    for pname, (s, e) in periods.items():
        sub = df[(df.index >= s) & ((df.index < e) if e else True)]
        bh = (sub.close.iloc[-1] / sub.open.iloc[0] - 1) * 100
        for system in (1, 2):
            for shorts in (True, False):
                for lev, levname in ((None, "classic"), (1.0, "no leverage")):
                    st, tr, c = run(df, s, e, system=system, shorts=shorts, max_lev=lev)
                    rows.append(dict(period=pname, system=f"S{system}", sides="long+short" if shorts else "long only",
                                     sizing=levname, ret=round(st["ret"], 1), final=round(st["final"]),
                                     trades=st["trades"], win=round(st["win"]), pf=round(st["pf"], 2),
                                     maxDD=round(st["dd"], 1), maxExpo=round(st["expo"]), bh=round(bh, 1)))
                    if pname == "2026 YTD" and system == 2 and shorts and lev == 1.0:
                        tr.to_csv("turtle_trades_2026_s2.csv", index=False)
    out = pd.DataFrame(rows); out.to_csv("turtle_results.csv", index=False)
    print(out.to_string(index=False))
