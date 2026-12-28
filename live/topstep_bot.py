"""Topstep (TopstepX / ProjectX API) bot for the MNQ Donchian breakout variant.

One strategy model (live/engine.py) drives every listed account with the same orders:
  - entry: market order the moment price trades through the 24-bar channel,
  - protective stop order at the broker right after the fill, moved only in the trade's favour
    after each 5-minute close,
  - flat after the 15:55 bar, with a hard flatten at 16:02 New York time as a backstop.

Safety:
  - dry_run is on by default: everything runs on live prices, but no order is sent.
  - Only accounts named in the config are traded, at the configured size (max 3 contracts).
  - Per-account daily loss limit from the account balance; the account stops for the day.
  - A file named STOP next to the config flattens everything and ends the bot.
  - Every bar close reconciles each account with the model and fixes mismatches
    (missing stop, unexpected position, leftover orders).

Run on your own computer (Topstep does not allow VPS or VPN use):
    python live/topstep_bot.py live/config.json
"""
import csv
import json
import logging
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:                         # Python < 3.9
    from backports.zoneinfo import ZoneInfo  # type: ignore

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from live import market_calendar as cal                            # noqa: E402
from live.engine import DonchianEngine, Params                      # noqa: E402
from live.projectx import ProjectX, ApiError, MARKET, STOP, BUY, SELL, LONG, SHORT  # noqa: E402

NY = ZoneInfo("America/New_York")
BAR = timedelta(minutes=5)


class RealClock:
    def now(self):
        return datetime.now(NY)

    def sleep(self, s):
        time.sleep(s)


def parse_t(t):
    return datetime.fromisoformat(str(t).replace("Z", "+00:00")).astimezone(NY)


def rth_index(ts):
    m = ts.hour * 60 + ts.minute - 570
    return m // 5 if 0 <= m < 390 else None


class Account:
    def __init__(self, name, acct_id):
        self.name, self.id = name, acct_id
        self.in_pos = False
        self.stop_id = None
        self.stop_px = None
        self.day_start_balance = None
        self.disabled_today = False
        self.entry_px = None
        self.entry_ids = {}            # resting breakout orders: side (+1/-1) -> order id
        self.entry_lv = {}             # side -> working price


class Bot:
    def __init__(self, cfg, api, clock=None, log=None):
        self.cfg = cfg
        self.api = api
        self.clock = clock or RealClock()
        self.log = log or logging.getLogger("bot")
        self.dry = bool(cfg.get("dry_run", True))
        self.size = int(cfg.get("contracts_per_account", 1))
        if not 1 <= self.size <= 3:
            raise ValueError("contracts_per_account must be 1-3")
        self.tick = 0.25
        self.engine = DonchianEngine(Params(**cfg.get("strategy", {})))
        self.skip = set(cfg.get("skip_dates", []))
        self.loss_limit = float(cfg.get("daily_loss_limit", 600))
        h, m = map(int, str(cfg.get("auto_flatten_time", "16:02")).split(":"))
        self.flat_min = h * 60 + m                           # New York time
        if not 13 * 60 + 30 <= self.flat_min <= 16 * 60 + 5:
            raise ValueError("auto_flatten_time must be between 13:30 and 16:05 New York time")
        self.lost_data_s = float(cfg.get("lost_data_flatten_seconds", 120))
        self.last_ok = None
        self.timed_flat = False
        self.poll = float(cfg.get("poll_seconds", 3))
        self.entry_mode = cfg.get("entry_mode", "market")    # "market" or "resting" (stop orders at the channel)
        self.target = cfg.get("profit_target")               # e.g. 3000 in a Combine: stop trading once it is met
        self.consistency = float(cfg.get("best_day_share", 0.55))
        self.start_balance = float(cfg.get("start_balance", 50000))
        self.stop_file = cfg.get("stop_file", "STOP")
        self.log_dir = cfg.get("log_dir", "logs")
        os.makedirs(self.log_dir, exist_ok=True)
        self.accounts = []
        self.contract = None
        self.last_done = None          # start time of the last completed bar fed to end_bar
        self.cur = None                # start time of the bar the engine has begun
        self.follow = True             # False while the model holds a trade the accounts never joined
        self.model_trades = []
        self.day = None
        self.eod_done = False
        self.entry_seen = None         # bar high/low already seen when the model entered (same-bar stop check)
        self.closed_trades = []        # every model trade closed since start (kept for reporting)

    # ---------------------------------------------------------------- setup
    def start(self):
        self.api.login()                       # market data needs a session even in dry run
        self.contract = self.api.find_contract(self.cfg.get("symbol", "MNQ"))
        self.tick = float(self.contract.get("tickSize") or 0.25)
        cid = self.contract["id"]
        wanted = self.cfg["accounts"]
        live_accts = {a["name"]: a for a in self.api.accounts()}
        for name in wanted:
            a = live_accts.get(name)
            if a is None:
                raise SystemExit(f"account {name!r} not found; available: {sorted(live_accts)}")
            if not a.get("canTrade", True):
                self.log.warning(f"account {name} cannot trade right now; it will be skipped")
                continue
            self.accounts.append(Account(name, a["id"]))
        self.log.info(f"contract {cid} tick {self.tick}; accounts {[a.name for a in self.accounts]}; "
                      f"{'DRY RUN - no orders will be sent' if self.dry else 'LIVE ORDERS'}; size {self.size}")
        for attempt in range(6):
            try:
                self._warmup()
                return
            except ApiError as e:
                if attempt == 5:
                    raise
                self.log.warning(f"could not load price history ({e}); trying again")
                self.engine = DonchianEngine(self.engine.p)
                self.clock.sleep(5)

    def _rth_bars(self, start, end):
        bars = self.api.bars(self.contract["id"], start, end)
        out = []
        for b in bars:
            ts = parse_t(b["t"])
            if cal.in_session(ts) and rth_index(ts) is not None:      # skips weekends, holidays, half-day afternoons
                out.append((ts, float(b["o"]), float(b["h"]), float(b["l"]), float(b["c"])))
        return out

    def _warmup(self):
        now = self.clock.now()
        bars = self._rth_bars(now - timedelta(days=21), now)
        today = now.date()
        done = [b for b in bars if b[0] + BAR <= now]
        hist = [b for b in done if b[0].date() < today]
        for ts, o, h, l, c in hist:
            self.engine.warmup(h, l, c)
        self.last_done = hist[-1][0] if hist else None
        self.log.info(f"warmed up on {len(hist)} RTH bars; engine ready: {self.engine.ready()}")
        todays = [b for b in done if b[0].date() == today]
        if todays:
            self.log.warning(f"started mid-session: replaying {len(todays)} bars from today; "
                             f"accounts will not join a trade already open in the model")
            for b in todays:
                self._begin(b)
                ev = self.engine.on_price(b[2], b[3])
                if ev and ev.kind == "entry":
                    self.follow = False
                for e in self.engine.end_bar(b[1], b[2], b[3], b[4]):
                    pass
                self.last_done = b[0]
            if self.engine.pos is None:
                self.follow = True

    # ---------------------------------------------------------------- main loop
    def run(self, until=None):
        while True:
            now = self.clock.now()
            if until and now >= until:
                return
            if os.path.exists(self.stop_file):
                self.log.warning("STOP file found: flattening all accounts and exiting")
                for _ in range(10):
                    if self.flatten_all("stop file"):
                        return
                    self.clock.sleep(2)
                self.log.critical("COULD NOT CONFIRM ALL ACCOUNTS ARE FLAT. Close positions in TopstepX now.")
                return
            if cal.closed(now.date()) or not (9 * 60 + 20 <= now.hour * 60 + now.minute <= 16 * 60 + 10):
                self.clock.sleep(30 if until else 60)
                continue
            try:
                self.step(now)
            except ApiError as e:
                self.log.error(f"API error: {e}; retrying next poll")
                self._lost_data(now)
            except Exception:
                self.log.exception("unexpected error; flattening for safety")
                self.flatten_all("error")
            self.clock.sleep(self.poll)

    def step(self, now):
        if self.day != now.date():
            self._new_day(now)
        bars = self._rth_bars(now - timedelta(days=2), now + timedelta(minutes=1))
        for b in bars:
            ts = b[0]
            if self.last_done is not None and ts <= self.last_done:
                continue
            if ts + BAR <= now:                       # completed bar
                if self.cur != ts:
                    self._begin(b)
                self._price(b)
                for e in self.engine.end_bar(b[1], b[2], b[3], b[4]):
                    self._handle(e, b)
                self.last_done = ts
                self._reconcile()
                self._loss_guard()
            else:                                     # bar in progress
                if self.cur != ts:
                    self._begin(b)
                    self._arm_entries()
                self._price(b)
        self._protect()
        if bars and now - bars[-1][0] < timedelta(minutes=8):
            self.last_ok = now
        else:
            self._lost_data(now)
        if any(a.in_pos for a in self.accounts):
            self._loss_guard()                                # every poll while in a trade, open loss included
        hm = now.hour * 60 + now.minute
        if hm >= self.flat_min and not self.timed_flat:
            self.timed_flat = self.flatten_all("auto-flatten time")
        if hm >= 16 * 60 + 2 and not self.eod_done:
            if not self.flatten_all("end of day backstop"):
                return                                        # try again on the next poll
            self._daily_report(now)
            self.eod_done = True

    def _new_day(self, now):
        self.day = now.date()
        self.eod_done = self.timed_flat = False
        self.last_ok = now
        bal = {a["id"]: a.get("balance") for a in self.api.accounts()}
        for a in self.accounts:
            a.day_start_balance = bal.get(a.id)
            a.disabled_today = False
            if self.target and not self.dry and self._target_met(a, now):
                a.disabled_today = True
        self.log.info(f"new day {self.day}; start balances " + ", ".join(f"{a.name}={a.day_start_balance}" for a in self.accounts))

    def _target_met(self, a, now):
        """True once a Combine account has its profit target and its best day is small enough to pass."""
        profit = (a.day_start_balance or 0) - self.start_balance
        if profit < self.target:
            return False
        days = {}
        for t in self.api.trades(a.id, now - timedelta(days=120), now):
            if not t.get("voided") and t.get("creationTimestamp"):
                d = parse_t(t["creationTimestamp"]).date()
                days[d] = days.get(d, 0.0) + float(t.get("profitAndLoss") or 0) - float(t.get("fees") or 0)
        best = max(days.values(), default=0.0)
        if best > self.consistency * profit:
            self.log.warning(f"{a.name}: target reached (+{profit:,.0f}) but the best day (+{best:,.0f}) is over "
                             f"{self.consistency:.0%} of profit; still trading")
            return False
        self.log.warning(f"{a.name}: PROFIT TARGET REACHED (+{profit:,.0f}). Not trading it. Check TopstepX for the pass, "
                         f"then run setup again to pick the funded account.")
        return True

    def _lost_data(self, now):
        """In a trade with no fresh prices for too long: get out rather than hold blind."""
        if self.last_ok and any(a.in_pos for a in self.accounts) and (now - self.last_ok).total_seconds() >= self.lost_data_s:
            self.log.critical(f"no fresh prices since {self.last_ok:%H:%M:%S}; auto-flattening")
            self.flatten_all("lost price data")

    def _protect(self):
        """Every poll: a position we hold must have a stop order. Retries one that failed to go in."""
        ps = self.engine.pos
        if self.dry or ps is None or not self.follow:
            return
        for a in self.accounts:
            if a.in_pos and a.stop_id is None:
                self._ensure_stop(a, ps.side, self._round_stop(ps.stop, ps.side))

    def _price(self, b):
        """Feed the bar's running high/low. On the entry bar only moves after the fill count."""
        self.last_px = b[4]
        h, l = b[2], b[3]
        ps = self.engine.pos
        if ps is not None and ps.bar_idx == self.engine.idx and self.entry_seen is not None:
            eh, el = self.entry_seen
            h, l = (h if h > eh else float("-inf")), (l if l < el else float("inf"))
        ev = self.engine.on_price(h, l)
        if ev is not None and ev.kind == "entry":
            self.entry_seen = (b[2], b[3])
        self._handle(ev, b)

    def _begin(self, b):
        ts = b[0]
        self.entry_seen = None
        tradable = ts.date().isoformat() not in self.skip
        self.engine.begin_bar(ts.date(), rth_index(ts), b[1], tradable)
        self.cur = ts

    # ---------------------------------------------------------------- events -> orders
    def _round_stop(self, px, side):
        t = self.tick
        return round((int(px / t) if side > 0 else -int(-px / t)) * t, 10)

    def _handle(self, ev, bar):
        if ev is None:
            return
        if ev.kind == "entry":
            self.model_trades.append(dict(time=bar[0].isoformat(), side=ev.side, entry=ev.price, stop=ev.stop))
            self.log.info(f"MODEL ENTRY {'LONG' if ev.side > 0 else 'SHORT'} at {ev.price:.2f}, stop {ev.stop:.2f}, "
                          f"R {ev.info['R']:.2f} (channel {ev.info['lo']:.2f}-{ev.info['hi']:.2f})")
            if self.follow:
                for a in self.accounts:
                    if not a.disabled_today and not a.in_pos:
                        try:
                            self._enter(a, ev)
                        except ApiError as e:
                            self.log.error(f"{a.name}: entry failed: {e}; reconciling")
                            self._reconcile_account(a)
        elif ev.kind == "stop_moved":
            self.log.info(f"model stop -> {ev.stop:.2f}")
            if self.follow:
                for a in self.accounts:
                    if a.in_pos:
                        self._move_stop(a, ev.stop, ev.side)
        elif ev.kind == "exit":
            pnl = ev.info["pnl_pts"]
            if self.model_trades:
                self.model_trades[-1].update(exit=ev.price, reason=ev.reason, pnl_pts=pnl, exit_time=bar[0].isoformat())
                self.closed_trades.append(dict(self.model_trades[-1]))
            self.log.info(f"MODEL EXIT ({ev.reason}) at {ev.price:.2f}, {pnl:+.2f} pts")
            if self.follow:
                for a in self.accounts:
                    if a.in_pos:
                        self._exit(a, ev.reason)
            self.follow = True

    # ---------------------------------------------------------------- resting breakout orders
    def _arm_entries(self):
        if self.entry_mode != "resting":
            return
        lv = self.engine.entry_levels() if self.follow else None
        for a in self.accounts:
            if a.in_pos or a.disabled_today or lv is None:
                self._disarm(a)
                continue
            want = {1: -int(-lv[0] / self.tick) * self.tick, -1: int(lv[1] / self.tick) * self.tick}
            for side, px in want.items():
                px = round(px, 10)
                if self.dry:
                    a.entry_lv[side] = px
                    continue
                try:
                    if side in a.entry_ids:
                        if a.entry_lv.get(side) != px:
                            self.api.modify_stop(a.id, a.entry_ids[side], px)
                            a.entry_lv[side] = px
                    else:
                        a.entry_ids[side] = self.api.place(a.id, self.contract["id"], STOP, BUY if side > 0 else SELL, self.size, stop_price=px)
                        a.entry_lv[side] = px
                except ApiError as e:
                    self.log.warning(f"{a.name}: could not arm {'buy' if side > 0 else 'sell'} stop at {px}: {e}")
                    a.entry_ids.pop(side, None)
                    a.entry_lv.pop(side, None)

    def _disarm(self, a):
        for side, oid in list(a.entry_ids.items()):
            if not self.dry:
                try:
                    self.api.cancel(a.id, oid)
                except ApiError as e:
                    self.log.warning(f"{a.name}: cancel entry {oid} failed: {e}")
        a.entry_ids, a.entry_lv = {}, {}

    def _enter_resting(self, a, ev):
        """The model saw the breakout; the account's resting stop should have filled."""
        if self.dry:
            self.log.info(f"[practice] {a.name}: resting {'buy' if ev.side > 0 else 'sell'} stop at {a.entry_lv.get(ev.side)} fills; stop at {self._round_stop(ev.stop, ev.side)}")
            a.in_pos, a.stop_px, a.entry_px = True, self._round_stop(ev.stop, ev.side), ev.price
            a.entry_ids, a.entry_lv = {}, {}
            return
        pos = None
        for _ in range(4):
            pos = self._position(a)
            if pos:
                break
            self.clock.sleep(1)
        if pos and (int(pos.get("type", 0)) == (LONG if ev.side > 0 else SHORT)):
            other = a.entry_ids.get(-ev.side)
            if other is not None:
                try:
                    self.api.cancel(a.id, other)
                except ApiError as e:
                    self.log.warning(f"{a.name}: cancel opposite entry failed: {e}")
            a.entry_ids, a.entry_lv = {}, {}
            a.in_pos, a.entry_px = True, float(pos["averagePrice"])
            stop_px = self._round_stop(ev.stop, ev.side)
            a.stop_id = self.api.place(a.id, self.contract["id"], STOP, SELL if ev.side > 0 else BUY, int(pos["size"]), stop_price=stop_px)
            a.stop_px = stop_px
            self.log.info(f"{a.name}: resting entry filled {pos['size']} at {a.entry_px:.2f}; stop {stop_px}")
            return
        if pos:
            self.log.warning(f"{a.name}: position on the wrong side; flattening")
            self._flatten(a, "wrong side")
            return
        self.log.warning(f"{a.name}: resting entry not filled; cancelling it and entering at market")
        self._disarm(a)
        self._enter(a, ev)

    def _enter(self, a, ev):
        if self.entry_mode == "resting" and (a.entry_ids or self.dry and a.entry_lv):
            return self._enter_resting(a, ev)
        side = BUY if ev.side > 0 else SELL
        tag = f"dv-{self.clock.now():%Y%m%d%H%M%S}-{a.id}"
        stop_px = self._round_stop(ev.stop, ev.side)
        if self.dry:
            slip = (self.last_px - ev.price) * ev.side
            self.log.info(f"[practice] {a.name}: would {'BUY' if side == BUY else 'SELL'} {self.size} at market, price now "
                          f"{self.last_px:.2f} ({slip:+.2f} pts worse than the model), stop {stop_px}")
            self.model_trades[-1]["entry_slip_pts"] = round(slip, 2)
            a.in_pos, a.stop_px, a.entry_px = True, stop_px, ev.price
            return
        if self._position(a):                                 # never add to a position that is already there
            self.log.warning(f"{a.name}: already holds a position at entry time; flattening instead of adding")
            self._flatten(a, "unexpected position")
            return
        self.api.place(a.id, self.contract["id"], MARKET, side, self.size, tag=tag)
        pos = None
        for _ in range(12):                                   # wait up to ~12 s for the fill
            pos = self._position(a)
            if pos:
                break
            self.clock.sleep(1)
        if not pos:
            self.log.error(f"{a.name}: entry order not filled after 12 s; cancelling any working orders")
            self._cancel_all(a)
            return
        a.in_pos, a.entry_px, a.stop_id = True, float(pos["averagePrice"]), None
        a.stop_id = self.api.place(a.id, self.contract["id"], STOP, SELL if side == BUY else BUY, int(pos["size"]),
                                   stop_price=stop_px, tag=tag + "-sl")
        a.stop_px = stop_px
        self.log.info(f"{a.name}: filled {pos['size']} at {a.entry_px:.2f}; stop {stop_px} (order {a.stop_id})")

    def _move_stop(self, a, model_stop, side):
        new = self._round_stop(model_stop, side)
        if a.stop_px is not None and ((side > 0 and new <= a.stop_px) or (side < 0 and new >= a.stop_px)):
            return                                            # never loosen
        if self.dry:
            self.log.info(f"[practice] {a.name}: would move stop {a.stop_px} -> {new}")
            a.stop_px = new
            return
        if a.stop_id is None:
            self._ensure_stop(a, side, new)
            return
        try:
            self.api.modify_stop(a.id, a.stop_id, new)
            a.stop_px = new
        except ApiError as e:
            self.log.warning(f"{a.name}: stop modify failed ({e}); checking position")
            self._reconcile_account(a)

    def _exit(self, a, reason):
        if self.dry:
            self.log.info(f"[practice] {a.name}: would flatten ({reason})")
            a.in_pos, a.stop_id, a.stop_px = False, None, None
            return
        if reason == "stop":
            self.clock.sleep(2)                               # broker stop normally fills at the same level
        self._flatten(a, reason)

    # ---------------------------------------------------------------- safety
    def _flatten(self, a, reason):
        """Close the account's position and cancel its orders, then confirm it is flat.
        If a position survives two attempts the account is switched off for the day."""
        for attempt in range(2):
            if self._position(a):
                self.api.close_position(a.id, self.contract["id"])
                self.clock.sleep(1)
            self._cancel_all(a)
            a.entry_ids, a.entry_lv = {}, {}
            if not self._position(a):
                if attempt or reason:
                    self.log.info(f"{a.name}: flat ({reason})")
                a.in_pos, a.stop_id, a.stop_px = False, None, None
                return True
        self.log.critical(f"{a.name}: STILL HAS A POSITION after two flatten attempts ({reason}). "
                          f"Account switched off for today. Check it in TopstepX now.")
        a.in_pos, a.disabled_today = False, True
        return False

    def _position(self, a):
        for p in self.api.positions(a.id):
            if p.get("contractId") == self.contract["id"] and int(p.get("size", 0)) != 0:
                return p
        return None

    def _cancel_all(self, a):
        for o in self.api.open_orders(a.id):
            if o.get("contractId") == self.contract["id"]:
                try:
                    self.api.cancel(a.id, o["id"])
                except ApiError as e:
                    self.log.warning(f"{a.name}: cancel {o['id']} failed: {e}")

    def _ensure_stop(self, a, side, px):
        pos = self._position(a)
        if not pos:
            return
        a.stop_id = self.api.place(a.id, self.contract["id"], STOP, SELL if side > 0 else BUY, int(pos["size"]), stop_price=px)
        a.stop_px = px
        self.log.warning(f"{a.name}: protective stop was missing; placed at {px}")

    def _reconcile_account(self, a):
        if self.dry or (a.disabled_today and not a.in_pos and not self._position(a)):
            return
        pos = self._position(a)
        model = self.engine.pos if self.follow else None
        if pos and (model is None or not a.in_pos):
            self.log.warning(f"{a.name}: position with no model trade; flattening")
            self._flatten(a, "unexpected position")
            return
        if pos and abs(int(pos["size"])) > self.size:
            self.log.warning(f"{a.name}: size {pos['size']} above limit; flattening")
            self._flatten(a, "size above limit")
            return
        if pos:
            stops = [o for o in self.api.open_orders(a.id) if o.get("contractId") == self.contract["id"] and o.get("type") == STOP]
            want = self._round_stop(model.stop, model.side)
            if not stops:
                self._ensure_stop(a, model.side, want)
            else:
                a.stop_id = stops[0]["id"]
                have = float(stops[0].get("stopPrice") or want)
                if (model.side > 0 and want > have) or (model.side < 0 and want < have):
                    self.api.modify_stop(a.id, a.stop_id, want)
                    self.log.info(f"{a.name}: stop resynced {have} -> {want}")
                a.stop_px = max(have, want) if model.side > 0 else min(have, want)
        else:
            if a.in_pos:
                self.log.info(f"{a.name}: stopped out at the broker")
            a.in_pos, a.stop_id, a.stop_px = False, None, None
            if self.engine.pos is None:
                keep = set(a.entry_ids.values())
                for o in self.api.open_orders(a.id):
                    if o.get("contractId") == self.contract["id"] and o["id"] not in keep:
                        try:
                            self.api.cancel(a.id, o["id"])
                        except ApiError as e:
                            self.log.warning(f"{a.name}: cancel {o['id']} failed: {e}")

    def _reconcile(self):
        for a in self.accounts:
            try:
                self._reconcile_account(a)
            except ApiError as e:
                self.log.error(f"{a.name}: reconcile failed: {e}")

    def _loss_guard(self):
        if self.dry:
            return
        bal = {x["id"]: x.get("balance") for x in self.api.accounts()}
        for a in self.accounts:
            b0, b = a.day_start_balance, bal.get(a.id)
            if b0 is None or b is None or a.disabled_today:
                continue
            ps = self.engine.pos
            if a.in_pos and ps is not None and a.entry_px:
                b += (self.last_px - a.entry_px) * ps.side * 2.0 * self.size          # MNQ: $2 a point
            if b <= b0 - self.loss_limit:
                self.log.warning(f"{a.name}: down {b0 - b:,.0f} today including the open trade (limit {self.loss_limit:,.0f}); flattening and stopping for the day")
                a.disabled_today = True                       # first, so a failed flatten still blocks new trades
                self._flatten(a, "daily loss limit")

    def flatten_all(self, reason):
        """Returns True only when every account is confirmed flat."""
        ok = True
        for a in self.accounts:
            if self.dry:
                a.in_pos, a.stop_id, a.stop_px, a.entry_ids, a.entry_lv = False, None, None, {}, {}
                continue
            try:
                ok = self._flatten(a, reason) and ok
            except ApiError as e:
                self.log.error(f"{a.name}: flatten failed: {e}")
                ok = False
        return ok

    # ---------------------------------------------------------------- reporting
    def _daily_report(self, now):
        path = os.path.join(self.log_dir, "daily.csv")
        new = not os.path.exists(path)
        start = datetime(now.year, now.month, now.day, tzinfo=NY)
        rows = []
        bal = {x["id"]: x.get("balance") for x in self.api.accounts()}
        model_pts = sum(t.get("pnl_pts", 0) for t in self.model_trades if t["time"][:10] == now.date().isoformat())
        for a in self.accounts:
            pnl = fees = n = 0.0
            if not self.dry:
                for t in self.api.trades(a.id, start, now):
                    if t.get("voided"):
                        continue
                    if t.get("profitAndLoss") is not None:
                        pnl += float(t["profitAndLoss"])
                        n += 1
                    fees += float(t.get("fees") or 0)
            else:
                pnl = model_pts * 2.0 * self.size
            rows.append([now.date().isoformat(), a.name, round(pnl, 2), round(fees, 2), int(n), bal.get(a.id), "dry" if self.dry else "live"])
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["date", "account", "pnl", "fees", "closed_trades", "balance", "mode"])
            w.writerows(rows)
        with open(os.path.join(self.log_dir, "model_trades.jsonl"), "a") as f:
            for t in self.model_trades:
                f.write(json.dumps(t) + "\n")
        self.model_trades = [t for t in self.model_trades if "exit" not in t]
        self.log.info(f"daily report written: {rows}")


def setup_logging(log_dir):
    os.makedirs(log_dir, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    root = logging.getLogger("bot")
    root.setLevel(logging.INFO)
    fh = logging.FileHandler(os.path.join(log_dir, f"bot-{datetime.now(NY):%Y-%m-%d}.log"))
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    root.addHandler(fh)
    root.addHandler(sh)
    return root


def credentials(cfg):
    """Environment first, then the computer's own password store (macOS Keychain, Windows Credential Manager)."""
    user = os.environ.get(cfg.get("username_env", "TOPSTEPX_USERNAME")) or cfg.get("username")
    key = os.environ.get(cfg.get("api_key_env", "TOPSTEPX_API_KEY"))
    if user and not key:
        try:
            import keyring
            key = keyring.get_password("topstep-bot", user)
        except Exception:
            key = None
    return user, key


def single_instance(port=47615):
    """Two copies would double every trade, so the second one refuses to start."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        s.listen(1)
    except OSError:
        raise SystemExit("The bot is already running on this computer. Close the other window first.")
    return s


def keep_awake():
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
        elif sys.platform == "win32":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    except Exception:
        logging.getLogger("bot").warning("could not switch off sleep; set your computer to stay awake")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python live/topstep_bot.py path/to/config.json")
    run_config(sys.argv[1])


def run_config(cfg_path):
    cfg = json.load(open(cfg_path))
    base = os.path.dirname(os.path.abspath(cfg_path))
    cfg["log_dir"] = os.path.join(base, cfg.get("log_dir", "logs"))
    cfg["stop_file"] = os.path.join(base, cfg.get("stop_file", "STOP"))
    log = setup_logging(cfg["log_dir"])
    user, key = credentials(cfg)
    if not user or not key:
        raise SystemExit("no TopstepX login saved: run setup, or set TOPSTEPX_USERNAME and TOPSTEPX_API_KEY")
    lock = single_instance()                                  # noqa: F841 - held until the program ends
    keep_awake()
    api = ProjectX(cfg.get("base_url", "https://api.topstepx.com"), user, key, log=log.info)
    bot = Bot(cfg, api, log=log)
    try:
        bot.start()
        bot.run()
    except ApiError as e:
        raise SystemExit(f"Could not start: {e}")
    except KeyboardInterrupt:
        for a in bot.accounts:
            bot._disarm(a)                                    # leave no entry order working with nobody watching it
        log.warning("stopped from the keyboard. Any open position still has its stop order; check TopstepX.")


if __name__ == "__main__":
    main()
