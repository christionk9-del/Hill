"""Backtest of an automatic cash-secured-put (CSP) program.

Each day, while cash allows, sell 1 put per ticker (target delta, monthly
expiry 30-45 DTE), fully cash-secured. Optionally buy back at a profit target.
At expiry, if assigned:
  on_assign="sell"  -> sell the 100 shares at the expiry close (pure CSP)
  on_assign="wheel" -> keep shares, sell covered calls (strike >= net basis)
                       until called away, then go back to puts.

Same pricing model as the spread backtest (hill/pricing.py): real price paths,
modelled option premiums. Run:  python -m hill.csp
"""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from math import ceil, exp

import numpy as np
import pandas as pd

from .backtest import DATA, REPORTS, monthly_expiries
from .pricing import put_delta, put_price, skewed_iv

ETFS = ("XLF", "SLV", "XLE", "XLU", "XOP", "EWZ", "KRE", "IWM", "SPY")
STOCKS = ("NOK", "F", "SOFI", "AAL", "T", "PFE", "INTC")


@dataclass(frozen=True)
class CSPConfig:
    capital: float = 500.0
    tickers: tuple = ETFS + STOCKS
    target_delta: float = 0.30
    call_delta: float = 0.30
    dte_min: int = 30
    dte_max: int = 45
    take_profit: float | None = 0.50      # None = hold to expiry
    on_assign: str = "wheel"              # "wheel" or "sell"
    regime: str | None = None             # only sell new puts in an uptrend: "sma50", "sma200", "spy200"
    max_per_ticker_pct: float = 0.50      # max share of capital in one name
    min_premium: float = 0.05             # per share, after slippage
    slippage: float = 0.02                # per contract side vs model mid
    fee_per_contract: float = 0.04
    cash_rate: float = 0.0                # interest on idle + collateral cash
    iv_scale: float = 1.0
    start: str = "2016-03-01"
    end: str = "2026-12-04"


def load(tickers):
    vix = pd.read_csv(DATA / "VIX.csv", parse_dates=["date"]).set_index("date")["close"]
    spy = pd.read_csv(DATA / "SPY.csv", parse_dates=["date"]).set_index("date")
    spy_rv = np.log(spy.close).diff().rolling(60).std().median() * np.sqrt(252)
    mk = {}
    for t in tickers:
        df = pd.read_csv(DATA / f"{t}.csv", parse_dates=["date"]).set_index("date")
        ret = np.log(df.close).diff()
        k = ret.rolling(60).std().median() * np.sqrt(252) / spy_rv
        out = pd.DataFrame(index=df.index)
        out["adj"], out["raw"] = df.close, df.raw_close
        out["iv"] = 0.5 * (vix.reindex(df.index).ffill() / 100 * k) + 0.5 * ret.rolling(20).std() * np.sqrt(252) * 1.10
        mk[t] = out.dropna()
        for n in (50, 200):
            mk[t][f"bull{n}"] = (df.close > df.close.rolling(n).mean()).where(df.close.rolling(n).count() == n).reindex(mk[t].index)
        mk[t]["spy_bull200"] = (spy.close > spy.close.rolling(200).mean()).where(spy.close.rolling(200).count() == 200).reindex(mk[t].index)
    return mk, spy.index


def step(S):
    return 0.5 if S < 25 else 1.0


def call_price(S, K, T, iv, r=0.03):
    return max(put_price(S, K, T, iv, r) + S - K * exp(-r * T), 0.0) if T > 0 else max(S - K, 0.0)


def run(c: CSPConfig, mk, days):
    days = days[(days >= c.start) & (days <= c.end)]
    exps = monthly_expiries(days[0].date(), days[-1].date())
    cash = c.capital
    puts, calls, shares = {}, {}, {}   # ticker -> dict
    log, curve = [], []
    fee = c.fee_per_contract
    stats = dict(puts_sold=0, assigned=0, called_away=0, calls_sold=0, shares_sold_on_assign=0)

    def px(t, d, pos):  # follow adjusted returns from the raw price at open
        return pos["S0"] * mk[t].loc[d, "adj"] / pos["A0"]

    for d in days:
        today = d.date()
        cash += (cash + sum(p["K"] * 100 for p in puts.values())) * c.cash_rate / 252
        live = {t for t in mk if d in mk[t].index}
        # ---- manage short puts ----
        for t in list(puts):
            p = puts[t]
            if d not in mk[t].index:
                continue
            S = px(t, d, p); dte = (p["exp"] - today).days
            iv = mk[t].loc[d, "iv"] * c.iv_scale
            if dte <= 0:
                cash += p["K"] * 100  # release collateral
                if S < p["K"]:
                    stats["assigned"] += 1
                    cash -= p["K"] * 100
                    if c.on_assign == "sell":
                        cash += S * 100 - 0.0
                        stats["shares_sold_on_assign"] += 1
                        log.append((d, t, "assigned_sold", (p["prem"] - (p["K"] - S)) * 100 - fee))
                    else:
                        shares[t] = dict(S0=S, A0=mk[t].loc[d, "adj"], basis=p["K"] - p["prem"])
                        log.append((d, t, "assigned_kept", p["prem"] * 100 - fee))
                else:
                    log.append((d, t, "expired", p["prem"] * 100 - fee))
                del puts[t]
                continue
            if c.take_profit is not None:
                buy = put_price(S, p["K"], dte / 365, skewed_iv(iv, S, p["K"])) + c.slippage
                if buy <= p["prem"] * (1 - c.take_profit):
                    cash += p["K"] * 100 - buy * 100 - fee
                    log.append((d, t, "profit", (p["prem"] - buy) * 100 - 2 * fee))
                    del puts[t]
        # ---- manage covered calls ----
        for t in list(calls):
            cl = calls[t]
            if d not in mk[t].index:
                continue
            S = px(t, d, shares[t])
            if (cl["exp"] - today).days <= 0:
                if S > cl["K"]:
                    cash += cl["K"] * 100
                    stats["called_away"] += 1
                    log.append((d, t, "called_away", (cl["K"] - shares[t]["basis"]) * 100 + cl["prem"] * 100 - fee))
                    del shares[t]
                else:
                    shares[t]["basis"] -= cl["prem"]
                    log.append((d, t, "call_expired", cl["prem"] * 100 - fee))
                del calls[t]
        # ---- mark to market ----
        mtm = cash
        for t, p in puts.items():
            if d in mk[t].index:
                S = px(t, d, p); T = (p["exp"] - today).days / 365
                p["mark"] = put_price(S, p["K"], T, skewed_iv(mk[t].loc[d, "iv"] * c.iv_scale, S, p["K"]))
            mtm += p["K"] * 100 - p.get("mark", p["prem"]) * 100
        for t, s in shares.items():
            if d in mk[t].index:
                s["last"] = px(t, d, s)
            mtm += s.get("last", s["S0"]) * 100
            cl = calls.get(t)
            if cl and d in mk[t].index:
                T = (cl["exp"] - today).days / 365
                cl["mark"] = call_price(s["last"], cl["K"], T, mk[t].loc[d, "iv"] * c.iv_scale)
            if cl:
                mtm -= cl.get("mark", cl["prem"]) * 100
        curve.append((d, mtm))
        # ---- open new positions ----
        exp_ = next((e for e in exps if c.dte_min <= (e - today).days <= c.dte_max), None)
        if exp_ is None:
            continue
        T = (exp_ - today).days / 365
        for t in list(shares):  # covered calls on held shares
            if t in calls or t not in live:
                continue
            S = px(t, d, shares[t]); iv = mk[t].loc[d, "iv"] * c.iv_scale
            st = step(S)
            ks = np.arange(ceil(S / st) * st, S * 1.6, st)
            k_delta = min(ks, key=lambda k: abs((put_delta(S, k, T, iv) + 1) - c.call_delta))
            K = max(k_delta, ceil(shares[t]["basis"] / st) * st)
            prem = call_price(S, K, T, iv) - c.slippage
            if prem >= c.min_premium:
                calls[t] = dict(K=K, exp=exp_, prem=prem)
                cash += prem * 100 - fee
                stats["calls_sold"] += 1
        cands = []
        for t in c.tickers:
            if t in puts or t in shares or t not in live:
                continue
            if c.regime and mk[t].loc[d, {"sma50": "bull50", "sma200": "bull200", "spy200": "spy_bull200"}[c.regime]] != True:  # NaN (warm-up) or False -> skip
                continue
            row = mk[t].loc[d]; S = row.raw; iv = row.iv * c.iv_scale; st = step(S)
            ks = np.arange(max(st, np.floor(S * 0.6 / st) * st), np.floor(S / st) * st + st / 2, st)
            if not len(ks):
                continue
            K = min(ks, key=lambda k: abs(-put_delta(S, k, T, skewed_iv(iv, S, k)) - c.target_delta))
            prem = put_price(S, K, T, skewed_iv(iv, S, K)) - c.slippage
            limit = c.capital * c.max_per_ticker_pct if c.capital >= 2000 else c.capital
            if prem >= c.min_premium and K * 100 <= limit:
                cands.append((prem / K, t, K, prem, S, row.adj))
        for _, t, K, prem, S, A in sorted(cands, reverse=True):
            if K * 100 <= cash:
                cash += prem * 100 - fee - K * 100   # premium in, collateral locked
                puts[t] = dict(K=K, exp=exp_, prem=prem, S0=S, A0=A)
                stats["puts_sold"] += 1
    cv = pd.Series(dict(curve))
    return cv, pd.DataFrame(log, columns=["date", "ticker", "event", "pnl"]), stats


def summarize(cv, log, stats, c):
    yrs = (cv.index[-1] - cv.index[0]).days / 365.25
    final = cv.iloc[-1]
    dd = (cv / cv.cummax() - 1).min()
    yearly = cv.resample("YE").last()
    yp = yearly.diff(); yp.iloc[0] = yearly.iloc[0] - c.capital
    return dict(
        capital=c.capital, final=round(float(final), 0), net=round(float(final - c.capital), 0),
        per_week=round(float((final - c.capital) / (yrs * 52.18)), 2),
        cagr=round(float((max(final, 1) / c.capital) ** (1 / yrs) - 1), 4),
        max_dd=round(float(dd), 3), worst_year=round(float(yp.min()), 0),
        losing_years=int((yp < 0).sum()), years=len(yp), **stats,
        yearly={str(k.year): round(float(v), 0) for k, v in yp.items()},
    )


def spy_hold(capital, days, start, end):
    s = pd.read_csv(DATA / "SPY.csv", parse_dates=["date"]).set_index("date").close.loc[start:end]
    yrs = (s.index[-1] - s.index[0]).days / 365.25
    v = capital * s / s.iloc[0]
    return dict(final=round(float(v.iloc[-1]), 0), per_week=round(float((v.iloc[-1] - capital) / (yrs * 52.18)), 2),
                cagr=round(float((v.iloc[-1] / capital) ** (1 / yrs) - 1), 4), max_dd=round(float((v / v.cummax() - 1).min()), 3))


def main():
    mk, days = load(ETFS + STOCKS)
    base = CSPConfig()
    out = {}
    print(f"{'scenario':44s} {'final':>8s} {'$/wk':>7s} {'CAGR':>6s} {'maxDD':>6s} {'lose yrs':>8s} puts asg")
    for cap in (500, 2000, 5000, 10000, 25000):
        for name, ov in {
            "wheel, 30d, TP50": {},
            "pure CSP (sell on assign), 30d, TP50": {"on_assign": "sell"},
            "wheel, hold to expiry": {"take_profit": None},
            "wheel, 16-delta": {"target_delta": 0.16},
            "wheel, ETFs only": {"tickers": ETFS},
            "wheel, cash earns 4%": {"cash_rate": 0.04},
        }.items():
            c = replace(base, capital=float(cap), **ov)
            cv, log, st = run(c, mk, days)
            s = summarize(cv, log, st, c)
            key = f"${cap:,} | {name}"
            out[key] = s
            print(f"{key:44s} {s['final']:8.0f} {s['per_week']:7.2f} {s['cagr']:6.1%} {s['max_dd']:6.0%} "
                  f"{s['losing_years']:3d}/{s['years']:<4d} {s['puts_sold']:4d} {s['assigned']:3d}")
            if cap == 5000 and not ov:
                log.to_csv(REPORTS / "csp_events_5000.csv", index=False)
                cv.to_csv(REPORTS / "csp_curve_5000.csv")
        h = spy_hold(float(cap), days, base.start, base.end)
        out[f"${cap:,} | SPY buy-and-hold"] = h
        print(f"{'$%s | SPY buy-and-hold' % format(cap, ','):44s} {h['final']:8.0f} {h['per_week']:7.2f} {h['cagr']:6.1%} {h['max_dd']:6.0%}")
    (REPORTS / "csp_results.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
