"""Backtest: buy DOWN on every new Polymarket BTC 15m Up/Down market at open,
fill at $0.50, stake = 0.5% of current bankroll, only when BTC price at the open
is below the 9-period SMA of 15m closes (Coinbase BTC-USD).

Outcomes come from Polymarket's own resolved markets (gamma API).
Usage: python3 down_below_ma9.py [days=90] [start_bankroll=1000]
"""
import json, sys, time, urllib.request, os, statistics as st

DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 90
BR0 = float(sys.argv[2]) if len(sys.argv) > 2 else 1000.0
FRAC = 0.005          # 0.5% of bankroll per trade
PRICE = 0.50          # entry price for DOWN
FEE_RATE = 0.05       # Polymarket feeSchedule on these markets (taker only, exponent 1)
CACHE = os.path.join(os.path.dirname(__file__), "cache")
os.makedirs(CACHE, exist_ok=True)

def get(url, tries=5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "backtest/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(url)

now = int(time.time()) // 900 * 900
end = now - 1800                    # last fully resolved window start
start = end - DAYS * 86400

# ---- BTC 15m candles (Coinbase) ----
candles = {}
s = start - 900 * 20
while s < end + 900:
    e = min(s + 900 * 299, end + 900)
    iso = lambda x: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(x))
    for t, lo, hi, op, cl, v in get(f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=900&start={iso(s)}&end={iso(e)}"):
        candles[t] = cl
    s = e
    time.sleep(0.15)

# ---- Polymarket outcomes ----
cache_f = os.path.join(CACHE, "btc15m_outcomes.json")
outcomes = json.load(open(cache_f)) if os.path.exists(cache_f) else {}
todo = [t for t in range(start, end + 1, 900) if str(t) not in outcomes]
for i in range(0, len(todo), 25):
    batch = todo[i:i + 25]
    q = "&".join(f"slug=btc-updown-15m-{t}" for t in batch)
    for ev in get(f"https://gamma-api.polymarket.com/events?{q}"):
        for m in ev.get("markets", []):
            if not m.get("closed"):
                continue
            names = json.loads(m["outcomes"]); px = list(map(float, json.loads(m["outcomePrices"])))
            if max(px) < 0.99:
                continue
            t = int(m["slug"].rsplit("-", 1)[1])
            outcomes[str(t)] = names[px.index(max(px))]
    if i % 500 == 0:
        json.dump(outcomes, open(cache_f, "w")); print(f"  fetched {i}/{len(todo)}", file=sys.stderr)
json.dump(outcomes, open(cache_f, "w"))

# ---- simulate ----
def run(use_filter, fee):
    br, peak, mdd = BR0, BR0, 0.0
    n = w = 0; curve = []
    for t in range(start, end + 1, 900):
        o = outcomes.get(str(t))
        closes = [candles.get(t - 900 * k) for k in range(1, 10)]   # 9 closed candles ending at t
        if o is None or None in closes:
            continue
        if use_filter and not (closes[0] < sum(closes) / 9):        # price at open < SMA9
            continue
        stake = br * FRAC
        shares = stake / PRICE
        cost = stake + (shares * FEE_RATE * PRICE * (1 - PRICE) if fee else 0)
        br += (shares if o == "Down" else 0) - cost
        n += 1; w += o == "Down"
        peak = max(peak, br); mdd = max(mdd, 1 - br / peak)
        curve.append(br)
    return dict(trades=n, wins=w, winrate=w / n if n else 0, final=br,
                ret=br / BR0 - 1, maxdd=mdd)

allm = [outcomes[str(t)] for t in range(start, end + 1, 900) if str(t) in outcomes]
print(f"\nPeriod: {time.strftime('%Y-%m-%d', time.gmtime(start))} -> {time.strftime('%Y-%m-%d %H:%M', time.gmtime(end+900))} UTC ({DAYS}d)")
print(f"Resolved BTC 15m markets found: {len(allm)}  | Down base rate: {allm.count('Down')/len(allm):.2%}")
print(f"Start bankroll ${BR0:,.0f}, stake {FRAC:.1%} of bankroll, DOWN filled @ ${PRICE}\n")
print(f"{'variant':38s}{'trades':>7}{'win%':>8}{'final $':>11}{'return':>9}{'maxDD':>8}")
for label, f, fee in [("Below 9MA, no fee (maker @0.50)", True, False),
                      ("Below 9MA, taker fee", True, True),
                      ("No filter (every market), no fee", False, False),
                      ("No filter, taker fee", False, True)]:
    r = run(f, fee)
    print(f"{label:38s}{r['trades']:>7}{r['winrate']:>8.2%}{r['final']:>11,.2f}{r['ret']:>9.2%}{r['maxdd']:>8.2%}")
