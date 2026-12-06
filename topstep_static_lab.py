"""Topstep $50K Static Combine vs Standard $50K Combine ($95/month path), Donchian variant fleet.

Static Combine:   $149 once per attempt, target $4,000, $2,000 static floor, best day <= 55% of
                  profit, 90 calendar days (~63 trading days) to pass, no resets.
Standard Combine: $95 per month while in the Combine (charged at start and every 21 trading
                  days), target $3,000, $2,000 end-of-day trailing (stops at the start balance),
                  best day <= 55% of profit, no time limit.
Funded (XFA), both: $2,000 end-of-day trailing that locks at start + $100 (assumed; the
                  screenshot does not say the funded account is static), $1,000 payouts after
                  5 days of $150+ profit. A row with a static funded account is shown as an upside case.
Daily loss limit $1,000 is not reached at 1 MNQ (worst backtest day is about -$500).
"""
import numpy as np
import donchian_lab as L, fleet as f, intraday as it
from diversify_lab import DON

M = f.MONTH


def sim(P, N, plan, funded_static=False, payout=1000, win_amt=150):
    paths, T = P.shape
    start = np.arange(N)
    phase = np.zeros((paths, N), int)
    bal = np.zeros((paths, N)); peak = np.zeros((paths, N)); best = np.zeros((paths, N))
    base = np.zeros((paths, N)); age = np.zeros((paths, N), int); wins = np.zeros((paths, N), int)
    fees = np.zeros((paths, T)); pays = np.zeros((paths, T)); funded_days = np.zeros(paths)
    for t in range(T):
        x = P[:, t][:, None]
        new = (start == t)[None, :] & (phase == 0)
        ev, fu = phase == 1, phase == 2
        # evaluation
        if plan["static"]:
            floor = np.full_like(peak, -2000.0)
        else:
            floor = np.minimum(peak - 2000, 0.0)
        b2 = np.where(ev, bal + x, bal)
        a2 = np.where(ev, age + 1, age)
        best_e = np.where(ev, np.maximum(best, x), best)
        fail_e = ev & ((b2 <= floor) | (a2 >= plan["expiry"]))
        pass_e = ev & ~fail_e & (b2 >= plan["target"]) & (best_e <= 0.55 * b2)
        peak_e = np.where(ev, np.maximum(peak, b2), peak)
        # monthly fee while still in the evaluation
        if plan["monthly"]:
            fees[:, t] += (ev & ~pass_e & ~fail_e & (a2 % M == 0)).sum(1) * plan["fee"]
        # funded
        floor_f = np.full_like(peak, -2000.0) if funded_static else np.minimum(peak - 2000, 100.0)
        b3 = np.where(fu, bal + x, b2)
        blow = fu & (b3 <= floor_f)
        peak_f = np.where(fu, np.maximum(peak, b3), peak_e)
        wd = np.where(fu, wins + (x >= win_amt), wins)
        pay = fu & ~blow & (wd >= 5) & (b3 - base >= payout) & (b3 - payout >= 100)
        b3 = np.where(pay, b3 - payout, b3)
        base = np.where(pay, b3, base); wd = np.where(pay, 0, wd)
        pays[:, t] = pay.sum(1) * payout
        funded_days += fu.sum(1)
        reset = pass_e | fail_e | blow | new
        restart = fail_e | blow | new
        fees[:, t] += restart.sum(1) * plan["fee"]
        bal = np.where(reset, 0.0, b3); peak = np.where(reset, 0.0, peak_f); best = np.where(reset, 0.0, best_e)
        base = np.where(reset, 0.0, base); age = np.where(reset, 0, a2); wins = np.where(reset, 0, wd)
        phase = np.where(pass_e, 2, np.where(restart, 1, phase))
    net = pays - fees
    mo = lambda a: a[:, 6 * M:].sum(1).mean() / (T / M - 6)
    y2 = net[:, 12 * M:24 * M].sum(1)
    return dict(pay=mo(pays) / payout, fees=mo(fees), net=mo(net), y2=np.median(y2), p10=np.percentile(y2, 10),
                losing=np.mean(y2 < 0), cash=np.median(-np.minimum.accumulate(np.cumsum(net, 1), 1)[:, -1]))


nq = L.prepare("data/5min/NDX.csv.gz", usd=2.0, cost_pts=1.12)
S = np.array([r[0] for r in it.daily(nq, L.dx, **DON)])
idx = f.bootstrap(len(S), 2000, 24 * M)
STATIC = dict(static=True, target=4000, expiry=63, fee=149, monthly=False)
STANDARD = dict(static=False, target=3000, expiry=10**9, fee=95, monthly=True)
print(f"{'20 accounts, months 7-24':<46}{'pay/mo':>7}{'fees/mo':>9}{'net/mo':>9}{'yr2 median':>11}{'yr2 p10':>9}{'losing yr':>10}{'cash in':>9}")
for lab, P in (("history", S), ("half the edge", S - S.mean() / 2)):
    print(f"-- {lab}")
    for name, plan, fs in (("Standard ($95/mo, $2k trailing)", STANDARD, False),
                           ("Static Combine ($149, $2k static)", STATIC, False),
                           ("Static Combine + static funded (upside)", STATIC, True)):
        r = sim(P[idx], 20, plan, fs)
        print(f"{name:<46}{r['pay']:>7.1f}{r['fees']:>9,.0f}{r['net']:>9,.0f}{r['y2']:>11,.0f}{r['p10']:>9,.0f}{r['losing']:>10.0%}{r['cash']:>9,.0f}")
