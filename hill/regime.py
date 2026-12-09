"""On/off regime test: sell puts in uptrends, calls (or nothing) in downtrends.

Uptrend = close above its 50- or 200-day average (per ticker), or SPY above its
200-day average (whole market). Run:  python -m hill.regime
"""
import json
from dataclasses import replace

from .backtest import NOPAUSE, REPAIRED, REPORTS, Config, load_market, run, summarize

START = "2016-11-01"  # after the 200-day warm-up
SYSTEMS = {
    "always puts": {"side": "put"},
    "always calls": {"side": "call"},
    "switch: puts/calls by ticker 200d": {"regime": "sma200"},
    "switch: puts/calls by ticker 50d": {"regime": "sma50"},
    "switch: puts/calls by SPY 200d": {"regime": "spy200"},
    "puts in uptrend only (ticker 200d)": {"regime": "sma200", "bear_action": "none"},
    "puts in uptrend only (ticker 50d)": {"regime": "sma50", "bear_action": "none"},
    "puts in uptrend only (SPY 200d)": {"regime": "spy200", "bear_action": "none"},
}
FILLS = {"$0.02 slip": 0.02, "$0.01 slip": 0.01, "perfect fills": 0.0}


def main():
    base = replace(Config(), **REPAIRED, **NOPAUSE, start=START)
    mk, idx = load_market(base.tickers)
    out = {}
    for fname, sl in FILLS.items():
        print(f"\n== {fname} ==")
        for name, ov in SYSTEMS.items():
            c = replace(base, slippage=sl, **ov)
            tr, cv = run(c, mk, idx)
            s = summarize(tr, cv, c)
            yearly = {}
            for y in range(2017, 2027):  # fresh $500 each year
                cy = replace(c, start=f"{y}-01-01", end=f"{y}-12-31")
                t2, c2 = run(cy, mk, idx)
                yearly[y] = round(float(c2.realized.iloc[-1] - 500), 2)
            s["fresh_years"] = yearly
            s["fresh_positive_years"] = sum(v > 0 for v in yearly.values())
            s["fresh_mean"] = round(sum(yearly.values()) / len(yearly), 2)
            out[f"{fname} | {name}"] = s
            print(f"{name:38s} n={s['trades']:4d} win={s['win_rate']:.0%} net=${s['net_pnl']:8.2f} "
                  f"maxDD={s['max_drawdown']:.0%} | fresh-year mean ${s['fresh_mean']:7.2f}, "
                  f"{s['fresh_positive_years']}/10 positive")
    (REPORTS / "regime_results.json").write_text(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    main()
