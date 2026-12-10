# Daily run: Turtle System 1 on IBIT / BITI

Runs every US trading day at about 3:40 PM ET. The script decides; the agent only gathers
inputs and places exactly the orders the script prints. Account: Robinhood **578636086**
("MCP"). Trade **only IBIT and BITI**. Never touch any other position in the account
(for example the QQQ option spreads).

## Steps

1. **Repo.** `cd` into the Hill checkout (clone `https://github.com/christionk9-del/Hill` if absent),
   then `git fetch origin claude/affectionate-gauss-s9frww && git checkout claude/affectionate-gauss-s9frww && git pull`.
2. **Market check.** `TZ=America/New_York date`. If it is not a weekday between 3:30 and 3:58 PM ET,
   log "skip: outside window", commit, push, stop.
3. **Gather inputs** with the Robinhood tools (account_number `578636086`):
   - `get_portfolio` → `buying_power.buying_power`
   - `get_equity_positions` → quantity of IBIT and BITI (0 if absent)
   - `get_equity_quotes(["IBIT","BITI"])` → each `last_trade_price`, IBIT `venue_last_trade_time`,
     and IBIT `close.price` (official previous close)
   - `get_equity_historicals(symbols=["IBIT"], interval="day", start_time=<today minus 50 days>)`
4. **Write** `strategy/inputs/<YYYY-MM-DD>.json`. Copy the bars **exactly** as returned (keep the
   Robinhood field names `begins_at`, `open_price`, `high_price`, `low_price`, `close_price`):
   ```json
   {"now": "<current time, ISO 8601 with offset>",
    "ibit_quote_time": "<IBIT venue_last_trade_time>",
    "ibit_price": <IBIT last_trade_price>, "biti_price": <BITI last_trade_price>,
    "ibit_previous_close": <IBIT close.price>,
    "buying_power": <buying_power>,
    "positions": {"IBIT": <qty>, "BITI": <qty>},
    "bars": [ ...bars from get_equity_historicals... ]}
   ```
5. **Decide.** `cd strategy && python3 turtle_live.py inputs/<date>.json --state state.json`
   - `action: "halt"` or `"skip"`: place nothing. Log the reason, commit, push, notify, stop.
   - `action: "none"`: place nothing; continue to step 7.
   - `action: "trade"`: continue to step 6.
6. **Orders**, in the order printed (sells first if both appear). For each:
   - `review_equity_order` with `account_number 578636086`, the printed `symbol` and `side`,
     `type "market"`, `time_in_force "gfd"`, `market_hours "regular_hours"`, and exactly the
     printed `dollar_amount` (buys) or `quantity` (sells).
   - If the review returns any `order_checks` alert or error: do not place it. Stop, log, notify.
   - Otherwise `place_equity_order` with the same fields and `ref_id "turtle-<date>-<n>"`.
     Retry a transport failure with the same `ref_id`.
   - Afterwards confirm with `get_equity_orders(account_number, created_at_gte=<today>)`.
7. **State.** Only if every printed order was placed (or there were none):
   `mv state.pending.json state.json`. If any order failed, leave `state.json` unchanged and
   delete `state.pending.json`.
8. **Log** one row in `strategy/log.md`: date, IBIT price, equity, action, orders, the script's
   `events`. Commit `strategy/` and push to `claude/affectionate-gauss-s9frww`.
9. **Report** a short summary. If the script printed any `signals` (a pyramid add or entry it could
   not fully fund), quote each one in full at the top of the summary. Send a push notification when
   an order was placed, when there are `signals`, or on a halt or error.

## Pyramiding and funding signals
- Each 0.5N move in the trade's favour since the last add triggers one more unit (max 4).
- If there is spare cash, the add is bought. If cash covers only part, the part is bought and a
  `signal` says how much more to deposit. If there is no cash, nothing is bought, a `signal` says
  how much to deposit, and the add stays pending: it fires on the next run that has the money.
- `--enter long|short` is a one-time manual entry into a trend already under way. Use it only
  when the user asks for it in their own words.

## Rules the agent must not change
- No orders other than those printed by `turtle_live.py`. No other symbols, accounts, or order types.
- Do not edit `turtle_live.py` or `state.json` by hand. A halt needs the user.
- Sizing: strategy equity = buying power + IBIT/BITI value, capped at `config.json`
  `capital_cap` (+ the strategy's realized P&L) so other cash in the account is not used.
  When the user adds money for the strategy, they raise `capital_cap`; the Friday rebalance
  then resizes an open position. Change `capital_cap` only when the user asks.
