"""Alpha Funded forward test: 5 paper 50K accounts, run one finished trading day.

Same inputs as forward/run_day.py (Robinhood NDX 5-minute warm-up bars plus the day's 1-minute
bars). The real bot trades the day on the simulated broker with max 2 trades a day; the day's
profit per contract is then applied to five paper Alpha Funded 50K accounts.

Rules modeled (challenge from the Dec 2026 offer; funded stage assumed, see alpha_lab.py):
  * challenge: +$4,000 target, at least 3 trading days, no consistency rule
  * static max loss: balance may never fall to $45,000 (both stages)
  * daily loss limit $1,500: a day losing that much fails the account
  * funded: every 10 funded trading days, all profit is paid out (min $500) at a 100% split,
    and the balance goes back to $50,000
  * size: 1 MNQ, 2 MNQ on an account after its first payout
  * a failed account is re-bought the next trading day for $289 + $72 (100% split add-on)
Paper only: nothing here places real orders.

    python forward/run_alpha_day.py --state prev_snapshot.json --out out_dir FILE.json [...]
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_day import read_bars, trade_day   # noqa: E402

START, MAX_LOSS, TARGET, DLL, MIN_DAYS, EVERY, MIN_PAY = 50000.0, 5000.0, 4000.0, 1500.0, 3, 10, 500.0
REBUY = 289.0 + 72.0
INITIAL = dict(challenges=4 * 289.0, free_challenges=1, addons=5 * 72.0)   # $1,516 paid on day one
N = 5


def fresh_state():
    return dict(days_run=0, accounts=[dict(id=f"a{i}", name=f"Alpha {i}", phase="Challenge", balance=START, peak=START,
                                           days=0, since=0, contracts=1, paid=0.0, payouts=0, resets=0, fees=0.0,
                                           restart=False, passed_on=None) for i in range(1, N + 1)])


def apply_day(state, day, pnl1):
    """Advance every account by one day given the bot's net $ for 1 MNQ. Returns (state, ledger)."""
    ledger = []
    for a in state["accounts"]:
        if a["phase"] == "Failed" and a["restart"]:
            a.update(phase="Challenge", balance=START, peak=START, days=0, since=0, contracts=1, restart=False, passed_on=None)
            a["resets"] += 1
            a["fees"] += REBUY
            ledger.append(dict(date=day, account=a["name"], kind="Re-buy challenge + add-on", amount=-REBUY))
        if a["phase"] not in ("Challenge", "Funded"):
            continue
        x = round(pnl1 * a["contracts"], 2)
        a["balance"] = round(a["balance"] + x, 2)
        a["peak"] = max(a["peak"], a["balance"])
        if a["balance"] <= START - MAX_LOSS or x <= -DLL:
            a.update(phase="Failed", restart=True)
            ledger.append(dict(date=day, account=a["name"], kind="Failed (max loss)" if x > -DLL else "Failed (daily loss limit)", amount=0.0))
            continue
        if a["phase"] == "Challenge":
            a["days"] += 1
            if a["balance"] - START >= TARGET and a["days"] >= MIN_DAYS:
                a.update(phase="Funded", balance=START, peak=START, since=0, passed_on=day)
                ledger.append(dict(date=day, account=a["name"], kind="Passed challenge", amount=0.0))
        else:
            a["since"] += 1
            profit = round(a["balance"] - START, 2)
            if a["since"] >= EVERY and profit >= MIN_PAY:
                a["balance"], a["peak"], a["since"] = START, START, 0
                a["paid"] = round(a["paid"] + profit, 2)
                a["payouts"] += 1
                a["contracts"] = 2
                ledger.append(dict(date=day, account=a["name"], kind="Payout (100% split)", amount=profit))
    state["days_run"] += 1
    return state, ledger


def totals(state):
    acc = state["accounts"]
    initial = INITIAL["challenges"] + INITIAL["addons"]
    cost = initial + sum(a["fees"] for a in acc)
    paid = sum(a["paid"] for a in acc)
    open_funded = sum(max(a["balance"] - START, 0) for a in acc if a["phase"] == "Funded")
    return dict(initial=initial, cost=round(cost, 2), paid=round(paid, 2), net=round(paid - cost, 2),
                open_funded=round(open_funded, 2), roi=round((paid - cost) / cost, 4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state")
    ap.add_argument("--out", required=True)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    files = [p for f in a.files for p in glob.glob(f)]
    five, minutes = read_bars(files)
    if minutes.empty:
        sys.exit("no minute bars found")
    day = max(minutes.index.date)
    n = (minutes.index.date == day).sum()
    if n < 380:
        sys.exit(f"{day}: only {n} minute bars; not a full session, nothing written")
    if (five.index.date < day).sum() < 150:
        sys.exit("not enough 5-minute warm-up bars before the day")
    state = None
    if a.state and os.path.exists(a.state):
        doc = json.load(open(a.state))
        doc = doc.get("data", doc)
        state = doc.get("state")
        if isinstance(state, str):
            state = json.loads(state)
        if doc.get("date") == day.isoformat():
            sys.exit(f"{day} already recorded; nothing written")
    state = state or fresh_state()
    pnl, trades, left = trade_day(five, minutes, day, max_trades=2)
    state, ledger = apply_day(state, day.isoformat(), pnl)
    ds = day.isoformat()
    t = totals(state)
    writes = [dict(op="set", collection="data/alpha/days", doc_id=ds,
                   data=dict(date=ds, pnl=pnl, trades=len(trades), detail=json.dumps(trades), leftover=left)),
              dict(op="set", collection="data/alpha/snapshots", doc_id=ds,
                   data=dict(date=ds, day_number=state["days_run"], accounts=json.dumps(state["accounts"]),
                             state=json.dumps(state), **t))]
    for i, e in enumerate(ledger):
        writes.append(dict(op="set", collection="data/alpha/ledger", doc_id=f"{ds}-{i:02d}", data=e))
    os.makedirs(a.out, exist_ok=True)
    for w in writes:
        f = os.path.abspath(os.path.join(a.out, f"{w['collection'].replace('/', '_')}__{w['doc_id']}.json"))
        json.dump(w.pop("data"), open(f, "w"))
        w["file_path"] = f
    p = os.path.abspath(os.path.join(a.out, "alpha-writes.json"))
    json.dump(writes, open(p, "w"), indent=1)
    print(json.dumps(dict(date=ds, day_number=state["days_run"], pnl_per_contract=pnl, trades=len(trades), leftover=left,
                          ledger=ledger, phases=[x["phase"] for x in state["accounts"]], **t, write_file=p)))


if __name__ == "__main__":
    main()
