"""Checks the rules in lucid_mnq_bridge.pine against the backtest, bar by bar, and its webhook messages.
This is a Python copy of the script's logic; it does not compile the Pine code (TradingView does that).
    python3 pine/check_lucid.py"""
import json, os, re, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from live.replay_test import bars
import donchian_lab as L
from diversify_lab import DON

SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lucid_mnq_bridge.pine")).read()


def run(d, qty=2, limit=1e9, cost=1.12):
    hs, ls, atr, pc, out, fills = [], [], None, None, {}, []
    for day, g in d.groupby(d.ts.dt.date, sort=True):
        pos, stop, pend, n, pnl = 0, None, None, 0, 0.0
        full = len(g) == 78
        for i, b in enumerate(g.itertuples()):
            if pend and pos == 0:                                    # orders armed at the last bar's close
                hi, lo, R = pend
                up, dn = b.high > hi, b.low < lo
                if up != dn:
                    pos = 1 if up else -1
                    entry = max(hi, b.open) if up else min(lo, b.open)
                    stop, n = entry - pos * R, n + 1
                    if (b.close - stop) * pos <= 0:
                        pts = -R - cost; pnl += pts * 2 * qty; fills.append(pts * 2 * qty); pos = 0
            elif pos and ((b.low <= stop) if pos > 0 else (b.high >= stop)):
                px = min(stop, b.open) if pos > 0 else max(stop, b.open)
                v = ((px - entry) * pos - cost) * 2 * qty; pnl += v; fills.append(v); pos = 0
            pend = None
            tr = b.high - b.low if pc is None else max(b.high - b.low, abs(b.high - pc), abs(b.low - pc))
            atr = tr if atr is None else atr + (tr - atr) / 14
            pc = b.close; hs = (hs + [b.high])[-24:]; ls = (ls + [b.low])[-24:]
            if pos and i >= 77:
                v = ((b.close - entry) * pos - cost) * 2 * qty; pnl += v; fills.append(v); pos = 0
            elif pos:
                stop = max(stop, min(ls), b.close - 2 * atr) if pos > 0 else min(stop, max(hs), b.close + 2 * atr)
            room = (limit + pnl) / (qty * 2) - 2.0
            if pos == 0 and len(hs) == 24 and full and n < 3 and i < 47 and room >= 5:
                pend = (max(hs), min(ls), min(atr, room))
        out[day] = pnl
    return out, fills


d = bars("data/5min/NDX.csv.gz")
ref = {x["date"]: 2 * 2.0 * sum(r[0] for r in L.dx(x, **DON)) for x in L.prepare("data/5min/NDX.csv.gz", usd=2.0, cost_pts=1.12)}
a, fa = run(d); b, fb = run(d, limit=1000)
A, B, R = (np.array([m.get(k, 0) for k in ref]) for m in (a, b, ref))
print(f"no loss limit: ${A.sum():,.0f} vs backtest ${R.sum():,.0f}; days that differ {int((abs(A - R) > .01).sum())} of {len(R)}")
print(f"$1,000 limit:  ${B.sum():,.0f} (${B.mean():.0f}/day), worst day ${B.min():,.0f}, win days {np.mean(B > 0):.0%}, trades {len(fb)}")
over = int((B < -1000.01).sum())
print(f"days past the limit because price jumped over the stop: {over} {[round(float(v), 2) for v in B[B < -1000.01]]}")
assert (abs(A - R) < .01).all() and over <= 1

# messages: rebuild the JSON strings from the Pine source and make sure they parse
subs = {"ticker": "MNQ", "action": "buy", "str.tostring(qty)": "2", "px": "21000.25"}
def render(expr):
    return "".join(p[1:-1] if p.startswith("'") else subs[p] for p in re.findall(r"'[^']*'|[\w.]+(?:\(\w+\))?", expr))
entry, exit_ = (json.loads(render(m)) for m in re.findall(r"sendOrders \? ('.*?) : \"PRACTICE", SRC))
print("entry", entry, "\nexit ", exit_)
assert entry["stopLoss"] == {"type": "stop", "stopPrice": 21000.25} and entry["quantity"] == 2
assert exit_ == {"ticker": "MNQ", "action": "exit", "cancel": True}
assert 'input.bool(false, "Send orders' in SRC
print("all checks passed")
