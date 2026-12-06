# Hill: backtest of the $500 theta-gang put-credit-spread plan

Information only, not financial advice. No orders are placed by anything in this repo.

## Verdict

**Do not fund this plan as written, and do not expect $100/week from $500.**

1. **The plan's rules contradict each other.** A $1-wide put spread whose short leg is 20-30 delta is worth about **$0.15-0.20**, not the required $0.30. Real data agrees: on 2026-12-03 the XLF Jan-15 54/53 put spread (short at 0.26 delta) settled at $0.55 - $0.39 = **$0.16**. To collect $0.30 you need a short strike near 40-45 delta. Run as written, the plan placed **1 trade in 10.8 years**.
2. **Once the rules are made consistent, it loses money.** The best case is perfect mid-price fills (E), which roughly breaks even. One cent of slippage per side is enough to make it lose (D). It lost money in most calendar years, including calm ones like 2017 and 2021.
3. **Even the most optimistic case is far from the goal.** G assumes perfect fills and premiums 30% richer than the calibrated model. It made **$0.95/week** on $500. Scaling that linearly to $100/week needs about **$50,000** at the same risk. Buy-and-hold SPY turned the same $500 into about $1,838 over the period, roughly $2.40/week, with no work.
4. **The $425 pause rule did its job.** In B it stopped trading after the first $75 drawdown (May 2017). Without it (C), the account fell about 88%.

The underlying math: a win nets about $7-9, a stop costs about $16-24, and you need to win about 70-75% of trades to break even. The model already prices in a volatility risk premium (modelled IV averaged about 20% above the volatility that followed on every ticker). On $0.15-0.20 credits, that edge is only about a cent or two per share, the same size as normal fills and fees.

## Results (2016-03-01 to 2026-12-04, $500 start, daily closes)

| Scenario | Trades | Win rate | Avg win | Avg loss | Net P&L | Net $/week | Max drawdown |
|---|---|---|---|---|---|---|---|
| A. plan as written | 1 | 100% | $19.09 | -$0.00 | $19 | $0.03 | -1% |
| B. repaired 25-delta (pause at $425) | 49 | 63% | $7.15 | -$18.81 | -$117 | -$0.21 | -30% |
| C. repaired, no pause | 125 | 61% | $7.12 | -$19.93 | -$435 | -$0.77 | -88% |
| D. C + $0.01 slippage | 185 | 65% | $8.02 | -$21.83 | -$426 | -$0.76 | -88% |
| E. C + perfect mid fills | 402 | 68% | $8.69 | -$19.11 | -$37 | -$0.07 | -49% |
| F. E + premium 15% richer | 367 | 70% | $8.75 | -$18.20 | $192 | $0.34 | -40% |
| G. E + premium 30% richer | 347 | 71% | $8.88 | -$16.11 | $531 | $0.95 | -24% |
| H. D + premium 30% richer | 324 | 65% | $7.71 | -$15.88 | -$144 | -$0.26 | -61% |
| I. 16-delta, no pause | 139 | 60% | $4.31 | -$13.90 | -$421 | -$0.75 | -85% |
| J. near-ATM 45-delta, credit>=0.30, no pause | 59 | 54% | $12.76 | -$32.24 | -$462 | -$0.82 | -94% |
| K. XLF only, $0.01 slip, no pause | 186 | 66% | $6.49 | -$16.90 | -$266 | -$0.47 | -56% |
| L. no 2x stop, no pause | 117 | 64% | $7.11 | -$23.17 | -$440 | -$0.78 | -90% |

**Fresh $500 every January 1** (removes path dependence: one bad year can't end the test):

| Year | B. repaired, pause | D. $0.01 slip | E. perfect fills | K. XLF only |
|---|---|---|---|---|
| 2016 | +$6 | +$51 | +$136 | +$25 |
| 2017 | -$123 | -$46 | +$28 | -$33 |
| 2018 | -$95 | -$152 | -$93 | -$114 |
| 2019 | -$88 | -$34 | -$13 | +$45 |
| 2020 | -$96 | -$120 | -$51 | -$68 |
| 2021 | -$117 | -$132 | -$74 | -$14 |
| 2022 | -$91 | -$102 | -$31 | -$63 |
| 2023 | -$88 | -$79 | +$40 | +$8 |
| 2024 | -$106 | -$81 | +$20 | +$27 |
| 2025 | -$37 | +$20 | +$49 | +$10 |
| 2026 | -$83 | -$123 | -$48 | -$90 |

## How the backtest works

- **Real data:** daily split-adjusted and raw prices for XLF, SLV, XLE, XLU, XOP, EWZ (plus SPY for scaling), and daily VIX, all pulled from Robinhood into `data/`.
- **Modelled data: the option prices.** There is no free history of option chains, so prices come from Black-Scholes with an implied-volatility proxy: `0.5 x VIX x ticker beta + 0.5 x 20-day realized vol x 1.10`, plus put skew. It was calibrated to the live XLF chain on 2026-12-04 (model ATM IV 23.8% vs. 21-24% quoted). Scenarios F, G and H stress the premium level up by 15% and 30%.
- **Rules (`hill/backtest.py: Config`):** monthly expiry 30-45 DTE; underlying priced $20-60 (raw, so pre-split XLE and XLU are excluded correctly); $1 wide; short strike nearest the target delta; at most 2 positions, or 1 with a ~18-delta short when VIX > 25; no entries after a 5-day drop of 5% or more; close at 50% profit (25% inside 25 DTE), at a 2x-credit stop, or at 21 DTE; pause at $425; at most one entry per day, choosing the best credit/width; total open risk never above equity.
- **Costs:** $0.02 per spread per side vs. model mid (the baseline), plus $0.04 per contract in regulatory fees. Robinhood charges no commission.
- **Known biases:**
  - Exits are checked on daily closes only, which misses intraday stops. That can help or hurt.
  - The IV proxy can't capture events specific to one ticker.
  - The skew is a single slope.
  - There is no early assignment, which is reasonable because positions close by 21 DTE.
  - It uses a small ETF universe.

Treat the numbers as directional, not as a forecast.

```
pip install pandas numpy
python -m hill.backtest --trades      # scenario table -> reports/results.json, trades.csv, equity_curve.csv
python -m hill.rules examples/xlf_2026-12-04.json   # check one live candidate against the rules
```

## Automation (80% rules / 20% discretion)

- `hill/rules.py`: the mechanical 80%. It gets a candidate's live quotes and returns pass or fail, the limit credit, the take-profit and stop buyback prices, and the close-by date.
- `hill/grok_bridge.py`: the discretionary 20%. It only runs if the rules pass, and it sends the candidate and the rule check to your Grok bot through xAI's API. Grok can veto a trade but can never approve one that failed the rules. Setup:
  - Set the environment variables `XAI_API_KEY` and `GROK_MODEL`.
  - Paste your bot's instructions into `hill/grok_system_prompt.txt`. A bot configured inside the Grok app isn't reachable through the API by itself.
- `playbook/daily_scan.md`: a prompt for a Claude scheduled task. It reads Robinhood quotes through the Robinhood connector (read-only), builds candidates, runs the rules and Grok, and posts a proposal for you to approve by hand. Robinhood's trade-approval setting stays on.

**Recommendation:** run the daily scan as **paper trading only** for at least 20 trades. Log the real mid you could have gotten against the fill you'd realistically get. The backtest says the fill quality decides everything. If your real fills come in at mid or better *and* real credits beat the model, rerun with `--slippage`/`iv_scale` set to what you saw before risking money.
