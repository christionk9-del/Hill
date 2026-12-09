# Hill: backtests of the $500 theta-gang plan (put spreads, call spreads, cash-secured puts)

Information only, not financial advice. No orders are placed by anything in this repo.

## Verdict

**Do not fund this plan as written, and do not expect $100/week from $500.**

1. **The plan's rules contradict each other.** A $1-wide put spread whose short leg is 20-30 delta is worth about **$0.15-0.20**, not the required $0.30. Real data agrees: on 2026-12-03 the XLF Jan-15 54/53 put spread (short at 0.26 delta) settled at $0.55 - $0.39 = **$0.16**. To collect $0.30 you need a short strike near 40-45 delta. Run as written, the plan placed **1 trade in 10.8 years**.
2. **Once the rules are made consistent, it loses money.** The best case is perfect mid-price fills (E), which roughly breaks even. One cent of slippage per side is enough to make it lose (D). It lost money in most calendar years, including calm ones like 2017 and 2021.
3. **Even the most optimistic case is far from the goal.** G assumes perfect fills and premiums 30% richer than the calibrated model. It made **$0.95/week** on $500. Scaling that linearly to $100/week needs about **$50,000** at the same risk. Buy-and-hold SPY turned the same $500 into about $1,838 over the period, roughly $2.40/week, with no work.
4. **The $425 pause rule did its job.** In B it stopped trading after the first $75 drawdown (May 2017). Without it (C), the account fell about 88%.

The underlying math: a win nets about $7-9, a stop costs about $16-24, and you need to win about 70-75% of trades to break even. The model already prices in a volatility risk premium (modelled IV averaged about 20% above the volatility that followed on every ticker). On $0.15-0.20 credits, that edge is only about a cent or two per share, the same size as normal fills and fees.


## Call credit spreads (bear call spreads)

These use the same rules as the put spreads, mirrored: the short call sits about 25 delta above the price, the long call $1 higher, and entries are skipped after a 5-day *rally* of 5% or more. Call prices were recalibrated to the live XLF chain on 2026-12-08. Out-of-the-money calls traded at about 16% IV against about 22% at the money, and the 59/60 call spread was $0.155-0.17 (the model gives $0.166).

| Scenario | Trades | Win rate | Avg win | Avg loss | Net P&L | Max drawdown |
|---|---|---|---|---|---|---|
| plan as written | 0 | 0% | $0.00 | -$0.00 | $0 | 0% |
| repaired 25-delta (pause at $425) | 5 | 0% | $0.00 | -$31.14 | -$156 | -31% |
| repaired, no pause | 20 | 20% | $11.82 | -$31.66 | -$459 | -92% |
| CC + $0.01 slippage | 22 | 27% | $12.12 | -$33.26 | -$460 | -92% |
| CC + perfect mid fills | 25 | 32% | $13.31 | -$31.39 | -$427 | -85% |
| CE + premium 15% richer | 20 | 30% | $12.16 | -$36.25 | -$435 | -87% |
| 16-delta, no pause | 45 | 38% | $5.41 | -$18.82 | -$435 | -87% |
| XLF only, $0.01 slip, no pause | 72 | 51% | $6.71 | -$19.56 | -$436 | -87% |

Fresh $500 every January 1:

| Year | Repaired, $0.02 slip | $0.01 slip | Perfect fills | XLF only |
|---|---|---|---|---|
| 2016 | -$459 | -$423 | -$427 | -$106 |
| 2017 | -$455 | -$432 | -$429 | -$85 |
| 2018 | -$434 | -$444 | -$427 | +$22 |
| 2019 | -$424 | -$432 | -$426 | -$137 |
| 2020 | -$429 | -$488 | -$261 | -$123 |
| 2021 | -$426 | -$456 | -$451 | -$105 |
| 2022 | -$458 | -$382 | -$312 | -$181 |
| 2023 | -$439 | -$427 | -$455 | -$250 |
| 2024 | -$294 | -$293 | -$285 | -$343 |
| 2025 | -$426 | -$449 | -$453 | -$279 |
| 2026 | -$449 | -$450 | -$440 | -$313 |

**Call credit spreads are worse than put credit spreads, and lost money in every test.**
- **Calls pay less.** Equity call skew means out-of-the-money calls carry less volatility premium than puts. A 25-delta $1-wide call spread pays about $0.12-0.17.
- **The trend works against you.** These ETFs drift up, so the short call is tested often. Most stops came from a 1-4% rally within days.
- **Changing the stop doesn't save it.** Without a stop, the win rate rises to 63-73% but losses grow to $33-43 each. That still lost about $430-470 of $500, even with perfect mid fills (`stop_multiple` 3x or none, tested ad hoc).
- **Ranking for small accounts:** cash-secured puts/wheel (profitable, but behind SPY) > put credit spreads (about breakeven before costs, negative after) > call credit spreads (negative in every year tested).

## On/off regime switching: puts in uptrends, calls in downtrends

`python -m hill.regime`. "Uptrend" means the close is above its 50- or 200-day average (per ticker), or SPY is above its 200-day average (whole market). In a downtrend the system either sells call spreads or sits out. The test runs from 2016-11 (after the 200-day warm-up), with a fresh $500 every year from 2017 to 2026.

| System ($500, $1-wide spreads) | $0.01 slip: avg fresh year | Perfect fills: avg fresh year | Perfect fills: positive years |
|---|---|---|---|
| always puts | -$85 | -$17 | 4/10 |
| always calls | -$425 | -$394 | 0/10 |
| switch: puts/calls by ticker 200d | -$250 | -$182 | 2/10 |
| switch: puts/calls by ticker 50d | -$257 | -$200 | 1/10 |
| switch: puts/calls by SPY 200d | -$134 | -$60 | 3/10 |
| puts in uptrend only (ticker 200d) | -$76 | -$14 | 3/10 |
| puts in uptrend only (ticker 50d) | -$70 | -$8 | 5/10 |
| puts in uptrend only (SPY 200d) | -$73 | -$12 | 4/10 |

Cash-secured puts with the same trend filter (no calls, because naked calls aren't allowed; in a downtrend it sits in cash):

| Account | Always sell puts (wheel) | Uptrend only: ticker 200d | Uptrend only: ticker 50d | Uptrend only: SPY 200d | SPY buy-and-hold |
|---|---|---|---|---|---|
| $500 | 8.9%/yr, DD -38% | 5.7%/yr, DD -21% | 7.1%/yr, DD -44% | 6.7%/yr, DD -40% | 13.1%/yr, DD -34% |
| $5,000 | 5.4%/yr, DD -47% | 6.4%/yr, DD -32% | 5.8%/yr, DD -46% | 4.4%/yr, DD -48% | 13.1%/yr, DD -34% |
| $25,000 | 7.9%/yr, DD -36% | 5.7%/yr, DD -36% | 6.8%/yr, DD -37% | 7.2%/yr, DD -36% | 13.1%/yr, DD -34% |

**Switching to calls in downtrends made results worse every time.**
- **Trend signals lag.** By the time a ticker is below its 200-day average, much of the drop is over. What often comes next is a sharp rebound rally, and that is what hits short calls. Each switch system lost more than simply always selling puts.
- **Calls are the weaker side either way.** OTM call premium is thin (call skew), so the downtrend leg starts with smaller credits.
- **Sitting out downtrends helps spreads a little but doesn't fix them.** With perfect fills, the average fresh year improved from -$17 to about -$8 to -$14. With realistic fills it stays clearly negative.
- **For cash-secured puts the filter is mixed and mostly hurts.** It cut returns at $500 and $25,000, because idle cash earns nothing in the model and you miss the high-premium rebound months. It only helped at $5,000, mainly by reducing the drawdown with the ticker 200-day version. No single filter won across account sizes, which points to noise rather than edge.

## Cash-secured puts (the strategy actually being run)

`python -m hill.csp`. Each day, while cash allows, it sells one put per ticker at about 30 delta, on the monthly expiry 30-45 days out. Each put is fully cash-secured, and one name can use at most 50% of the account once the account is $2,000 or more. If a put is assigned, it either holds the shares and sells covered calls at or above the net cost basis ("wheel"), or sells the shares immediately. Universe: XLF, SLV, XLE, XLU, XOP, EWZ, KRE, IWM, SPY, NOK, F, SOFI, AAL, T, PFE, INTC. Same option-price model and $0.02 slippage as above. Robinhood daily data, 2016-03 to 2026-12.

Net dollars per week (annual growth rate, max drawdown):

| Account | Wheel, 30-delta, take profit at 50% | Same, sell shares if assigned | Wheel, hold to expiry | Wheel, 16-delta | Wheel, cash earns 4% | SPY buy-and-hold |
|---|---|---|---|---|---|---|
| $500 | $1.24/wk (8.4%/yr, DD -38%) | $0.30/wk (2.8%/yr, DD -40%) | $1.52/wk (9.7%/yr, DD -28%) | $1.18/wk (8.2%/yr, DD -33%) | $1.89/wk (11.2%/yr, DD -33%) | $2.38/wk (12.9%/yr, DD -34%) |
| $2,000 | $5.62/wk (9.2%/yr, DD -33%) | $4.03/wk (7.3%/yr, DD -24%) | $5.92/wk (9.5%/yr, DD -32%) | $5.74/wk (9.3%/yr, DD -33%) | $7.67/wk (11.3%/yr, DD -29%) | $9.53/wk (12.9%/yr, DD -34%) |
| $5,000 | $6.12/wk (5.0%/yr, DD -48%) | $3.59/wk (3.2%/yr, DD -38%) | $15.13/wk (9.7%/yr, DD -34%) | $15.95/wk (10.0%/yr, DD -42%) | $13.35/wk (8.9%/yr, DD -45%) | $23.82/wk (12.9%/yr, DD -34%) |
| $10,000 | $26.99/wk (8.9%/yr, DD -44%) | $30.26/wk (9.7%/yr, DD -28%) | $36.15/wk (10.8%/yr, DD -42%) | $42.15/wk (11.9%/yr, DD -40%) | $38.87/wk (11.4%/yr, DD -43%) | $47.65/wk (12.9%/yr, DD -34%) |
| $25,000 | $66.50/wk (8.9%/yr, DD -37%) | $46.47/wk (6.9%/yr, DD -33%) | $66.00/wk (8.8%/yr, DD -40%) | $60.17/wk (8.3%/yr, DD -40%) | $84.70/wk (10.4%/yr, DD -41%) | $119.12/wk (12.9%/yr, DD -34%) |

Fresh start every January 1 (wheel, 30-delta, take profit at 50%), P&L for the year:

| Year | $500 | $5,000 | $25,000 |
|---|---|---|---|
| 2016 | +$4 | +$131 | +$5,231 |
| 2017 | +$40 | +$336 | +$3,500 |
| 2018 | +$44 | -$271 | -$2,999 |
| 2019 | -$70 | +$407 | +$4,032 |
| 2020 | +$21 | -$100 | -$2,260 |
| 2021 | +$98 | +$891 | +$5,412 |
| 2022 | +$130 | -$1,314 | +$1,919 |
| 2023 | -$21 | +$979 | +$3,294 |
| 2024 | +$71 | +$366 | -$75 |
| 2025 | +$69 | +$2,322 | +$7,027 |
| 2026 | +$0 | -$1,412 | -$3,955 |

**What it shows**
- **Unlike the $1-wide spreads, cash-secured puts make money.** You are effectively long stock and get paid volatility premium on top. The wheel returned about 9% a year, beating buy-and-hold of the same tickers (equal weight, about 5.9% a year). It still trailed SPY's 12.9%, with drawdowns of 30-48% that are as deep as or deeper than SPY's 34%.
- **$500 doesn't really work.** Only strikes of $5 or less fit. Over 10 years that meant NOK and SOFI, and every assignment was NOK, so it was a bet on a single stock. In 2026 nothing in the universe was under $5, so it placed zero trades. Today the only candidates are penny stocks.
- **$100/week isn't reachable at this size.** At about 9% a year, $100/week ($5,200 a year) needs roughly **$55,000-60,000**. With $25,000 the median year made about $3,300 (~$63/week), and 4 of 11 years lost money (worst: -$3,955 in 2026).
- **Results swing a lot between similar rule sets.** At $5,000, taking profit at 50% returned 5.0% a year and holding to expiry returned 9.7%. Differences that size come from which names happened to be assigned and when, not from a reliable edge. Don't tune rules to this table.
- **Not modelled:**
  - **Dividends.** Both the wheel and SPY are price-only, which understates both.
  - **Earnings gaps.** Single stocks are priced with a market-wide volatility proxy, so earnings jumps are underpriced.
  - **Early assignment.**
  - **Hindsight in the ticker list.** The names were picked today. Several did badly (INTC, AAL, PFE), so the list doesn't simply flatter the result.

`python -m hill.rules` also has `check_csp()` for a single live cash-secured put candidate. It checks that the cash covers the collateral, the 50%-per-name cap, the delta range and DTE. It also warns when one assignment would put the whole account into one stock.

## Put-credit-spread results (2016-03-01 to 2026-12-04, $500 start, daily closes)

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
