"""Every Tradeify 50K account type vs LucidFlex 50K, Donchian fleet (20 accounts, 1 MNQ).

Rules from public summaries (Dec 2026; confirm on the firm's site):
  LucidFlex        $115; eval $3k target, best day <= 40%; funded: 5 days of $150+, payout 50% of
                   profit (min $500, cap $2,000).
  Tradeify Select  $165 list; eval $3k, best day <= 40%.
     Flex payouts: 5 days of $150+, 50% of profit (min $500, cap $2,500).
     Daily payouts: any day the balance is above start + $2,100, withdraw the excess (min $250,
                    cap $1,250); $1,000 daily loss limit (never hit at 1 MNQ).
  Tradeify Growth  $145 list; eval $3k, no eval consistency; funded: 5 days of $150+, balance
                   >= start + $3,000, best day <= 35% of cycle profit, withdraw down to start +
                   $2,100 (caps $1,500, $2,000, $2,500, then $3,000).
  Tradeify Lightning $492, no evaluation; first payout at $3,000 profit, then each $2,000 of new
                   profit, best day <= 30% of cycle profit, payout = cycle profit (min $1,000,
                   caps $2,000 x3 then $2,500).
All: $2,000 end-of-day trailing drawdown locking at start + $100. Splits (90%) left out.
"""
import numpy as np
import donchian_lab as L, fleet as f, intraday as it
from diversify_lab import DON

M = f.MONTH
PLANS = {
    "LucidFlex ($115)": dict(fee=115, eval=True, cons=0.40, pay="flex", cap=[2000]),
    "Tradeify Select, Flex payouts ($165)": dict(fee=165, eval=True, cons=0.40, pay="flex", cap=[2500]),
    "Tradeify Select, Daily payouts ($165)": dict(fee=165, eval=True, cons=0.40, pay="daily", cap=[1250]),
    "Tradeify Growth ($145)": dict(fee=145, eval=True, cons=9.0, pay="growth", cap=[1500, 2000, 2500, 3000]),
    "Tradeify Lightning ($492, instant)": dict(fee=492, eval=False, cons=9.0, pay="lightning", cap=[2000, 2000, 2000, 2500]),
}


def sim(P, N, r, target=3000, dd=2000):
    paths, T = P.shape
    start = np.arange(N)
    phase = np.zeros((paths, N), int)
    bal, peak, best, base, cbest = (np.zeros((paths, N)) for _ in range(5))
    wins = np.zeros((paths, N), int); k = np.zeros((paths, N), int)
    fees = np.zeros((paths, T)); pays = np.zeros((paths, T)); npay = np.zeros((paths, T))
    caps = np.array(r["cap"], float)
    for t in range(T):
        x = P[:, t][:, None]
        new = (start == t)[None, :] & (phase == 0)
        ev, fu = phase == 1, phase == 2
        b2 = np.where(ev, bal + x, bal)
        best_e = np.where(ev, np.maximum(best, x), best)
        fail_e = ev & (b2 <= np.minimum(peak - dd, 100.0))
        pass_e = ev & ~fail_e & (b2 >= target) & (best_e <= r["cons"] * b2)
        peak_e = np.where(ev, np.maximum(peak, b2), peak)
        b3 = np.where(fu, bal + x, b2)
        blow = fu & (b3 <= np.minimum(peak - dd, 100.0))
        peak_f = np.where(fu, np.maximum(peak, b3), peak_e)
        wd = np.where(fu, wins + (x >= 150), wins)
        cb = np.where(fu, np.maximum(cbest, x), cbest)
        cap = caps[np.minimum(k, len(caps) - 1)]
        cyc = b3 - base
        ok = fu & ~blow
        if r["pay"] == "flex":
            amt = np.minimum(cap, 0.5 * b3); pay = ok & (wd >= 5) & (amt >= 500)
        elif r["pay"] == "daily":
            amt = np.minimum(cap, b3 - 2100); pay = ok & (amt >= 250)
        elif r["pay"] == "growth":
            amt = np.minimum(cap, b3 - 2100); pay = ok & (wd >= 5) & (b3 >= 3000) & (cb <= 0.35 * cyc) & (amt >= 500)
        else:  # lightning
            goal = np.where(k == 0, 3000, 2000)
            amt = np.minimum(cap, cyc); pay = ok & (cyc >= goal) & (cb <= 0.30 * cyc) & (amt >= 1000)
        amt = np.where(pay, amt, 0.0)
        b3 = b3 - amt
        base = np.where(pay, b3, base); wd = np.where(pay, 0, wd); cb = np.where(pay, 0.0, cb); k = k + pay
        pays[:, t] = amt.sum(1); npay[:, t] = pay.sum(1)
        restart = fail_e | blow | new
        reset = pass_e | restart
        fees[:, t] += restart.sum(1) * r["fee"]
        bal = np.where(reset, 0.0, b3); peak = np.where(reset, 0.0, peak_f); best = np.where(reset, 0.0, best_e)
        base = np.where(reset, 0.0, base); cbest = np.where(reset, 0.0, cb); wins = np.where(reset, 0, wd); k = np.where(reset, 0, k)
        nxt = 1 if r["eval"] else 2
        phase = np.where(pass_e, 2, np.where(restart, nxt, phase))
    net = pays - fees
    months = T / M - 6
    y2 = net[:, 12 * M:24 * M].sum(1)
    mo = lambda a: a[:, 6 * M:].sum(1).mean() / months
    return dict(npay=mo(npay), paid=mo(pays), fees=mo(fees), net=mo(net), y2=np.median(y2), p10=np.percentile(y2, 10), losing=np.mean(y2 < 0))


if __name__ == "__main__":
    nq = L.prepare("data/5min/NDX.csv.gz", usd=2.0, cost_pts=1.12)
    S = np.array([r[0] for r in it.daily(nq, L.dx, **DON)])
    idx = f.bootstrap(len(S), 2000, 24 * M)
    print(f"{'20 accounts, 1 MNQ, months 7-24':<42}{'payouts':>8}{'paid/mo':>9}{'fees/mo':>9}{'net/mo':>9}{'yr2 med':>9}{'yr2 p10':>9}{'losing':>8}")
    for lab, P in (("history", S), ("half the edge", S - S.mean() / 2)):
        print(f"-- {lab}")
        for name, r in PLANS.items():
            o = sim(P[idx], 20, r)
            print(f"{name:<42}{o['npay']:>8.1f}{o['paid']:>9,.0f}{o['fees']:>9,.0f}{o['net']:>9,.0f}{o['y2']:>9,.0f}{o['p10']:>9,.0f}{o['losing']:>8.0%}")
