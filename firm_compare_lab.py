"""Topstep Standard 50K vs LucidFlex 50K vs Tradeify Select 50K (Flex payouts), Donchian fleet.

Rules (from public summaries, Dec 2026; check the firm's site before buying):
  Topstep Standard  $95 a month while in the Combine, target $3,000, $2,000 EOD trailing that
                    stops at the start, best day <= 55% of profit.
  LucidFlex         $115 one time, target $3,000, $2,000 EOD trailing that locks at start + $100,
                    best day <= 40% of profit (50% with an add-on).
  Tradeify Select   $165 one time (list), target $3,000, $2,000 EOD trailing that locks at
                    start + $100, best day <= 40% of profit (50% with an add-on).
Funded, all three: $2,000 EOD trailing locking at start + $100; a payout needs 5 days of $150+
in the cycle and is 50% of the profit, at least $500, capped (Topstep $4,000, Lucid $2,000,
Tradeify $2,500). No funded consistency rule. Profit splits (about 90%) are left out for all.
"""
import numpy as np
import donchian_lab as L, fleet as f, intraday as it
from diversify_lab import DON

M = f.MONTH
FIRMS = {
    "Topstep Standard ($95/mo)": dict(fee=95, monthly=True, cons=0.55, lock_eval=0.0, cap=4000),
    "LucidFlex ($115)": dict(fee=115, monthly=False, cons=0.40, lock_eval=100.0, cap=2000),
    "LucidFlex + 50% add-on (est. $135)": dict(fee=135, monthly=False, cons=0.50, lock_eval=100.0, cap=2000),
    "Tradeify Select ($165)": dict(fee=165, monthly=False, cons=0.40, lock_eval=100.0, cap=2500),
    "Tradeify Select at a 40% discount ($99)": dict(fee=99, monthly=False, cons=0.40, lock_eval=100.0, cap=2500),
}


def sim(P, N, r, target=3000, dd=2000):
    paths, T = P.shape
    start = np.arange(N)
    phase = np.zeros((paths, N), int)
    bal, peak, best = (np.zeros((paths, N)) for _ in range(3))
    age = np.zeros((paths, N), int); wins = np.zeros((paths, N), int)
    fees = np.zeros((paths, T)); pays = np.zeros((paths, T)); npay = np.zeros((paths, T))
    for t in range(T):
        x = P[:, t][:, None]
        new = (start == t)[None, :] & (phase == 0)
        ev, fu = phase == 1, phase == 2
        b2 = np.where(ev, bal + x, bal)
        a2 = np.where(ev, age + 1, age)
        best_e = np.where(ev, np.maximum(best, x), best)
        fail_e = ev & (b2 <= np.minimum(peak - dd, r["lock_eval"]))
        pass_e = ev & ~fail_e & (b2 >= target) & (best_e <= r["cons"] * b2)
        peak_e = np.where(ev, np.maximum(peak, b2), peak)
        if r["monthly"]:
            fees[:, t] += (ev & ~pass_e & ~fail_e & (a2 % M == 0)).sum(1) * r["fee"]
        b3 = np.where(fu, bal + x, b2)
        blow = fu & (b3 <= np.minimum(peak - dd, 100.0))
        peak_f = np.where(fu, np.maximum(peak, b3), peak_e)
        wd = np.where(fu, wins + (x >= 150), wins)
        amt = np.minimum(r["cap"], 0.5 * b3)
        pay = fu & ~blow & (wd >= 5) & (amt >= 500)
        b3 = np.where(pay, b3 - amt, b3)
        wd = np.where(pay, 0, wd)
        pays[:, t] = np.where(pay, amt, 0).sum(1); npay[:, t] = pay.sum(1)
        restart = fail_e | blow | new
        reset = pass_e | restart
        fees[:, t] += restart.sum(1) * r["fee"]
        bal = np.where(reset, 0.0, b3); peak = np.where(reset, 0.0, peak_f); best = np.where(reset, 0.0, best_e)
        age = np.where(reset, 0, a2); wins = np.where(reset, 0, wd)
        phase = np.where(pass_e, 2, np.where(restart, 1, phase))
    net = pays - fees
    months = T / M - 6
    y2 = net[:, 12 * M:24 * M].sum(1)
    return dict(npay=npay[:, 6 * M:].sum(1).mean() / months, paid=pays[:, 6 * M:].sum(1).mean() / months,
                fees=fees[:, 6 * M:].sum(1).mean() / months, net=net[:, 6 * M:].sum(1).mean() / months,
                y2=np.median(y2), p10=np.percentile(y2, 10), losing=np.mean(y2 < 0))


if __name__ == "__main__":
    nq = L.prepare("data/5min/NDX.csv.gz", usd=2.0, cost_pts=1.12)
    S = np.array([r[0] for r in it.daily(nq, L.dx, **DON)])
    idx = f.bootstrap(len(S), 2000, 24 * M)
    print(f"{'20 accounts, 1 MNQ, months 7-24':<42}{'payouts':>8}{'paid/mo':>9}{'fees/mo':>9}{'net/mo':>9}{'yr2 med':>9}{'yr2 p10':>9}{'losing':>8}")
    for lab, P in (("history", S), ("half the edge", S - S.mean() / 2)):
        print(f"-- {lab}")
        for name, r in FIRMS.items():
            o = sim(P[idx], 20, r)
            print(f"{name:<42}{o['npay']:>8.1f}{o['paid']:>9,.0f}{o['fees']:>9,.0f}{o['net']:>9,.0f}{o['y2']:>9,.0f}{o['p10']:>9,.0f}{o['losing']:>8.0%}")
