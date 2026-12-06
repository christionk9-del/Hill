"""Maker-only version of down_below_ma9.py.

Places a resting bid for DOWN at $0.50 at each BTC 15m market open (only when BTC < 9 SMA
on 15m). A trade counts only if Polymarket's minute price history for DOWN shows the
price reaching the bid within the first W minutes:
  - "touch":   DOWN price <= 0.50  (optimistic: assumes you're at the front of the queue)
  - "through": DOWN price <= 0.49  (conservative: price traded through your level)
Maker fills pay no fee. Reuses cache/btc15m_outcomes.json from down_below_ma9.py.
Usage: python3 maker_fill_test.py [days=90]
"""
import json, sys, time, os, urllib.request
from concurrent.futures import ThreadPoolExecutor

DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 90
BR0, FRAC, PRICE = 1000.0, 0.005, 0.50
D = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(D, "cache")

def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bt/1.0"}), timeout=30) as r:
                return json.load(r)
        except Exception:
            time.sleep(1.5 * (i + 1))
    return None

outcomes = json.load(open(os.path.join(CACHE, "btc15m_outcomes.json")))
end = int(time.time()) // 900 * 900 - 1800; start = end - DAYS * 86400
ts = [t for t in range(start, end + 1, 900) if str(t) in outcomes]

# DOWN token ids
tf = os.path.join(CACHE, "btc15m_down_tokens.json")
tok = json.load(open(tf)) if os.path.exists(tf) else {}
need = [t for t in ts if str(t) not in tok]
def fetch_tokens(batch):
    out = {}
    for ev in get("https://gamma-api.polymarket.com/events?" + "&".join(f"slug=btc-updown-15m-{t}" for t in batch)) or []:
        for m in ev.get("markets", []):
            names, ids = json.loads(m["outcomes"]), json.loads(m["clobTokenIds"])
            out[m["slug"].rsplit("-", 1)[1]] = ids[names.index("Down")]
    return out
with ThreadPoolExecutor(8) as ex:
    for r in ex.map(fetch_tokens, [need[i:i+25] for i in range(0, len(need), 25)]): tok.update(r)
json.dump(tok, open(tf, "w"))

# minute price history around each open
hf = os.path.join(CACHE, "btc15m_down_hist.json")
hist = json.load(open(hf)) if os.path.exists(hf) else {}
need = [t for t in ts if str(t) in tok and str(t) not in hist]
def fetch_hist(t):
    r = get(f"https://clob.polymarket.com/prices-history?market={tok[str(t)]}&startTs={t-180}&endTs={t+900}&fidelity=1")
    return t, (r or {}).get("history")
with ThreadPoolExecutor(12) as ex:
    for i, (t, h) in enumerate(ex.map(fetch_hist, need)):
        if h is not None: hist[str(t)] = [[x["t"], x["p"]] for x in h]
        if i % 1000 == 0: print(f"  history {i}/{len(need)}", file=sys.stderr); json.dump(hist, open(hf, "w"))
json.dump(hist, open(hf, "w"))

# BTC 15m closes (Coinbase) for the 9 SMA filter
candles = {}; s = start - 900 * 20
iso = lambda x: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(x))
while s < end + 900:
    e = min(s + 900 * 299, end + 900)
    for row in get(f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=900&start={iso(s)}&end={iso(e)}") or []:
        candles[row[0]] = row[4]
    s = e

def sim(level, window_min):
    br, peak, mdd = BR0, BR0, 0.0; elig = n = w = 0
    for t in ts:
        cl = [candles.get(t - 900 * k) for k in range(1, 10)]
        h = hist.get(str(t))
        if None in cl or not h or not cl[0] < sum(cl) / 9: continue
        elig += 1
        if not any(t <= ht <= t + 60 * window_min and p <= level for ht, p in h): continue
        stake = br * FRAC; win = outcomes[str(t)] == "Down"
        br += (stake / PRICE if win else 0) - stake
        n += 1; w += win; peak = max(peak, br); mdd = max(mdd, 1 - br / peak)
    return elig, n, w, br, mdd

print(f"\nPeriod {iso(start)[:10]} -> {iso(end+900)[:16]} UTC | markets with price history: {len(hist)}")
print("Bid DOWN @ $0.50 (maker, no fee) at open, only when BTC < 9 SMA. 0.5% of bankroll, $1,000 start.\n")
print(f"{'fill rule':22s}{'window':>8}{'fill rate':>11}{'fills':>7}{'win%':>8}{'final $':>10}{'return':>9}{'maxDD':>8}")
for name, lvl in [("touch  (<= 0.50)", 0.50), ("through (<= 0.49)", 0.49)]:
    for wm in (1, 2, 5, 14):
        elig, n, w, br, mdd = sim(lvl, wm)
        print(f"{name:22s}{wm:>6}m{n/elig:>11.1%}{n:>7}{(w/n if n else 0):>8.2%}{br:>10,.2f}{br/BR0-1:>9.2%}{mdd:>8.2%}")
