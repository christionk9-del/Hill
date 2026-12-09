"""1 trade a day vs the full system (3 a day) under the Alpha Funded 50K rules (see alpha_lab.py)."""
import numpy as np
import donchian_lab as L, fleet as f, intraday as it
from diversify_lab import DON
from alpha_lab import alpha

nq = L.prepare("data/5min/NDX.csv.gz", usd=2.0, cost_pts=1.12)
idx = f.bootstrap(len(nq), 2000, 24 * f.MONTH)
h = len(nq) // 2
print(f"{'(1 MNQ)':<22}{'net 2 yrs':>10}{'per day':>8}{'2nd half':>9}{'t':>6}{'worst day':>10}{'max dd':>8}{'win days':>9}")
series = {}
for name, k in (("3 trades a day", 3), ("2 trades a day", 2), ("1 trade a day", 1)):
    rows = it.daily(nq, L.dx, **dict(DON, max_trades=k))
    S = np.array([r[0] for r in rows]); series[name] = S
    eq = np.cumsum(S); dd = (np.maximum.accumulate(eq) - eq).max()
    print(f"{name:<22}{S.sum():>10,.0f}{S.mean():>8.1f}{S[h:].sum():>9,.0f}{S.mean() / S.std() * np.sqrt(len(S)):>6.2f}{S.min():>10,.0f}{dd:>8,.0f}{(S > 0).mean():>9.0%}")
print(f"\nAlpha fleet, 20 accounts, net per month (months 7-24) / chance year 2 loses")
print(f"{'':<22}{'history 1 MNQ':>16}{'history 2 MNQ':>16}{'rough yr 1 MNQ':>16}{'rough yr 2 MNQ':>16}")
for name, S in series.items():
    cells = []
    for P in (S, S - S.mean() / 2):
        for c in (1, 2):
            o = alpha(c * P[idx], 20, 231)
            cells.append(f"${o['net']:,.0f} / {o['losing']:.0%}")
    print(f"{name:<22}" + "".join(f"{x:>16}" for x in cells))
