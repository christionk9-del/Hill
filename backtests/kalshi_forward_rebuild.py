"""Rebuild the Kalshi 15m up/down paper forward test (kalshi_bot/forward.py) from history,
for the period after the live test stopped (Nov 21 2026 16:27 UTC) up to now.

Same strategies, same $1 stake (floor(1/ask) contracts), same Kalshi taker fee
ceil(0.07*n*p*(1-p)) cents. Differences from the live test:
  * quotes are Kalshi 1-minute candle CLOSES (yes_ask; NO ask = 1 - yes_bid), not 2-second polls
  * no check that the ask size covers $1
  * crypto spot = Coinbase 1-minute close, sigma = trailing 60 x 1-min returns (as forward.py)
  * first-minute fade rules (0-45 s after open) can't be seen at 1-minute resolution: skipped
Usage: python3 kalshi_forward_rebuild.py [start_iso]
"""
import json, math, os, sys, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

K = "https://api.elections.kalshi.com/trade-api/v2"
CRYPTO = {"KXBTC15M": "BTC", "KXETH15M": "ETH", "KXSOL15M": "SOL", "KXXRP15M": "XRP", "KXDOGE15M": "DOGE",
          "KXADA15M": "ADA", "KXBCH15M": "BCH", "KXNEAR15M": "NEAR", "KXZEC15M": "ZEC", "KXHYPE15M": "HYPE",
          "KXBNB15M": "BNB", "KXTON15M": "TON"}
OTHER = ["KXNDQ15M", "KXINX15M", "KXDJIA15M", "KXEURUSD15M", "KXGBPUSD15M", "KXUSDJPY15M", "KXUSDCAD15M",
         "KXAUDUSD15M", "KXUSDMXN15M", "KX2YRRATE15M", "KX5YRRATE15M", "KX10YRRATE15M", "KX30YRRATE15M"]
START = datetime.fromisoformat((sys.argv[1] if len(sys.argv) > 1 else "2026-11-21T16:27:00") + "+00:00").timestamp()
D = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(D, "cache", "kalshi"); os.makedirs(C, exist_ok=True)

def get(url, tries=8):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bt/1.0"}), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(min(2 ** i * 0.5, 20))
        except Exception:
            time.sleep(min(2 ** i * 0.5, 20))
    return None

def fee(n, p): return math.ceil(0.07 * n * p * (1 - p) * 100 - 1e-9) / 100
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def fair_up(spot, strike, tau, sig):
    if sig <= 0: return 0.5
    return ncdf(math.log(spot / strike) / (sig * math.sqrt(tau)))
ts_iso = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()

# 1. settled markets per series
def markets(series):
    f = os.path.join(C, f"mkts_{series}.json")
    if os.path.exists(f): return json.load(open(f))
    out, cur = [], ""
    while True:
        d = get(f"{K}/markets?series_ticker={series}&status=settled&limit=1000&min_close_ts={int(START)}" + (f"&cursor={cur}" if cur else "")) or {}
        for m in d.get("markets", []):
            if m.get("result") in ("yes", "no") and m.get("floor_strike") is not None:
                out.append({"ticker": m["ticker"], "close": ts_iso(m["close_time"]), "strike": float(m["floor_strike"]), "result": m["result"]})
        cur = d.get("cursor")
        if not cur or not d.get("markets"): break
    json.dump(out, open(f, "w")); return out

# 2. minute candles per market
def candles(series, m):
    f = os.path.join(C, "c", m["ticker"] + ".json")
    if os.path.exists(f): return json.load(open(f))
    o = m["close"] - 900
    d = get(f"{K}/series/{series}/markets/{m['ticker']}/candlesticks?start_ts={int(o)}&end_ts={int(m['close'])}&period_interval=1")
    if d is None: return None
    rows = []
    for c in d.get("candlesticks", []):
        ya, yb = c.get("yes_ask") or {}, c.get("yes_bid") or {}
        try:
            rows.append([c["end_period_ts"], float(ya["close_dollars"]), float(yb["close_dollars"]),
                         float(ya["low_dollars"]), float(yb["high_dollars"])])
        except (KeyError, TypeError, ValueError): pass
    os.makedirs(os.path.dirname(f), exist_ok=True); json.dump(rows, open(f, "w")); return rows

# 3. Coinbase 1-min closes
def coinbase(coin, t0, t1):
    f = os.path.join(C, f"cb_{coin}.json")
    if os.path.exists(f): return {int(k): v for k, v in json.load(open(f)).items()}
    out, s = {}, t0
    iso = lambda x: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(x))
    while s < t1:
        e = min(s + 60 * 300, t1)
        for r in get(f"https://api.exchange.coinbase.com/products/{coin}-USD/candles?granularity=60&start={iso(s)}&end={iso(e)}") or []:
            out[int(r[0]) + 60] = r[4]          # keyed by candle END time
        s = e; time.sleep(0.12)
    json.dump(out, open(f, "w")); return out

def sigma(cb, t):
    cl = [cb.get(t - 60 * k) for k in range(60, -1, -1)]
    cl = [x for x in cl if x]
    r = [math.log(b / a) for a, b in zip(cl, cl[1:])]
    if len(r) < 30: return None
    mu = sum(r) / len(r); return math.sqrt(sum((x - mu) ** 2 for x in r) / (len(r) - 1))

def simulate(series, m, cs, cb):
    """Return list of bets for one market. One bet per strategy per market, first qualifying minute."""
    bets, done, close, opn = [], set(), m["close"], m["close"] - 900
    for i, (t, ya, yb, ya_lo, yb_hi) in enumerate(sorted(cs)):
        tau = (close - t) / 60; since = t - opn
        if tau <= 0.25: continue
        fy = None
        if cb is not None and cb.get(t):
            sg = sigma(cb, t)
            if sg: fy = fair_up(cb[t], m["strike"], tau, sg)
        for side, ask in (("yes", ya), ("no", round(1 - yb, 4))):
            if not 0.005 <= ask <= 0.995: continue
            fair = None if fy is None else (fy if side == "yes" else 1 - fy)
            cost = ask * (1 + 0.07 * (1 - ask)); cands = []
            if fair is not None and 1 <= tau <= 14:
                if fair - cost >= 0.05: cands.append("Model edge ≥5%")
                if fair - cost >= 0.10: cands.append("Model edge ≥10%")
            if tau <= 3 and 0.85 <= ask <= 0.97: cands.append("Late favorite (85–97¢)")
            if tau >= 2 and ask <= 0.10: cands.append("Longshot (≤10¢)")
            if side == "yes" and 13 <= tau <= 14: cands.append("Baseline: buy YES")
            if series == "KXBTC15M" and side == "no" and 0.20 <= ask <= 0.35 and 120 <= since <= 180:
                cands.append("Your rule: DOWN 20–35¢ @2–3m, +20% TP")
            for st in cands:
                if st in done: continue
                done.add(st); n = int(1 / ask); c = round(ask * n + fee(n, ask), 4)
                win = m["result"] == side; payout = n * 1.0 if win else 0.0; exit_ = None
                if st.startswith("Your rule"):          # take profit at +20% on the NO bid
                    tgt = round(ask * 1.2, 4)
                    for (t2, _, _, ya_lo2, _) in sorted(cs)[i + 1:]:
                        if 1 - ya_lo2 >= tgt and (close - t2) / 60 > 0.25:
                            payout = n * tgt - fee(n, tgt); exit_ = t2; break
                bets.append({"time": datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "strategy": st, "market_type": "Crypto" if series in CRYPTO else "Index / FX / rates",
                             "series": series, "ticker": m["ticker"], "side": side, "price": ask, "contracts": n,
                             "cost": c, "status": "settled", "won": int(payout > c) if exit_ else int(win),
                             "payout": round(payout, 4), "pnl": round(payout - c, 4),
                             "model_fair": None if fair is None else round(fair, 4), "minutes_left": round(tau, 2),
                             "source": "rebuilt from Kalshi 1-min candles"})
    return bets

if __name__ == "__main__":
    now = time.time(); allb = []; stats = {}
    for series in list(CRYPTO) + OTHER:
        ms = markets(series)
        with ThreadPoolExecutor(10) as ex: cs = list(ex.map(lambda m: candles(series, m), ms))
        cb = coinbase(CRYPTO[series], int(START) - 7200, int(now)) if series in CRYPTO else None
        n0 = len(allb)
        for m, c in zip(ms, cs):
            if c: allb += simulate(series, m, c, cb)
        stats[series] = (len(ms), sum(1 for c in cs if c), len(allb) - n0)
        print(f"{series}: {stats[series][0]} markets, {stats[series][1]} with candles, {stats[series][2]} bets", flush=True)
    json.dump({"rows": allb, "stats": stats, "start": START, "end": now}, open(os.path.join(D, "kalshi_rebuild_bets.json"), "w"))
    print("total bets", len(allb))
