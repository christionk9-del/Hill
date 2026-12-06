"""Check one live put-spread candidate against the plan's rules.

Used by the daily scan (a Claude scheduled task reads Robinhood quotes, builds
this dict, runs `python -m hill.rules candidate.json`) and by the Grok bridge.
It never places orders.

Candidate JSON fields:
  ticker, underlying_price, expiry (YYYY-MM-DD), today (YYYY-MM-DD),
  short_strike, long_strike, short_bid, short_ask, long_bid, long_ask,
  short_delta (negative or positive), vix, ret_5d, open_positions,
  account_equity, has_earnings_before_expiry (bool)
"""
from __future__ import annotations

import json
import sys
from datetime import date

from .backtest import Config


def check(c: dict, cfg: Config = Config()) -> dict:
    fails, notes = [], []
    width = c["short_strike"] - c["long_strike"]
    mid = (c["short_bid"] + c["short_ask"]) / 2 - (c["long_bid"] + c["long_ask"]) / 2
    natural = c["short_bid"] - c["long_ask"]
    credit = round(mid - 0.01, 2)  # ask for 1 cent under mid
    max_loss = (width - credit) * 100
    dte = (date.fromisoformat(c["expiry"]) - date.fromisoformat(c["today"])).days
    delta = abs(c["short_delta"])
    high = c["vix"] > cfg.high_vix
    cap = cfg.high_vix_max_positions if high else cfg.max_positions
    lo, hi = (cfg.high_vix_delta - 0.04, cfg.high_vix_delta + 0.04) if high else cfg.delta_band

    if c["account_equity"] < cfg.pause_equity:
        fails.append(f"PAUSED: equity ${c['account_equity']:.0f} < ${cfg.pause_equity:.0f}")
    if c["open_positions"] >= cap:
        fails.append(f"already {c['open_positions']} open (cap {cap}{' because VIX high' if high else ''})")
    if not cfg.min_price <= c["underlying_price"] <= cfg.max_price:
        fails.append(f"price {c['underlying_price']} outside ${cfg.min_price:.0f}-${cfg.max_price:.0f}")
    if not cfg.dte_min <= dte <= cfg.dte_max:
        fails.append(f"DTE {dte} outside {cfg.dte_min}-{cfg.dte_max}")
    if not lo <= delta <= hi:
        fails.append(f"short delta {delta:.2f} outside {lo:.2f}-{hi:.2f}")
    if credit < cfg.min_credit:
        fails.append(f"credit {credit:.2f} < {cfg.min_credit:.2f}")
    if max_loss > cfg.max_loss:
        fails.append(f"max loss ${max_loss:.0f} > ${cfg.max_loss:.0f}")
    if c.get("ret_5d", 0) <= cfg.selloff_5d:
        fails.append(f"5-day move {c['ret_5d']:.1%}: straight-line selloff, wait")
    if c.get("has_earnings_before_expiry"):
        fails.append("earnings before expiry")
    leg_spreads = (c["short_ask"] - c["short_bid"], c["long_ask"] - c["long_bid"])
    if max(leg_spreads) > 0.10:
        notes.append(f"wide legs {leg_spreads[0]:.2f}/{leg_spreads[1]:.2f}: fills will cost you; backtest says 1c of slippage flips the plan negative")
    notes.append(f"backtest friction: each $0.01 you give up vs mid is ${1:.0f} per contract per side")
    return {
        "pass": not fails,
        "fails": fails,
        "notes": notes,
        "limit_credit": credit,
        "natural_credit": round(natural, 2),
        "max_loss": round(max_loss, 2),
        "take_profit_buyback": round(credit * (1 - cfg.take_profit), 2),
        "stop_buyback": round(credit * cfg.stop_multiple, 2),
        "close_by_dte": cfg.exit_dte,
        "dte": dte,
    }


if __name__ == "__main__":
    print(json.dumps(check(json.load(open(sys.argv[1]))), indent=2))
