"""Replay turtle_live.py over IBIT/BITI history to check the live logic end to end.
Each trading day: price = that day's close, orders filled at close, deposits optional."""
import json, subprocess, sys, os, tempfile, csv
from datetime import datetime
def load(f): return list(csv.DictReader(open(f)))
ib = load(sys.argv[1]); bi = {r["date"][:10]: float(r["close"]) for r in load(sys.argv[2])}
start = sys.argv[3]; deposit_weekly = float(sys.argv[4]) if len(sys.argv) > 4 else 0
d = tempfile.mkdtemp(); state = os.path.join(d, "state.json")
cash, pos, deposited, trades = 100.0, {"IBIT": 0.0, "BITI": 0.0}, 100.0, 0
last_week = None
for i, r in enumerate(ib):
    day = r["date"][:10]
    if day < start: continue
    px, bpx = float(r["close"]), bi[day]
    wk = datetime.fromisoformat(day).isocalendar()[1]
    if deposit_weekly and last_week is not None and wk != last_week:
        cash += deposit_weekly; deposited += deposit_weekly
    last_week = wk
    from zoneinfo import ZoneInfo
    et = ZoneInfo("America/New_York")
    inp = {"now": datetime.fromisoformat(f"{day}T15:45:00").replace(tzinfo=et).isoformat(),
           "ibit_quote_time": datetime.fromisoformat(f"{day}T15:44:00").replace(tzinfo=et).isoformat(),
           "ibit_price": px, "biti_price": bpx, "buying_power": cash, "positions": pos,
           "bars": [{"date": b["date"], "open": b["open"], "high": b["high"], "low": b["low"], "close": b["close"]} for b in ib[max(0, i-40):i]]}
    f = os.path.join(d, "in.json"); json.dump(inp, open(f, "w"))
    p = subprocess.run([sys.executable, "turtle_live.py", f, "--state", state], capture_output=True, text=True)
    out = json.loads(p.stdout)
    if out["action"] == "halt": print(day, "HALT", out["reason"]); break
    for o in out["orders"]:
        price = px if o["symbol"] == "IBIT" else bpx
        if o["side"] == "buy":
            amt = float(o["dollar_amount"]); cash -= amt; pos[o["symbol"]] += amt / price
        else:
            q = float(o["quantity"]); cash += q * price; pos[o["symbol"]] -= q
            if pos[o["symbol"]] < 1e-6: pos[o["symbol"]] = 0.0
        trades += 1
    for e in out["events"]:
        if e != "no signal": print(day, e)
    if out["action"] != "halt": os.replace(os.path.join(d, "state.pending.json"), state)
eq = cash + pos["IBIT"] * px + pos["BITI"] * bpx
print(f"\nend equity ${eq:.2f} on ${deposited:.2f} deposited ({(eq/deposited-1)*100:.1f}%), orders {trades}")
