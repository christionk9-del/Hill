"""More aggressive Donchian settings vs more contracts, under the Alpha Funded 50K rules.

Each variant is scored on both halves of the history (the base settings were chosen on data
that includes both, so the halves show whether a change holds up), then run as a 20-account
Alpha fleet ($289, $5k static, $1.5k daily loss limit, assumed funded rules; see alpha_lab.py).
"""
import numpy as np
import donchian_lab as L, fleet as f, intraday as it
from diversify_lab import DON
from alpha_lab import alpha

nq = L.prepare("data/5min/NDX.csv.gz", usd=2.0, cost_pts=1.12)
VAR = {
    "base (current)": {},
    "4 trades a day": dict(max_trades=4),
    "5 trades a day": dict(max_trades=5),
    "wider trail 2.5 ATR": dict(trail_atr=2.5),
    "wider trail 3 ATR": dict(trail_atr=3.0),
    "wider first stop 1.5 ATR": dict(stop_atr=1.5),
    "entries until 14:55": dict(last_bar=66),
    "4 trades + trail 2.5": dict(max_trades=4, trail_atr=2.5),
}
idx = f.bootstrap(len(nq), 2000, 24 * f.MONTH)
h = len(nq) // 2
print(f"{'variant (1 MNQ)':<28}{'1st half':>9}{'2nd half':>9}{'t 2nd':>7}{'worst day':>10}{'max dd':>8}   Alpha fleet net/mo at 1 / 2 / 3 MNQ")
for name, kw in VAR.items():
    S = np.array([r[0] for r in it.daily(nq, L.dx, **dict(DON, **kw))])
    a, b = S[:h], S[h:]
    eq = np.cumsum(S); dd = (np.maximum.accumulate(eq) - eq).max()
    nets = [alpha(c * S[idx], 20, 289)["net"] for c in (1, 2, 3)]
    print(f"{name:<28}{a.sum():>9,.0f}{b.sum():>9,.0f}{b.mean() / b.std() * np.sqrt(len(b)):>7.2f}{S.min():>10,.0f}{dd:>8,.0f}   "
          + " / ".join(f"${n:,.0f}" for n in nets))
