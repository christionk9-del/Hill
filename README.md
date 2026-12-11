# Donchian 20/10 bot for a Webull individual margin account

A small, cautious trend-following bot. It trades a basket of sector ETFs through the
**official Webull OpenAPI** (`webull-openapi-python-sdk`). It is long only, sizes every buy from settled cash, and
runs as a dry run unless you explicitly turn trading on.

> Run it on **your own computer or server**. Webull's FAQ says individual API keys must not be
> uploaded to third-party or hosted platforms.

## Strategy

| Rule | Definition |
|---|---|
| Universe | XLK XLF XLV XLY XLP XLE XLI XLB XLU XLRE XLC + GDX SIL SOXL + inverse SOXS DUST ERY SKF REW (`BOT_UNIVERSE`, or `--universe`; `sectors` = the 11 XL funds only, `no-inverse` = without inverse funds) |
| Data | Webull daily bars, regular session (`RTH`), forward (split) adjusted |
| 20-day high | highest high of the 20 sessions **before** the signal day |
| 10-day low | lowest low of the 10 sessions **before** the signal day |
| Entry | close > 20-day high and not held |
| Exit | held and close < 10-day low (exits are handled before entries) |
| Timing | signals after the close; orders at the next session's open |
| Sizing | max 5 positions; each new one targets equity / 5, capped by settled cash, the $50 per-order cap, and the max-invested cap; orders under $5 are skipped |
| Ranking | (close − 20-day high) / Wilder ATR(20), largest first |
| Bearish side | no shorting: the bot *buys* inverse ETFs, which go through the same breakout rules. It never holds a fund and its inverse together (SOXS↔SOXL, DUST↔GDX, ERY↔XLE, SKF↔XLF, REW↔XLK) |

## What the Webull docs say (checked December 2026)

Sources: developer.webull.com/apis/docs (Authentication, Trading API, Market Data API, Rate Limits, FAQs) and the SDK source.

* **Auth.** Every request is signed with your App Key and App Secret (HMAC). The SDK does this for you. With 2FA
  on (the default for production keys), the first call creates a token. You approve it in the Webull app within
  5 minutes. The token is stored in `conf/<env>/token.txt` and reused. It becomes **INVALID after 15 days with no
  API calls**, so the scheduler includes a weekly keep-alive. Sandbox tokens need no 2FA.
* **Hosts.** Production `api.webull.com`; sandbox (paperTrade) `api.sandbox.webull.com`. Keys only work on
  their own environment. The bot picks the host from the mode (`paper` = sandbox, `live` = production).
* **Fractional orders.** **MARKET only**, quantity in (0, 1], order value **at least $5**, `CORE` session +
  `DAY` only (regular hours). Buys by dollar amount (`entrust_type=AMOUNT`) must be under one share's price.
  Fractional trading needs an agreement signed once in the Webull app. So a $20 entry is one fractional
  MARKET order by amount. Only if a position is worth more than one share does the bot add a marketable LIMIT
  for the whole shares (ask + 0.3%) and keep a fractional MARKET order for the remainder.
* **Endpoints.** Account list `/trading/accounts/list`, balance `/trading/assets/balances/get` (has
  `settled_cash`), positions `/trading/assets/positions/list`, open orders `/trading/orders/open-orders/list`,
  order detail `/trading/orders/get`, preview/place/cancel `/trading/orders/{preview,place,cancel}`, daily bars
  `/market-data/stocks/bars/list` (≤20 symbols and ≤1,200 bars per call, daily history 5 years back).
* **client_order_id.** At most 32 characters, unique per account. The bot uses `DC<yyyymmdd><SYMBOL><B|S><F|W>`,
  so a rerun on the same day reuses the same ids and cannot double-submit.
* **Rate limits (production).** Balance, positions and order queries 2 per 2 s; place/cancel 600 per 60 s; bars
  300 per 60 s; account list 10 per 30 s. Sandbox: 30 per 60 s. HTTP 429 when exceeded.
* **HTTP 200 is not a fill.** Risk checks run afterwards, so the bot polls order status. If a place call
  errors, the bot looks the order up by id instead of resending (Trading API FAQ #11).

## Hard safety rules (enforced in code)

* Trades only the account in `WEBULL_ACCOUNT_ID` (sandbox: `WEBULL_SANDBOX_ACCOUNT_ID`), and refuses unless the
  broker reports it as `INDIVIDUAL_MARGIN`. Missing id = refuse to run. Your Futures and Roth IRA accounts are
  never touched.
* Long only: a sell can never exceed the held quantity; `SHORT` is never sent.
* No borrowing: buys come from **settled cash** (not buying power), and their total can never exceed it. Sale
  proceeds are not reused the same day.
* Per-order cap (default $50); max invested ≤ 100% of equity (config cannot go above 100%).
* Before buying, the bot reads each fund's broker flags. It buys only when the status is `OC` (tradable).
  A fund that isn't fractionable gets whole shares only, or is skipped. If the broker returns no data for a
  fund, the bot does not trade it that day.
* Only universe symbols are managed. Anything else in the account is left alone and does not enlarge sizes.
* Kill switch: a file named `KILL` in this folder, or `BOT_DISABLED=1` → no orders, log, exit.
* `--mode live` places orders only when `LIVE_TRADING_CONFIRMED=yes`. Otherwise it is a dry run.
* Orders are previewed before being placed. Unfilled orders are cancelled at open + 30 min. Nothing is
  submitted after open + 25 min.
* Broker is the source of truth: each run compares `state/<env>.json` with real positions and open orders, logs
  differences and uses the broker's numbers.

## Setup

1. **Python 3.11+**:
   ```bash
   python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. **Sandbox keys (minutes).** webull.com → avatar → *Developer Console* → switch to **paperTrade** →
   *API Keys* → *Apply for OpenAPI for PaperTrade* → *Register an API Application* (Market Data + Trading) →
   *Generate Key*. Copy the App Key and Secret (shown once).
3. **Production keys (1–2 business days).** *Developer Console* → *Access Credentials → API Keys* →
   *Apply for API Service*. After approval: *Register an API Application* (Market Data + Trading, keep 2FA on) →
   *Generate Key*.
4. **Account ids.** `cp .env.example .env`, fill in the keys, then run
   `python -m donchian --mode accounts` (production) and `python -m donchian --mode accounts --env sandbox`.
   Copy the id marked `INDIVIDUAL_MARGIN` into `WEBULL_ACCOUNT_ID` / `WEBULL_SANDBOX_ACCOUNT_ID`. The first
   production call asks you to approve a 2FA token in the Webull app.
5. **Fractional agreement.** Sign it once in the Webull mobile app, or fractional orders are rejected.

## Running (in this order)

```bash
python -m donchian --mode backtest                 # downloads bars to data/bars/*.csv, then reports
python -m donchian --mode backtest --universe sectors   # the 11 XL funds only (compare with the ~$129 check)
python -m donchian --mode signals                  # after the close: signals + would-be orders, no orders
python -m donchian --mode paper                    # sandbox order job (run ~9:35 ET)
python -m donchian --mode live                     # production, DRY RUN unless LIVE_TRADING_CONFIRMED=yes
```

Useful flags: `--offline` (cached bars only), `--start/--end`, `--settlement-lag 1` (backtest with T+1 cash),
`--assume-cash 100` (signals without reading the broker), `--dry-run` (paper/live: never place orders).

Outputs: `logs/bot.jsonl` (structured log, secrets redacted), `logs/webull_sdk_*.log`, `state/<env>.json`,
`reports/backtest_*.csv`, and a one-screen summary on stdout (and to Discord/Telegram if `NOTIFY_ENABLED=1`).

## Scheduling

Times are US Eastern; the bot itself skips NYSE holidays and handles early closes.

* cron: see `scripts/crontab.example` (signals 16:30, orders 09:35, keep-alive Saturdays).
* Windows: see `scripts/windows_tasks.txt` (`schtasks` commands using `scripts/run_bot.ps1`).

## Tests

```bash
python -m pytest -q
```
The tests use a fake broker and fake bars, and fail if anything opens a network connection.

## Inverse ETFs (bearish exposure, still long only)

Buying an inverse ETF profits when its index falls, with no borrowing and a loss capped at what you paid.
Webull reports all five as tradable and fractionable (Dec 2026). Candidates left out: RXD, SDP, SIJ, SMN, SRS
and SZK are not fractionable on Webull, so a $20 slot can't buy them; DUG duplicates ERY; JDST tracks junior gold
miners rather than GDX; SH and PSQ are broad-market (−1×), which is easy to add via `BOT_UNIVERSE`. There is no
fractionable inverse fund for silver miners (SIL).

All five are leveraged (−2×, SOXS −3×) and reset daily, so they lose value in sideways markets. The 10-day-low
exit usually limits how long they are held.

## Note on SOXL

SOXL is a 3x leveraged daily-reset ETF (Webull flags it `etf_leveraged_factor: 3`). Holding it is not margin
borrowing, but it moves about three times as much as the semiconductor index and decays in choppy markets. Its
ATR is much larger, so it ranks lower on (close − high) / ATR for the same move, but a position is still a full
equity / 5 slot. Leave it out with `BOT_UNIVERSE` if that is more risk than you want.

## Known differences between backtest and live

* Bars are split-adjusted; per Webull's FAQ, dividends are not in the bars, so the backtest is price-only.
* The backtest reuses sale proceeds at the next open (`--settlement-lag 0`). Live only spends settled cash, so
  on a day with both an exit and an entry the entry may be smaller or skipped. Run `--settlement-lag 1` to see
  the effect.
* The backtest fills at the open ± 0.05%. Live fractional orders are market orders shortly after the open.

## Layout

```
donchian/
  config.py         settings, limits, credentials (.env)
  webull_client.py  thin wrapper over the official SDK (the only module that talks to Webull)
  data.py           daily bars: fetch, page, CSV cache, adjustment check
  strategy.py       pure Donchian/ATR rules
  portfolio.py      sizing, order building, client_order_id, hard safety checks
  execution.py      order job: kill switch, account guard, reconcile, submit, poll, cancel
  backtest.py       next-open daily backtest and report
  market.py         NYSE calendar
  logs.py, notify.py, cli.py
tests/              strategy, sizing, safety, execution, data, backtest
scripts/            cron / Windows Task Scheduler helpers
```
