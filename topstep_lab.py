"""One Topstep 50K account, start to finish, on the Donchian strategy: Combine -> Express Funded -> payouts.

Rules from third-party summaries read in Dec 2026 (check topstep.com before buying):
  Combine   $95 a month, no activation fee ($95 reset after a failure); target $3,000; $2,000 end-of-day
            trailing loss limit that stops at the start balance; best day <= 55% of profit; no time limit.
  Funded    starts at $0 with the limit at -$2,000, end-of-day trailing, stops at $0. After 5 days of
            $150+, withdraw up to 50% of the balance, max $2,000; the limit then moves to $0. 90% split.
  API       $29 a month for the whole login (reported), charged once however many accounts it trades.
A blown funded account goes back to a new Combine. The loss limit is tested on closing P&L only.
"""
import numpy as np
import donchian_lab as L, fleet as f, intraday as it
from diversify_lab import DON

M, T = f.MONTH, 252


def life(P, hold=500, dd=2000):
    n = len(P)
    z = lambda: np.zeros(n)
    funded, ever = np.zeros(n, bool), np.zeros(n, bool)
    bal, peak, best, wins, age, fees, paid, blown, fails = (z() for _ in range(9))
    locked = np.zeros(n, bool); firstpay = np.full(n, np.nan); firstpass = np.full(n, np.nan)
    failed_first = np.zeros(n, bool)
    low = z(); fees += 95
    for t in range(T):
        x = P[:, t]
        ev = ~funded
        fees += np.where(ev & (age > 0) & (age % M == 0), 95, 0)
        floor = np.where(ev, np.minimum(peak - dd, 0), np.where(locked, 0, np.minimum(peak - dd, 0)))
        bal = bal + x; age = age + 1
        out = bal <= floor
        peak = np.maximum(peak, bal); best = np.maximum(best, x); wins = wins + (funded & (x >= 150))
        ok = ev & ~out & (bal >= 3000) & (best <= 0.55 * bal)
        fails += out & ev; blown += out & funded
        failed_first |= out & ev & np.isnan(firstpass)
        firstpass = np.where(ok & np.isnan(firstpass), t + 1, firstpass)
        amt = np.minimum(2000, bal / 2)
        pay = funded & ~out & (wins >= 5) & (bal >= hold)
        paid += np.where(pay, 0.9 * amt, 0); firstpay = np.where(pay & np.isnan(firstpay), t + 1, firstpay)
        bal = np.where(pay, bal - amt, bal); locked |= pay; wins = np.where(pay, 0, wins)
        fees += np.where(out, 95, 0)
        rs = ok | out
        funded = np.where(ok, True, np.where(out, False, funded))
        for a in (bal, peak, best, wins, age):
            a[rs] = 0
        locked[rs] = False
        low = np.minimum(low, paid - fees)
    return dict(pas=np.mean(~np.isnan(firstpass) ), clean=np.mean(~np.isnan(firstpass) & ~failed_first), dpass=np.nanmedian(firstpass),
                blown=np.mean(blown > 0), got=np.mean(~np.isnan(firstpay)), dpay=np.nanmedian(firstpay),
                paid=paid.mean(), fees=fees.mean(), net=(paid - fees).mean(), med=np.median(paid - fees), lose=np.mean(paid - fees - 29 * 12 < 0), low=np.median(low))


if __name__ == "__main__":
    nq = L.prepare("data/5min/NDX.csv.gz", usd=2.0, cost_pts=1.12)
    print("One account, first 12 months. Net is before the $348/yr API fee; 'lose' is after it.")
    print(f"{'':<34}{'pass':>6}{'1st try':>8}{'day':>5}{'blew XFA':>9}{'paid?':>7}{'day':>5}{'payouts':>9}{'fees':>7}{'net avg':>9}{'net med':>9}{'lose':>6}")
    for mt in (2, 3):
        S = np.array([r[0] for r in it.daily(nq, L.dx, **dict(DON, max_trades=mt))])
        idx = f.bootstrap(len(S), 3000, 24 * M)[:, :T]
        for lab, s in (("backtest", S), ("half", S - S.mean() / 2), ("paper $3/d", S - S.mean() + 3)):
            for c in (1, 2, 3):
                for hold in (500, 4000):
                    o = life(c * s[idx], hold)
                    print(f"{mt}/day {lab:<11}{c} MNQ hold{hold:<6}{o['pas']:>9.0%}{o['clean']:>8.0%}{o['dpass']:>5.0f}{o['blown']:>9.0%}{o['got']:>7.0%}{o['dpay']:>5.0f}{o['paid']:>9,.0f}{o['fees']:>7,.0f}{o['net']:>9,.0f}{o['med']:>9,.0f}{o['lose']:>6.0%}")
        print(f"   {mt}/day mean ${S.mean():.1f}, worst ${S.min():.0f}, trades/day {np.mean([len(r[2]) for r in it.daily(nq, L.dx, **dict(DON, max_trades=mt))]):.2f}")
