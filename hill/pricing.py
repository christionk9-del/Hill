"""Black-Scholes put pricing plus the implied-volatility proxy used by the backtest.

There is no free historical option-chain data in this repo, so option prices are
modelled, not replayed. The underlying price paths, VIX and realized volatility
are real (Robinhood daily bars, 2016-2026); the option premiums are synthetic.

IV proxy (per ticker, per day):
    iv_atm = 0.5 * (VIX/100 * k_ticker) + 0.5 * (RV20_ticker * 1.10)
    k_ticker = median RV60(ticker) / median RV60(SPY) over the sample
Put skew:
    iv(K) = iv_atm + SKEW * max(0, ln(S/K))

Calibrated against one live snapshot (XLF 2026-12-04 close, $56.45, VIX 21.7,
40 DTE): model ATM IV ~23.8% vs quoted 21-24%; the real 54/53 put spread marked
at ~$0.335 with the short at 0.26 delta.  `iv_scale` in the config lets you
stress this assumption, and you should: the backtest edge is mostly the gap
between this modelled premium and what the real price paths then did.
"""
from math import erf, exp, log, sqrt

SKEW = 0.60


def _ncdf(x: float) -> float:
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def put_price(S: float, K: float, T: float, iv: float, r: float = 0.03) -> float:
    if T <= 0:
        return max(K - S, 0.0)
    iv = max(iv, 0.01)
    d1 = (log(S / K) + (r + 0.5 * iv * iv) * T) / (iv * sqrt(T))
    d2 = d1 - iv * sqrt(T)
    return K * exp(-r * T) * _ncdf(-d2) - S * _ncdf(-d1)


def put_delta(S: float, K: float, T: float, iv: float, r: float = 0.03) -> float:
    if T <= 0:
        return -1.0 if S < K else 0.0
    iv = max(iv, 0.01)
    d1 = (log(S / K) + (r + 0.5 * iv * iv) * T) / (iv * sqrt(T))
    return _ncdf(d1) - 1.0


def skewed_iv(iv_atm: float, S: float, K: float) -> float:
    return iv_atm + SKEW * max(0.0, log(S / K))


def spread_mid(S: float, k_short: float, k_long: float, T: float, iv_atm: float) -> float:
    """Mid price of a short put spread (what it costs to buy back), >= 0."""
    ps = put_price(S, k_short, T, skewed_iv(iv_atm, S, k_short))
    pl = put_price(S, k_long, T, skewed_iv(iv_atm, S, k_long))
    return min(max(ps - pl, 0.0), k_short - k_long)
