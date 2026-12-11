"""The order job: safety gates, broker reconciliation, idempotent submission, polling, cancel.

The broker is the source of truth. Local state (state/<env>.json) is only a record; if it
disagrees with the broker the bot logs a warning and uses the broker's numbers.
"""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

import pandas as pd

from . import market, notify
from .config import REQUIRED_ACCOUNT_CLASS, Settings
from .data import BarSource, check_fresh, drop_after, update_cache
from .portfolio import AccountSnapshot, Instrument, Plan, PlannedOrder, SafetyViolation, check_order, is_bot_order_id, plan_orders
from .strategy import Signals, add_indicators, evaluate
from .webull_client import Broker, BrokerError, OrderInfo

log = logging.getLogger(__name__)


class AccountGuardError(RuntimeError):
    pass


# --------------------------------------------------------------------------- safety gates
def kill_switch_reason(cfg: Settings) -> str | None:
    if cfg.kill_file.exists():
        return f"kill switch: {cfg.kill_file.name} file exists"
    if os.environ.get("BOT_DISABLED", "").strip() == "1":
        return "kill switch: BOT_DISABLED=1"
    return None


def live_confirmed() -> bool:
    return os.environ.get("LIVE_TRADING_CONFIRMED", "").strip() == "yes"


def resolve_dry_run(mode: str, dry_run_flag: bool) -> bool:
    """live places real orders only with LIVE_TRADING_CONFIRMED=yes; otherwise it is a dry run."""
    if mode == "live":
        return dry_run_flag or not live_confirmed()
    if mode == "paper":
        return dry_run_flag
    return True


def verify_account(broker: Broker, account_id: str):
    """Refuse unless account_id is one of this login's accounts AND is the individual margin account."""
    if not account_id:
        raise AccountGuardError("no account id configured")
    accounts = broker.list_accounts()
    match = [a for a in accounts if a.account_id == account_id]
    if not match:
        raise AccountGuardError("configured account id was not found on this login")
    acct = match[0]
    if acct.account_class != REQUIRED_ACCOUNT_CLASS:
        raise AccountGuardError(f"account class is {acct.account_class!r}, expected {REQUIRED_ACCOUNT_CLASS}: refusing")
    return acct


# --------------------------------------------------------------------------- state
class StateStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text())
        except Exception:
            log.warning("state file unreadable; starting fresh (broker is the source of truth)")
            return {}

    def save(self, state: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2, default=str))
        tmp.replace(self.path)


def reconcile(local: dict, snap: AccountSnapshot, open_orders: list[OrderInfo], universe) -> list[str]:
    """Compare what we think we hold with what the broker says. Returns warnings."""
    warnings = []
    mine = {s: str(p.quantity) for s, p in snap.positions.items() if s in universe}
    recorded = local.get("positions", {})
    for sym in sorted(set(mine) | set(recorded)):
        a, b = recorded.get(sym), mine.get(sym)
        if a != b:
            warnings.append(f"reconcile: local state says {sym}={a}, broker says {b}; trusting broker")
    for o in open_orders:
        if is_bot_order_id(o.client_order_id):
            warnings.append(f"reconcile: bot order {o.client_order_id} still open at broker ({o.status})")
    return warnings


# --------------------------------------------------------------------------- data + signals
def load_signal_bars(source: BarSource, cfg: Settings, signal_day: date, refresh: bool = True) -> dict[str, pd.DataFrame]:
    symbols = list(cfg.universe)
    start = signal_day - timedelta(days=200)
    if refresh:
        bars = update_cache(source, cfg.data_dir, symbols, start, signal_day)
    else:
        from .data import load_cached
        bars = load_cached(cfg.data_dir, symbols)
    return {s: drop_after(df, signal_day) for s, df in bars.items() if df is not None and not df.empty}


def compute_signals(bars: dict[str, pd.DataFrame], held: set[str], signal_day: date, cfg: Settings) -> Signals:
    ind = {s: add_indicators(df, cfg.entry_lookback, cfg.exit_lookback, cfg.atr_period) for s, df in bars.items()}
    return evaluate(ind, held, signal_day)


# --------------------------------------------------------------------------- the order job
@dataclass
class RunResult:
    mode: str
    env: str
    dry_run: bool
    trade_date: date | None = None
    signal_day: date | None = None
    signals: Signals | None = None
    plan: Plan | None = None
    snapshot_before: AccountSnapshot | None = None
    snapshot_after: AccountSnapshot | None = None
    submitted: list[str] = field(default_factory=list)
    final_status: dict[str, str] = field(default_factory=dict)
    cancelled: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stopped: str | None = None   # reason the run stopped early

    def summary(self) -> str:
        L = [f"Donchian 20/10 | {self.mode} ({self.env}) | {'DRY RUN' if self.dry_run else 'ORDERS ENABLED'}"
             f" | trade date {self.trade_date} | signal day {self.signal_day}"]
        if self.stopped:
            L.append(f"STOPPED: {self.stopped}")
        if self.snapshot_before:
            s = self.snapshot_before
            L.append(f"Before: settled cash ${s.settled_cash:,.2f}  net liq ${s.net_liquidation:,.2f}  "
                     f"positions {', '.join(f'{k} {v.quantity}' for k, v in sorted(s.positions.items())) or 'none'}")
        if self.signals:
            L.append(f"Signals: EXIT {self.signals.exits or '-'}  BUY (ranked) {self.signals.entries or '-'}")
        if self.plan:
            for o in self.plan.orders:
                st = self.final_status.get(o.client_order_id, "dry-run" if self.dry_run else "not submitted")
                L.append(f"  {o.describe()}  -> {st}")
            for s in self.plan.skipped:
                L.append(f"  skip: {s}")
        if self.cancelled:
            L.append(f"Cancelled at cutoff: {', '.join(self.cancelled)}")
        if self.snapshot_after:
            s = self.snapshot_after
            L.append(f"After: settled cash ${s.settled_cash:,.2f}  net liq ${s.net_liquidation:,.2f}  "
                     f"positions {', '.join(f'{k} {v.quantity}' for k, v in sorted(s.positions.items())) or 'none'}")
        for w in self.warnings:
            L.append(f"WARN {w}")
        return "\n".join(L)


class OrderJob:
    def __init__(self, broker: Broker, bar_source: BarSource, cfg: Settings, account_id: str, env: str, mode: str,
                 dry_run: bool, clock: Callable[[], datetime] = market.now_et, sleep: Callable[[float], None] = time.sleep,
                 refresh_data: bool = True):
        self.broker, self.source, self.cfg = broker, bar_source, cfg
        self.account_id, self.env, self.mode, self.dry_run = account_id, env, mode, dry_run
        self.clock, self.sleep, self.refresh_data = clock, sleep, refresh_data
        self.state = StateStore(cfg.state_dir / f"{env}.json")

    def _stop(self, res: RunResult, why: str, level=logging.WARNING) -> RunResult:
        res.stopped = why
        log.log(level, why)
        return res

    def run(self) -> RunResult:
        res = RunResult(self.mode, self.env, self.dry_run)
        reason = kill_switch_reason(self.cfg)
        if reason:
            return self._stop(res, reason + " - no orders placed")

        now = self.clock()
        today = now.astimezone(market.ET).date()
        res.trade_date = today
        if not market.is_session(today):
            return self._stop(res, f"{today} is not a trading day", logging.INFO)
        open_, close_ = market.session_open_close(today)
        if now < open_:
            return self._stop(res, f"market not open yet (opens {open_:%H:%M} ET); fractional orders are regular-hours only")
        if now >= close_:
            return self._stop(res, "market already closed")
        can_submit = now <= open_ + timedelta(minutes=self.cfg.submit_window_minutes)

        acct = verify_account(self.broker, self.account_id)
        log.info("account verified: class %s, id ending %s", acct.account_class, self.account_id[-4:])

        signal_day = market.previous_session(today)
        res.signal_day = signal_day
        bars = load_signal_bars(self.source, self.cfg, signal_day, self.refresh_data)
        stale = check_fresh(bars, signal_day)
        for s in stale:
            res.warnings.append(f"{s}: no bar for {signal_day}; skipped today")
        bars = {s: df for s, df in bars.items() if s not in stale}

        snap = self.broker.snapshot(self.account_id)
        res.snapshot_before = snap
        open_orders = self.broker.open_orders(self.account_id)
        local = self.state.load()
        res.warnings.extend(reconcile(local, snap, open_orders, self.cfg.universe))

        held = {s for s, p in snap.positions.items() if s in self.cfg.universe and p.quantity > 0}
        sig = compute_signals(bars, held, signal_day, self.cfg)
        res.signals = sig
        needed = sorted(set(sig.exits) | set(sig.entries))
        quotes = self.broker.quotes(needed) if needed else {}
        instruments = self.broker.instruments(needed) if needed else {}
        for s in needed:  # no broker info -> treat as not tradable (never guess)
            if s not in instruments:
                res.warnings.append(f"{s}: no instrument info from the broker; not trading it today")
                instruments[s] = Instrument(s, status="UNKNOWN", fractionable=False)
        plan = plan_orders(sig, snap, quotes, today, self.cfg, instruments)
        res.plan = plan

        if not can_submit and plan.orders:
            res.warnings.append(f"past the submit window (open + {self.cfg.submit_window_minutes} min): not submitting")
        elif plan.orders:
            self._submit(plan, snap, res)
            if not self.dry_run and res.submitted:
                self._monitor(res, open_ + timedelta(minutes=self.cfg.cancel_after_minutes))

        try:
            res.snapshot_after = self.broker.snapshot(self.account_id) if not self.dry_run else None
        except BrokerError as e:
            res.warnings.append(f"could not read final snapshot: {e}")
        final = res.snapshot_after or snap
        self.state.save({
            "updated": self.clock().isoformat(), "env": self.env, "trade_date": str(today),
            "positions": {s: str(p.quantity) for s, p in final.positions.items() if s in self.cfg.universe},
            "orders": {**local.get("orders", {}), **res.final_status},
        })
        return res

    def _submit(self, plan: Plan, snap: AccountSnapshot, res: RunResult) -> None:
        for o in plan.sells + plan.buys:  # exits before entries
            if kill_switch_reason(self.cfg):
                res.warnings.append("kill switch turned on mid-run: stopped submitting")
                break
            check_order(o, snap, self.cfg)  # raises SafetyViolation, never trims
            existing = self.broker.get_order(self.account_id, o.client_order_id)
            if existing is not None:
                res.final_status[o.client_order_id] = f"already submitted ({existing.status})"
                log.info("%s already exists at broker (%s); not resubmitting", o.client_order_id, existing.status)
                if not existing.terminal:
                    res.submitted.append(o.client_order_id)
                continue
            if self.dry_run:
                log.info("DRY RUN would place: %s", o.describe())
                continue
            try:
                self.broker.preview(self.account_id, o)
            except BrokerError as e:
                res.final_status[o.client_order_id] = f"preview rejected: {e}"
                log.warning("preview rejected %s: %s", o.client_order_id, e)
                continue
            try:
                self.broker.place(self.account_id, o)
            except BrokerError as e:
                # Do not retry blindly (Trading API FAQ #11): the order may exist. Check by id.
                existing = self.broker.get_order(self.account_id, o.client_order_id)
                if existing is None:
                    res.final_status[o.client_order_id] = f"place failed: {e}"
                    log.error("place failed %s: %s", o.client_order_id, e)
                    continue
            log.info("placed %s", o.describe())
            res.submitted.append(o.client_order_id)
            res.final_status[o.client_order_id] = "SUBMITTED"

    def _monitor(self, res: RunResult, deadline: datetime) -> None:
        pending = list(res.submitted)
        while pending:
            still = []
            for coid in pending:
                try:
                    info = self.broker.get_order(self.account_id, coid)
                except BrokerError as e:
                    log.warning("status check failed for %s: %s", coid, e)
                    still.append(coid)
                    continue
                if info is None:
                    still.append(coid)
                    continue
                res.final_status[coid] = (f"{info.status} {info.filled_quantity}@{info.filled_price}"
                                          if info.filled_quantity else info.status)
                if not info.terminal:
                    still.append(coid)
            pending = still
            if not pending:
                break
            if self.clock() >= deadline:
                for coid in pending:
                    try:
                        self.broker.cancel(self.account_id, coid)
                        res.cancelled.append(coid)
                        res.final_status[coid] = res.final_status.get(coid, "") + " -> cancel requested"
                        log.warning("cancelled unfilled order %s at cutoff", coid)
                    except BrokerError as e:
                        res.warnings.append(f"cancel failed for {coid}: {e}")
                break
            self.sleep(self.cfg.poll_seconds)


def run_order_job(job: OrderJob, cfg: Settings) -> RunResult:
    try:
        res = job.run()
    except (AccountGuardError, SafetyViolation, BrokerError) as e:
        res = RunResult(job.mode, job.env, job.dry_run, stopped=f"{type(e).__name__}: {e}")
        log.error(res.stopped)
    text = res.summary()
    print(text)
    notify.send(cfg, text)
    return res
