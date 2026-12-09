# Daily scan: prompt for a Claude scheduled task (paper mode)

Run on weekdays about 30 minutes after the open, and again about 30 minutes before the close.

1. **Read only.** Use the Robinhood connector's read tools: get_equity_quotes, get_index_quotes (VIX), get_option_chains, get_option_instruments and get_option_quotes. Never call place_option_order.
2. **Manage open positions first.** Positions are listed in `paper/positions.csv`. For each one, quote both legs and compute the buyback at mid + $0.01. Flag it **CLOSE** if any of these is true:
   - buyback <= take_profit_buyback
   - buyback >= stop_buyback
   - DTE <= 21
3. **Look for new candidates.** For each of XLF, SLV, XLE, XLU, XOP and EWZ priced $20-60:
   - Pick the monthly expiry 30-45 DTE away.
   - Choose the put closest to 0.25 delta (0.18 if VIX > 25) and the put $1 below it.
   - Write the candidate JSON in the format of `examples/xlf_2026-12-04.json`.
   - Run `python -m hill.rules <file>`. If it passes, run `python -m hill.grok_bridge <file>`.
4. **Report one proposal at most.** Give ticker, strikes, expiry, limit credit, max loss, the TP and stop prices, and Grok's verdict, then wait for the human. Log every candidate, including rejects, to `paper/scan_log.csv` with the mid, the natural price and the rule result.
5. **Paper fills.** Treat a proposal you approve as filled at mid - $0.01 and record it in `paper/positions.csv`.

## Cash-secured put variant

Same steps, with these changes:
- Choose the put closest to 0.30 delta, with no long leg.
- Build the candidate fields listed in `hill.rules.check_csp`, then call `check_csp`.
- Only propose a put if the cash covers 100 x strike.
- If a put is assigned, propose covered calls at 0.30 delta with the strike at or above the net cost basis.
