"""Alpha Funded 50K vs the best plans so far, Donchian fleet (20 accounts).

Alpha Funded challenge (screenshot, Dec 2026): $289 (Xmas offer; buy 4 get 1 free = $231 each),
target $4,000, $1,500 daily loss limit, $5,000 max loss, no consistency, 3 minimum days.
Funded stage NOT shown, so assumed: same $5,000 max loss, payout of all profit every 10 trading
days (min $500), no cap. Run both a static $5,000 floor and an end-of-day trailing one
(trailing locked at the start once $5,000 up), because the screenshot does not say which.
A day losing more than $1,500 fails the account (daily loss limit).
"""
import numpy as np
import donchian_lab as L, fleet as f, intraday as it
from diversify_lab import DON
from tradeify_lab import sim as tsim, PLANS

M = f.MONTH


def alpha(P, N, fee, trailing=False, dd=5000, target=4000, dll=1500, every=10):
    paths, T = P.shape
    start = np.arange(N)
    phase = np.zeros((paths, N), int)
    bal, peak = np.zeros((paths, N)), np.zeros((paths, N))
    days, since = np.zeros((paths, N), int), np.zeros((paths, N), int)
    fees, pays, npay = np.zeros((paths, T)), np.zeros((paths, T)), np.zeros((paths, T))
    for t in range(T):
        x = P[:, t][:, None]
        new = (start == t)[None, :] & (phase == 0)
        act = phase > 0
        b = np.where(act, bal + x, bal)
        floor = np.minimum(peak - dd, 0.0) if trailing else np.full_like(b, -dd)
        fail = act & ((b <= floor) | (x <= -dll))
        pk = np.where(act, np.maximum(peak, b), peak)
        d = np.where(phase == 1, days + 1, days)
        pass_e = (phase == 1) & ~fail & (b >= target) & (d >= 3)
        fu = (phase == 2) & ~fail
        s = np.where(fu, since + 1, since)
        pay = fu & (s >= every) & (b >= 500)
        amt = np.where(pay, b, 0.0)
        b = b - amt; s = np.where(pay, 0, s)
        pays[:, t] = amt.sum(1); npay[:, t] = pay.sum(1)
        restart = fail | new
        reset = restart | pass_e
        fees[:, t] = restart.sum(1) * fee
        bal = np.where(reset, 0.0, b); peak = np.where(reset, 0.0, np.where(pay, np.maximum(pk - amt, b), pk))
        days = np.where(reset, 0, d); since = np.where(reset, 0, s)
        phase = np.where(pass_e, 2, np.where(restart, 1, phase))
    net = pays - fees
    months = T / M - 6
    y2 = net[:, 12 * M:24 * M].sum(1)
    mo = lambda a: a[:, 6 * M:].sum(1).mean() / months
    return dict(npay=mo(npay), paid=mo(pays), fees=mo(fees), net=mo(net), y2=np.median(y2), p10=np.percentile(y2, 10), losing=np.mean(y2 < 0))


if __name__ == "__main__":
    nq = L.prepare("data/5min/NDX.csv.gz", usd=2.0, cost_pts=1.12)
    S = np.array([r[0] for r in it.daily(nq, L.dx, **DON)])
    idx = f.bootstrap(len(S), 2000, 24 * M)
    row = lambda n, o: print(f"{n:<46}{o['npay']:>8.1f}{o['paid']:>9,.0f}{o['fees']:>9,.0f}{o['net']:>9,.0f}{o['y2']:>9,.0f}{o['p10']:>9,.0f}{o['losing']:>8.0%}")
    print(f"{'20 accounts, months 7-24':<46}{'payouts':>8}{'paid/mo':>9}{'fees/mo':>9}{'net/mo':>9}{'yr2 med':>9}{'yr2 p10':>9}{'losing':>8}")
    for lab, P in (("history", S), ("half the edge", S - S.mean() / 2)):
        print(f"-- {lab}")
        row("LucidFlex, 1 MNQ", tsim(P[idx], 20, PLANS["LucidFlex ($115)"]))
        row("Tradeify Select Daily, 1 MNQ", tsim(P[idx], 20, PLANS["Tradeify Select, Daily payouts ($165)"]))
        for c in (1, 2, 3):
            row(f"Alpha $289, static $5k, {c} MNQ", alpha(c * P[idx], 20, 289))
        row("Alpha $231 (bundle), static $5k, 2 MNQ", alpha(2 * P[idx], 20, 231))
        row("Alpha $289, TRAILING $5k, 2 MNQ", alpha(2 * P[idx], 20, 289, trailing=True))
