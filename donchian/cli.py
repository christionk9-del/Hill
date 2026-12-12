"""Command line: python -m donchian --mode {backtest,signals,paper,live,fetch,keepalive}"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime, timedelta

from . import market
from .config import ConfigError, Settings, load_credentials, load_settings, secret_values
from .logs import setup_logging

log = logging.getLogger("donchian")


def _parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def _data_broker(cfg: Settings):
    """Market data: production keys if present (real data), else sandbox keys."""
    from .webull_client import WebullBroker
    for env in ("production", "sandbox"):
        try:
            creds = load_credentials(env, require_account=False)
        except ConfigError:
            continue
        return WebullBroker(creds, cfg)
    raise ConfigError("no Webull keys in .env: set WEBULL_APP_KEY/WEBULL_APP_SECRET (or the WEBULL_SANDBOX_ ones)")


# --------------------------------------------------------------------------- backtest
def cmd_backtest(args, cfg: Settings) -> int:
    from .backtest import run_backtest
    from .data import fetch_history, load_cached, save_cached

    start = _parse_date(args.start) if args.start else _parse_date(cfg.backtest_start)
    end = _parse_date(args.end) if args.end else market.last_completed_session(market.now_et())
    warmup_start = start - timedelta(days=60)
    bars = load_cached(cfg.data_dir, cfg.universe)
    missing = [s for s in cfg.universe if s not in bars or bars[s].empty or bars[s].index.min() > warmup_start
               or bars[s].index.max() < end]
    if args.refresh_data or (missing and not args.offline):
        src = _data_broker(cfg)
        todo = list(cfg.universe) if args.refresh_data else missing
        log.info("downloading daily bars for %s from Webull", ", ".join(todo))
        got = fetch_history(src, todo, warmup_start, end)
        for s, df in got.items():
            if not df.empty:
                save_cached(cfg.data_dir, s, df)
        bars = load_cached(cfg.data_dir, cfg.universe)
    elif missing:
        log.warning("offline: cache is missing or short for %s", ", ".join(missing))
    bars = {s: df[df.index <= end] for s, df in bars.items()}
    if not bars:
        print("No bar data. Run once with Webull keys in .env, or put CSVs in data/bars/.")
        return 2
    res = run_backtest(bars, cfg, start, end, initial=args.capital, slippage=args.slippage,
                       settlement_lag=args.settlement_lag)
    print(f"Universe: {', '.join(sorted(bars))}   max positions {cfg.max_positions}   "
          f"slippage {(args.slippage if args.slippage is not None else cfg.backtest_slippage) * 100:.2f}%/side   "
          f"settlement lag {args.settlement_lag}")
    print(res.report())
    out = cfg.project_dir / "reports"
    out.mkdir(exist_ok=True)
    res.equity.rename("equity").to_csv(out / "backtest_equity.csv", index_label="date")
    import pandas as pd
    pd.DataFrame([t.__dict__ | {"pnl": t.pnl} for t in res.trades]).to_csv(out / "backtest_trades.csv", index=False)
    print(f"\nWrote {out / 'backtest_equity.csv'} and {out / 'backtest_trades.csv'}")
    return 0


# --------------------------------------------------------------------------- signals
def cmd_signals(args, cfg: Settings) -> int:
    from .data import load_cached
    from .execution import compute_signals, load_signal_bars, verify_account
    from .portfolio import AccountSnapshot, Quote, plan_orders

    now = market.now_et()
    asof = _parse_date(args.asof) if args.asof else market.last_completed_session(now)
    trade_day = market.next_session(asof)

    if args.offline:
        bars = {s: df[df.index <= asof] for s, df in load_cached(cfg.data_dir, cfg.universe).items()}
    else:
        bars = load_signal_bars(_data_broker(cfg), cfg, asof)

    # Holdings: read-only from the production account if configured, else assume flat.
    snap, source = None, "assumed flat"
    if not args.assume_cash:
        try:
            from .webull_client import WebullBroker
            creds = load_credentials("production")
            broker = WebullBroker(creds, cfg)
            verify_account(broker, creds.account_id)
            snap, source = broker.snapshot(creds.account_id), "broker (read-only)"
        except ConfigError:
            pass
        except Exception as e:  # AccountGuardError / BrokerError: report, never trade
            log.warning("could not read the broker account (%s); assuming flat", e)
    if snap is None:
        cash = args.assume_cash or cfg.backtest_initial_cash
        snap = AccountSnapshot(settled_cash=cash, net_liquidation=cash)
    held = {s for s, p in snap.positions.items() if s in cfg.universe and p.quantity > 0}
    sig = compute_signals(bars, held, asof, cfg)

    print(f"Signals after the close of {asof} (orders would go in at the {trade_day} open)")
    print(f"Holdings source: {source}; settled cash ${snap.settled_cash:,.2f}, net liq ${snap.net_liquidation:,.2f}\n")
    print(f"{'fund':5} {'state':8} {'close':>9} {'20d high':>9} {'10d low':>9} {'vs high':>8} {'ATR':>7} {'score':>6}")
    for s in sorted(sig.states.values(), key=lambda x: x.symbol):
        print(f"{s.symbol:5} {s.trend:8} {s.close:9.2f} {s.prior_high:9.2f} {s.prior_low:9.2f} "
              f"{s.pct_from_high * 100:7.2f}% {s.atr:7.2f} {s.score:6.2f}")
    if sig.missing:
        print(f"\nNo usable bar for {asof}: {', '.join(sig.missing)}")
    print(f"\nEXIT: {', '.join(sig.exits) or 'none'}")
    print(f"BUY (ranked): {', '.join(sig.entries) or 'none'}")
    print(f"Within 1% of the 20-day high: {', '.join(sig.near_high(0.01)) or 'none'}")

    quotes = {s: Quote(None, None, st.close) for s, st in sig.states.items()}
    plan = plan_orders(sig, snap, quotes, trade_day, cfg)
    print("\nOrders that would be placed (priced off the close; NO orders are sent in this mode):")
    for o in plan.orders:
        print("  " + o.describe())
    for s in plan.skipped:
        print("  skip: " + s)
    if not plan.orders and not plan.skipped:
        print("  none")
    return 0


# --------------------------------------------------------------------------- paper / live
def cmd_trade(args, cfg: Settings) -> int:
    from .execution import OrderJob, kill_switch_reason, resolve_dry_run, run_order_job
    from .webull_client import WebullBroker

    env = "sandbox" if args.mode == "paper" else "production"
    reason = kill_switch_reason(cfg)
    if reason:
        log.warning("%s - exiting without placing orders", reason)
        return 0
    dry = resolve_dry_run(args.mode, args.dry_run)
    if args.mode == "live" and dry and not args.dry_run:
        log.warning("LIVE mode without LIVE_TRADING_CONFIRMED=yes: running as a DRY RUN (no orders)")
    creds = load_credentials(env)  # refuses if the account id is missing
    broker = WebullBroker(creds, cfg)
    try:
        bar_source = WebullBroker(load_credentials("production", require_account=False), cfg) if env == "sandbox" else broker
    except ConfigError:
        bar_source = broker
    job = OrderJob(broker, bar_source, cfg, creds.account_id, env, args.mode, dry)
    res = run_order_job(job, cfg)
    return 1 if res.stopped and ("Error" in res.stopped or "Violation" in res.stopped) else 0


def cmd_keepalive(args, cfg: Settings) -> int:
    from .webull_client import WebullBroker
    env = "sandbox" if args.env == "sandbox" else "production"
    WebullBroker(load_credentials(env, require_account=False), cfg).keepalive()
    log.info("keepalive ok (%s)", env)
    return 0


def cmd_accounts(args, cfg: Settings) -> int:
    """List this login's accounts so you can copy the INDIVIDUAL_MARGIN id into .env. No orders."""
    from .webull_client import WebullBroker
    env = "sandbox" if args.env == "sandbox" else "production"
    for a in WebullBroker(load_credentials(env, require_account=False), cfg).list_accounts():
        mark = "  <- use this one" if a.account_class == "INDIVIDUAL_MARGIN" else ""
        print(f"{a.account_id}  {a.account_class:18} {a.account_type}{mark}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="donchian", description=__doc__)
    p.add_argument("--mode", required=True, choices=["backtest", "signals", "paper", "live", "keepalive", "accounts"])
    p.add_argument("--start", help="backtest start YYYY-MM-DD (default 2022-05-02)")
    p.add_argument("--end", help="backtest end YYYY-MM-DD (default last completed session)")
    p.add_argument("--capital", type=float, default=None, help="backtest starting cash (default 100)")
    p.add_argument("--slippage", type=float, default=None, help="backtest slippage per side (default 0.0005)")
    p.add_argument("--settlement-lag", type=int, default=0, choices=[0, 1],
                   help="backtest: sessions before sale proceeds can be reused (default 0)")
    p.add_argument("--refresh-data", action="store_true", help="re-download all bars")
    p.add_argument("--offline", action="store_true", help="use only cached bars")
    p.add_argument("--asof", help="signals: evaluate this session date instead of the latest")
    p.add_argument("--assume-cash", type=float, default=None, help="signals: ignore the broker, assume flat with this cash")
    p.add_argument("--dry-run", action="store_true", help="paper/live: never place orders")
    p.add_argument("--env", default="production", choices=["production", "sandbox"], help="keepalive/accounts: which keys")
    p.add_argument("--universe", help="comma list overriding the fund list, 'sectors' = the 11 XL funds only, 'no-inverse' = without inverse ETFs")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    try:
        cfg = load_settings(mode=args.mode)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    if args.universe:
        from .config import SECTOR_ETFS
        u = args.universe.strip()
        from .config import INVERSE_PAIRS
        if u.lower() == "no-inverse":
            u = ",".join(s for s in cfg.universe if s not in INVERSE_PAIRS)
        cfg.universe = SECTOR_ETFS if u.lower() == "sectors" else tuple(x.strip().upper() for x in u.split(",") if x.strip())
        cfg.pairs = {k: v for k, v in cfg.pairs.items() if k in cfg.universe and v in cfg.universe}
    setup_logging(cfg.log_dir, secret_values(), args.verbose)
    try:
        if args.mode == "backtest":
            return cmd_backtest(args, cfg)
        if args.mode == "signals":
            return cmd_signals(args, cfg)
        if args.mode in ("paper", "live"):
            return cmd_trade(args, cfg)
        if args.mode == "accounts":
            return cmd_accounts(args, cfg)
        return cmd_keepalive(args, cfg)
    except ConfigError as e:
        log.error("%s", e)
        return 2
