"""Static vs end-of-day trailing drawdown for the Donchian variant fleet.

Same resampled futures for every row. Trailing: the floor follows the best end-of-day balance
(eval: stops at the start; funded: locks at start + $100). Static: the floor stays at
start - drawdown forever, in both the evaluation and the funded account.
Payout rule: 5 days of $200+ per cycle, $1,000 payouts, no consistency rule.
"""
import numpy as np
import donchian_lab as L, fleet as f, intraday as it
from diversify_lab import DON, fleet as run

nq = L.prepare("data/5min/NDX.csv.gz", usd=2.0, cost_pts=1.12)
S = np.array([r[0] for r in it.daily(nq, L.dx, **DON)])
idx = f.bootstrap(len(S), 2000, 24 * f.MONTH)
weak = S - S.mean() / 2                       # same days with half the average edge
print(f"{len(S)} days; average ${S.mean():.0f}/day (weak case ${weak.mean():.0f}/day)")
print(f"{'20 accounts, $95 evals':<34}{'pay/mo':>7}{'evals/mo':>9}{'net/mo':>9}{'yr2 median':>11}{'bad yr p10':>11}{'losing yr':>10}")
for lab, P in (("history", S), ("half the edge", weak)):
    print(f"-- {lab}")
    for dd in (2000, 2500, 3000):
        for static in (False, True):
            rules = dict(f.FREE, dd=dd, win_days=5, win_amt=200, min_days=5, static=static)
            p, e, n, y, b, lo, z = run([(P, 20)], idx, rules)
            print(f"{f'${dd:,} DD ' + ('static' if static else 'trailing'):<34}{p:>7.1f}{e:>9.1f}{n:>9,.0f}{y:>11,.0f}{b:>11,.0f}{lo:>10.0%}")
