"""Live Turtle System 1 on IBIT (long) / BITI (short side), Robinhood MCP account.

Rules (decided once per trading day, ~3:45 PM ET, using the live IBIT price):
  - Channels from the last 20 completed daily IBIT bars (today excluded).
  - N = 20-day average true range of IBIT (simple mean).
  - Flat: IBIT price > 20-day high -> go LONG (buy IBIT).
          IBIT price < 20-day low  -> go SHORT (buy BITI, the -1x bitcoin ETF).
  - Long exit:  price <= max(10-day low, stop).   Short exit: price >= min(10-day high, stop).
  - Stop = 2N from the latest entry, in IBIT price terms.
  - Add a unit each 0.5N move in favour, max 4 units.
  - Unit = 1% of strategy equity / (N / price). Total exposure capped at equity (no leverage).
  - No new entry on a day with an exit.
  - Weekly rebalance (each Friday, or the first run 8+ days after the last one): resize the open position
    to units x 1% of current equity / (N at entry / price), so added money is put to work at the
    entry's risk sizing. Trades under $1 skipped.
Strategy equity = account buying power + IBIT/BITI market value (other holdings are ignored),
capped at config.json "capital_cap" + the strategy's realized P&L, so other cash in the
account is not swept in. Raise capital_cap when adding money for the strategy.

Usage: python3 turtle_live.py inputs.json [--state state.json] [--dry-run]
Prints a JSON decision: {"action": ..., "orders": [...], ...}. Without --dry-run also writes
state.pending.json; the caller renames it to state.json only after every order is accepted.
"""
import argparse, json, os, sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

RISK, MAX_UNITS, MIN_ORDER = 0.01, 4, 1.00
ET = ZoneInfo("America/New_York")
EMPTY = {"side": 0, "units": 0, "stop": None, "last_add": None, "entry_date": None,
         "last_rebalance": None, "n_entry": None}


def rebalance_due(last, today):
    if not last:
        return True
    last = date.fromisoformat(last)
    this_monday = today - timedelta(days=today.weekday())
    # Fridays (once per week), or the first run 8+ days later if a Friday was missed (holiday)
    return (today.weekday() == 4 and last < this_monday) or (today - last).days >= 8


def fail(msg):
    print(json.dumps({"action": "halt", "reason": msg, "orders": [], "events": [f"HALT: {msg}"]}, indent=2)); sys.exit(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs"); ap.add_argument("--state", default="state.json")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--add-units", type=int, default=0,
                    help="one-time manual pyramid add of this many units to the open position (user request)")
    ap.add_argument("--enter", choices=["long", "short"],
                    help="one-time manual entry into a trend already under way (only when flat); "
                         "the trend must still be valid: no exit signal at today's price")
    a = ap.parse_args()
    inp = json.load(open(a.inputs))
    try:
        st = {**EMPTY, **json.load(open(a.state))}
    except FileNotFoundError:
        st = dict(EMPTY)

    now = datetime.fromisoformat(inp["now"]).astimezone(ET)
    today = now.date()
    # --- market must be open: quote must be from today's regular session, within 30 min
    qt = datetime.fromisoformat(inp["ibit_quote_time"].replace("Z", "+00:00")).astimezone(ET)
    if qt.date() != today or (now - qt) > timedelta(minutes=30) or not (9 * 60 + 30 <= qt.hour * 60 + qt.minute < 16 * 60):
        msg = f"no live regular-session IBIT quote (quote time {qt})"
        print(json.dumps({"action": "skip", "reason": msg, "orders": [], "events": [f"SKIP: {msg}"]}, indent=2)); return

    # --- validate bars
    # accept Robinhood get_equity_historicals field names as-is
    bars = [{"date": b.get("date") or b["begins_at"],
             **{k: b.get(k, b.get(f"{k}_price")) for k in ("open", "high", "low", "close")}}
            for b in inp["bars"] if not b.get("interpolated")]
    bars = sorted(bars, key=lambda b: b["date"])
    bars = [b for b in bars if date.fromisoformat(b["date"][:10]) < today]
    if len(bars) < 21: fail(f"need >= 21 completed daily bars, got {len(bars)}")
    for b in bars:
        o, h, l, c = (float(b[k]) for k in ("open", "high", "low", "close"))
        if not (h >= max(o, c) and l <= min(o, c) and l > 0): fail(f"bad bar {b}")
    last_bar = date.fromisoformat(bars[-1]["date"][:10])
    if "ibit_previous_close" in inp and abs(float(bars[-1]["close"]) / float(inp["ibit_previous_close"]) - 1) > 0.005:
        fail(f"last bar close {bars[-1]['close']} does not match official previous close {inp['ibit_previous_close']}")
    if (today - last_bar).days > 5: fail(f"latest completed bar {last_bar} is stale")
    H = [float(b["high"]) for b in bars]; L = [float(b["low"]) for b in bars]; C = [float(b["close"]) for b in bars]
    tr = [max(H[i] - L[i], abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1])) for i in range(1, len(bars))]
    N = sum(tr[-20:]) / 20
    hi20, lo20, hi10, lo10 = max(H[-20:]), min(L[-20:]), max(H[-10:]), min(L[-10:])

    px = float(inp["ibit_price"]); bpx = float(inp["biti_price"])
    sh_i = float(inp["positions"].get("IBIT", 0)); sh_b = float(inp["positions"].get("BITI", 0))
    bp = float(inp["buying_power"])
    val_i, val_b = sh_i * px, sh_b * bpx
    equity = bp + val_i + val_b
    try:
        cap = json.load(open(os.path.join(os.path.dirname(os.path.abspath(a.state)), "config.json"))).get("capital_cap")
    except FileNotFoundError:
        cap = None
    if cap is not None and equity > float(cap) + st.get("realized_pnl", 0):
        # Only count this strategy's money: its positions plus cash up to the cap (+ its own realized P&L).
        equity = float(cap) + st.get("realized_pnl", 0)
        bp = max(0.0, min(bp, equity - val_i - val_b))
    unit = RISK * equity / (N / px)  # dollars per unit

    # --- reconcile state with broker positions (dust under $1 tolerated)
    held = 1 if val_i >= MIN_ORDER else -1 if val_b >= MIN_ORDER else 0
    if held != st["side"] or (val_i >= MIN_ORDER and val_b >= MIN_ORDER):
        fail(f"state side {st['side']} does not match broker (IBIT ${val_i:.2f}, BITI ${val_b:.2f}); fix manually")

    orders, events, signals = [], [], []
    side = st["side"]
    sym = "IBIT" if side > 0 else "BITI"
    cur_val = val_i if side > 0 else val_b
    cur_sh = sh_i if side > 0 else sh_b
    exited = False

    if side != 0:
        if side > 0 and px <= max(st["stop"], lo10):
            events.append(f"EXIT LONG: IBIT {px:.2f} <= max(stop {st['stop']:.2f}, 10d low {lo10:.2f})")
            orders.append({"symbol": "IBIT", "side": "sell", "quantity": f"{sh_i:.6f}"})
            exited = True
        elif side < 0 and px >= min(st["stop"], hi10):
            events.append(f"EXIT SHORT: IBIT {px:.2f} >= min(stop {st['stop']:.2f}, 10d high {hi10:.2f})")
            orders.append({"symbol": "BITI", "side": "sell", "quantity": f"{sh_b:.6f}"})
            exited = True
        if exited:
            cost = st.get("cost_basis", 0.0)
            st = {**EMPTY, "last_rebalance": st["last_rebalance"],
                  "realized_pnl": round(st.get("realized_pnl", 0) + cur_val - cost, 2)}
        else:
            adds = 0
            if a.add_units:
                if st["units"] + a.add_units > MAX_UNITS:
                    fail(f"manual add of {a.add_units} unit(s) would exceed {MAX_UNITS} units (have {st['units']})")
                adds = a.add_units
                events.append(f"MANUAL ADD of {adds} unit(s) (requested by user)")
            while not a.add_units and st["units"] + adds < MAX_UNITS and (px - (st["last_add"] + side * 0.5 * N * (adds + 1))) * side >= 0:
                adds += 1
            budget = min(bp * 0.99, equity - cur_val)
            if adds:
                amt = min(adds * unit, budget)
                want = adds * unit
                if amt >= MIN_ORDER:
                    events.append(f"ADD {adds} unit(s) {sym} ${amt:.2f} (IBIT {px:.2f}"
                                  + (", manual)" if a.add_units else f" moved >= 0.5N past {st['last_add']:.2f})"))
                    orders.append({"symbol": sym, "side": "buy", "dollar_amount": f"{amt:.2f}"})
                    st["cost_basis"] = st.get("cost_basis", 0.0) + amt
                    st["units"] += adds; st["last_add"] = px; st["stop"] = px - side * 2 * N
                    if want - amt >= MIN_ORDER:
                        signals.append(f"PYRAMID ADD only partly funded: bought ${amt:.2f} of ${want:.2f} {sym}. "
                                       f"Deposit ~${want - amt:.2f} and raise capital_cap to top it up at the next Friday rebalance.")
                else:
                    signals.append(f"PYRAMID ADD SIGNAL: add {adds} unit(s) = ${want:.2f} of {sym} (IBIT {px:.2f} moved >= 0.5N "
                                   f"past {st['last_add']:.2f}) but no spare cash (buying power ${bp:.2f}). Deposit ~${want:.2f} and "
                                   f"raise capital_cap; the add stays pending and fires on the next run with funds.")
            if not orders and rebalance_due(st["last_rebalance"], today):
                n_entry = st.get("n_entry") or N
                target = min(st["units"] * RISK * equity / (n_entry / px), equity)
                diff = target - cur_val
                if diff >= MIN_ORDER:
                    amt = min(diff, bp * 0.99)
                    if amt >= MIN_ORDER:
                        orders.append({"symbol": sym, "side": "buy", "dollar_amount": f"{amt:.2f}"})
                        st["cost_basis"] = st.get("cost_basis", 0.0) + amt
                elif diff <= -MIN_ORDER:
                    q = min(cur_sh, -diff / (px if side > 0 else bpx))
                    orders.append({"symbol": sym, "side": "sell", "quantity": f"{q:.6f}"})
                    # realize the trimmed slice's P&L, keep cost basis of the remainder
                    frac = q / cur_sh if cur_sh else 0
                    st["realized_pnl"] = round(st.get("realized_pnl", 0) + frac * (cur_val - st.get("cost_basis", 0.0)), 2)
                    st["cost_basis"] = st.get("cost_basis", 0.0) * (1 - frac)
                events.append(f"WEEKLY REBALANCE {sym}: {st['units']} unit(s) target ${target:.2f}, held ${cur_val:.2f}"
                              + ("" if orders else " (no trade, under $1)"))
                st["last_rebalance"] = today.isoformat()

    if st["side"] == 0 and not exited:
        new = 1 if px > hi20 else -1 if px < lo20 else 0
        if a.enter and not new:
            want_side = 1 if a.enter == "long" else -1
            # still a valid trend: today's price has not hit that side's 10-day exit
            if (want_side < 0 and px < hi10) or (want_side > 0 and px > lo10):
                new = want_side
                events.append(f"MANUAL ENTRY {a.enter.upper()} into existing trend (requested by user)")
            else:
                fail(f"manual {a.enter} entry refused: IBIT {px:.2f} is past the 10-day exit level")
        if new:
            s2 = "IBIT" if new > 0 else "BITI"
            amt = min(unit, equity, bp * 0.99)
            if amt < MIN_ORDER:
                signals.append(f"ENTRY SIGNAL {'LONG IBIT' if new > 0 else 'SHORT (buy BITI)'} at IBIT {px:.2f} but no spare cash "
                               f"(buying power ${bp:.2f}). Deposit ~${unit:.2f} to take it.")
            if amt >= MIN_ORDER:
                why = ("manual entry, 10-day exit not hit" if a.enter else
                       f"IBIT {px:.2f} {'>' if new > 0 else '<'} 20d {'high' if new > 0 else 'low'} {hi20 if new > 0 else lo20:.2f}")
                events.append(f"ENTER {'LONG' if new > 0 else 'SHORT'} ({why}); buy {s2} ${amt:.2f}")
                orders.append({"symbol": s2, "side": "buy", "dollar_amount": f"{amt:.2f}"})
                st.update(side=new, units=1, last_add=px, stop=px - new * 2 * N, cost_basis=amt,
                          entry_date=today.isoformat(), last_rebalance=today.isoformat(), n_entry=N)

    out = {"action": "trade" if orders else "none", "orders": orders, "events": events or ["no signal"],
           "signals": signals,
           "levels": {"ibit_price": px, "N": round(N, 4), "hi20": hi20, "lo20": lo20, "hi10": hi10, "lo10": lo10,
                      "stop": st["stop"], "next_add": (st["last_add"] + st["side"] * 0.5 * N) if st["side"] and st["units"] < MAX_UNITS else None},
           "equity": round(equity, 2), "unit_dollars": round(unit, 2), "state_after": st}
    print(json.dumps(out, indent=2))
    if not a.dry_run:
        json.dump(st, open(a.state.replace("state.json", "state.pending.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
