"""Position sizing and order planning. Pure functions: no I/O.

Money rules enforced here (independent of config values):
  * long only: SELL quantity can never exceed the held quantity; SHORT is never produced
  * no borrowing: buys are sized from settled cash only, and their total never exceeds it
  * per-order cap, max-invested cap, broker fractional minimum
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from .config import BROKER_FRACTIONAL_MIN_USD, CLIENT_ORDER_ID_MAX_LEN, Settings
from .strategy import Signals, filter_pairs, select_entries

CENT = Decimal("0.01")
ORDER_ID_PREFIX = "DC"


class SafetyViolation(RuntimeError):
    """Raised when an order would break a hard money rule. Never caught silently."""


@dataclass(frozen=True)
class Position:
    symbol: str
    quantity: Decimal
    last_price: float = 0.0
    cost_price: float = 0.0

    @property
    def market_value(self) -> float:
        return float(self.quantity) * self.last_price


@dataclass
class AccountSnapshot:
    settled_cash: float
    net_liquidation: float
    positions: dict[str, Position] = field(default_factory=dict)  # every position in the account
    open_orders: list = field(default_factory=list)


@dataclass(frozen=True)
class Quote:
    bid: float | None
    ask: float | None
    last: float

    def buy_ref(self) -> float:
        return self.ask if self.ask and self.ask > 0 else self.last

    def sell_ref(self) -> float:
        return self.bid if self.bid and self.bid > 0 else self.last


@dataclass(frozen=True)
class Instrument:
    """Broker flags from /trading/instruments/stocks/profiles/list."""
    symbol: str
    status: str = "OC"          # OC tradable, CO liquidate only, NT not tradable
    fractionable: bool = True
    leveraged_factor: float = 0.0

    @property
    def can_buy(self) -> bool:
        return self.status == "OC"

    @property
    def can_sell(self) -> bool:
        return self.status in ("OC", "CO")


@dataclass(frozen=True)
class PlannedOrder:
    client_order_id: str
    symbol: str
    side: str                 # BUY or SELL (never SHORT)
    order_type: str           # MARKET or LIMIT
    entrust_type: str         # QTY or AMOUNT
    quantity: Decimal | None = None
    amount: Decimal | None = None
    limit_price: Decimal | None = None
    reason: str = ""

    @property
    def est_value(self) -> float:
        if self.amount is not None:
            return float(self.amount)
        px = float(self.limit_price) if self.limit_price is not None else 0.0
        return float(self.quantity or 0) * px

    def describe(self) -> str:
        size = f"${self.amount}" if self.amount is not None else f"{self.quantity} sh"
        px = f" @ {self.limit_price}" if self.limit_price is not None else ""
        return f"{self.side:4} {self.symbol:5} {self.order_type:6} {size}{px}  [{self.client_order_id}] {self.reason}"


@dataclass
class Plan:
    orders: list[PlannedOrder] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    @property
    def sells(self) -> list[PlannedOrder]:
        return [o for o in self.orders if o.side == "SELL"]

    @property
    def buys(self) -> list[PlannedOrder]:
        return [o for o in self.orders if o.side == "BUY"]


def client_order_id(trade_date: date, symbol: str, side: str, leg: str) -> str:
    """Deterministic id: same trade date + symbol + side + leg always gives the same id,
    so a rerun on the same day can never submit a second order (the broker rejects
    duplicate ids, and the executor checks for them first). Example: DC20261211XLKBF."""
    if side not in ("BUY", "SELL"):
        raise SafetyViolation(f"side {side!r} is not allowed")
    if leg not in ("F", "W"):  # Fractional / Whole-share leg
        raise ValueError(leg)
    coid = f"{ORDER_ID_PREFIX}{trade_date:%Y%m%d}{symbol.upper()}{side[0]}{leg}"
    if len(coid) > CLIENT_ORDER_ID_MAX_LEN or not coid.isalnum():
        raise ValueError(f"bad client_order_id {coid!r}")
    return coid


def is_bot_order_id(coid: str) -> bool:
    return coid.startswith(ORDER_ID_PREFIX) and len(coid) >= 14 and coid[2:10].isdigit()


def size_entries(selected: list[str], equity: float, cash: float, invested: float,
                 cfg: Settings) -> tuple[list[tuple[str, float]], list[str]]:
    """Dollar size for each selected entry, in rank order.

    target = equity / max_positions, then capped by: per-order cap, remaining settled cash,
    remaining room under max_invested_pct * equity. Anything below the broker minimum is skipped.
    Returns ([(symbol, dollars)], [skip reasons]).
    """
    min_order = max(cfg.min_order_usd, BROKER_FRACTIONAL_MIN_USD)
    target = equity / cfg.max_positions
    cash_left = max(0.0, cash)
    room = max(0.0, min(cfg.max_invested_pct, 1.0) * equity - invested)
    sized, skipped = [], []
    for sym in selected:
        dollars = min(target, cfg.per_order_cap_usd, cash_left, room)
        dollars = math.floor(dollars * 100) / 100  # whole cents, rounded down
        if dollars < min_order:
            why = "cash" if cash_left < min(target, cfg.per_order_cap_usd) else "cap"
            skipped.append(f"{sym}: ${dollars:.2f} is below the ${min_order:.2f} minimum (limited by {why})")
            continue
        sized.append((sym, dollars))
        cash_left -= dollars
        room -= dollars
    return sized, skipped


def _d(x: float, q: Decimal = CENT, rounding=ROUND_HALF_UP) -> Decimal:
    return Decimal(str(x)).quantize(q, rounding=rounding)


def build_buy_orders(symbol: str, dollars: float, quote: Quote, trade_date: date,
                     cfg: Settings, fractionable: bool = True) -> list[PlannedOrder]:
    """One fractional MARKET order when the amount is under one share (the common case at $20),
    otherwise a marketable-LIMIT whole-share leg plus an optional fractional MARKET remainder.

    Webull: fractional orders are MARKET only, quantity in (0, 1], value >= $5, CORE + DAY;
    entrust AMOUNT requires the amount to be less than the price of one share.
    """
    ref = quote.buy_ref()
    if ref <= 0:
        return []
    min_order = max(cfg.min_order_usd, BROKER_FRACTIONAL_MIN_USD)
    orders: list[PlannedOrder] = []
    remaining = dollars
    limit_px = _d(ref * (1 + cfg.buy_limit_offset))
    whole = int(Decimal(str(dollars)) // limit_px) if dollars >= float(limit_px) else 0
    if whole >= 1:
        orders.append(PlannedOrder(client_order_id(trade_date, symbol, "BUY", "W"), symbol, "BUY", "LIMIT", "QTY",
                                   quantity=Decimal(whole), limit_price=limit_px, reason="entry (whole shares)"))
        remaining = dollars - whole * float(limit_px)
    # The fractional leg must stay under one share: keep a 1% margin below the reference price.
    frac_dollars = math.floor(min(remaining, ref * 0.99) * 100) / 100
    if fractionable and frac_dollars >= min_order:
        coid = client_order_id(trade_date, symbol, "BUY", "F")
        if cfg.fractional_buy_entrust == "AMOUNT":
            orders.append(PlannedOrder(coid, symbol, "BUY", "MARKET", "AMOUNT", amount=_d(frac_dollars),
                                       reason="entry (fractional, by amount)"))
        else:
            qty = _d(frac_dollars / ref, Decimal("0.00001"), ROUND_DOWN)
            if qty > 0:
                orders.append(PlannedOrder(coid, symbol, "BUY", "MARKET", "QTY", quantity=qty,
                                           reason="entry (fractional, by quantity)"))
    return orders


def build_sell_orders(position: Position, quote: Quote, trade_date: date, cfg: Settings) -> list[PlannedOrder]:
    """Sell the whole position: whole shares by marketable LIMIT, the fractional part by MARKET."""
    qty = position.quantity
    if qty <= 0:
        return []
    whole = int(qty)  # floor for positive values
    frac = qty - whole
    orders = []
    if whole >= 1:
        px = _d(quote.sell_ref() * (1 - cfg.sell_limit_offset))
        orders.append(PlannedOrder(client_order_id(trade_date, position.symbol, "SELL", "W"), position.symbol,
                                   "SELL", "LIMIT", "QTY", quantity=Decimal(whole), limit_price=px,
                                   reason="exit (whole shares)"))
    if frac > 0:
        orders.append(PlannedOrder(client_order_id(trade_date, position.symbol, "SELL", "F"), position.symbol,
                                   "SELL", "MARKET", "QTY", quantity=frac, reason="exit (fractional)"))
    return orders


def plan_orders(signals: Signals, snapshot: AccountSnapshot, quotes: dict[str, Quote], trade_date: date,
                cfg: Settings, instruments: dict[str, Instrument] | None = None) -> Plan:
    """Exits first, then ranked entries into the free slots, sized from settled cash.

    Only symbols in the universe are managed; anything else in the account is left alone.
    Sale proceeds are NOT counted as cash for same-day buys (they are unsettled).
    """
    plan = Plan()
    universe = set(cfg.universe)
    instruments = instruments or {}
    inst = lambda s: instruments.get(s, Instrument(s))
    held = {s: p for s, p in snapshot.positions.items() if s in universe and p.quantity > 0}

    # 1) exits
    exiting = set()
    for sym in signals.exits:
        if sym not in held:
            continue
        q = quotes.get(sym)
        if q is None:
            plan.skipped.append(f"{sym}: exit signal but no quote; not selling")
            continue
        if not inst(sym).can_sell:
            plan.skipped.append(f"{sym}: exit signal but broker status is {inst(sym).status}; not selling")
            continue
        plan.orders.extend(build_sell_orders(held[sym], q, trade_date, cfg))
        exiting.add(sym)

    # 2) entries
    held_after = len(held) - len(exiting)
    ranked = []
    for s in signals.entries:
        if s in held:
            continue
        if not inst(s).can_buy:
            plan.skipped.append(f"{s}: breakout but broker status is {inst(s).status} (not tradable); not buying")
            continue
        ranked.append(s)
    ranked, pair_skips = filter_pairs(ranked, set(held) - exiting, cfg.pairs)
    plan.skipped.extend(pair_skips)
    selected = select_entries(ranked, held_after, cfg.max_positions)
    for s in ranked[len(selected):]:
        plan.skipped.append(f"{s}: breakout but no free slot (max {cfg.max_positions})")
    invested = sum(p.market_value for s, p in held.items() if s not in exiting)
    equity = bot_equity(snapshot, universe)
    sized, skipped = size_entries(selected, equity, snapshot.settled_cash, invested, cfg)
    plan.skipped.extend(skipped)
    for sym, dollars in sized:
        q = quotes.get(sym)
        if q is None:
            plan.skipped.append(f"{sym}: no quote; not buying")
            continue
        legs = build_buy_orders(sym, dollars, q, trade_date, cfg, fractionable=inst(sym).fractionable)
        if not legs:
            why = "" if inst(sym).fractionable else " (not fractionable and less than one share)"
            plan.skipped.append(f"{sym}: ${dollars:.2f} could not be turned into a valid order{why}")
        plan.orders.extend(legs)

    check_plan(plan, snapshot, cfg)
    return plan


def bot_equity(snapshot: AccountSnapshot, universe: set[str]) -> float:
    """Equity used for sizing: settled cash plus the bot's own positions, never more than the
    broker's net liquidation value. Holdings outside the universe do not enlarge the bot's sizes."""
    own = snapshot.settled_cash + sum(p.market_value for s, p in snapshot.positions.items() if s in universe)
    if snapshot.net_liquidation > 0:
        return min(own, snapshot.net_liquidation)
    return own


def check_plan(plan: Plan, snapshot: AccountSnapshot, cfg: Settings) -> None:
    """Final hard checks on a whole plan. Raises SafetyViolation; never trims silently."""
    total_buy = 0.0
    sell_qty: dict[str, Decimal] = {}
    buy_val: dict[str, float] = {}
    for o in plan.orders:
        check_order(o, snapshot, cfg)
        if o.side == "BUY":
            total_buy += o.est_value
            buy_val[o.symbol] = buy_val.get(o.symbol, 0.0) + o.est_value
        else:
            sell_qty[o.symbol] = sell_qty.get(o.symbol, Decimal(0)) + (o.quantity or Decimal(0))
    for sym, q in sell_qty.items():
        if q > snapshot.positions[sym].quantity:
            raise SafetyViolation(f"selling {q} {sym} but holding {snapshot.positions[sym].quantity}")
    for sym, v in buy_val.items():
        if v > cfg.per_order_cap_usd + 1e-6:
            raise SafetyViolation(f"buying ${v:.2f} of {sym}: above the per-order cap")
        if sym in snapshot.positions and snapshot.positions[sym].quantity > 0:
            raise SafetyViolation(f"buying {sym} while already holding it (no pyramiding)")
    if total_buy > snapshot.settled_cash + 1e-6:
        raise SafetyViolation(f"buys ${total_buy:.2f} exceed settled cash ${snapshot.settled_cash:.2f}")


def check_order(o: PlannedOrder, snapshot: AccountSnapshot, cfg: Settings) -> None:
    if o.side not in ("BUY", "SELL"):
        raise SafetyViolation(f"{o.client_order_id}: side {o.side} not allowed (long only)")
    if o.symbol not in cfg.universe:
        raise SafetyViolation(f"{o.client_order_id}: {o.symbol} is not in the universe")
    if not is_bot_order_id(o.client_order_id):
        raise SafetyViolation(f"{o.client_order_id}: not a bot order id")
    if o.side == "SELL":
        held = snapshot.positions.get(o.symbol)
        sell_total = o.quantity or Decimal(0)
        if held is None or sell_total > held.quantity:
            raise SafetyViolation(f"{o.client_order_id}: selling {sell_total} {o.symbol} but holding "
                                  f"{held.quantity if held else 0} (would be a short)")
        if o.entrust_type != "QTY":
            raise SafetyViolation(f"{o.client_order_id}: sells must be by quantity")
    else:
        if o.est_value > cfg.per_order_cap_usd + 1e-6:
            raise SafetyViolation(f"{o.client_order_id}: ${o.est_value:.2f} above per-order cap")
        if o.order_type == "MARKET" and o.entrust_type == "AMOUNT" and o.amount is not None:
            if float(o.amount) < BROKER_FRACTIONAL_MIN_USD:
                raise SafetyViolation(f"{o.client_order_id}: below broker fractional minimum")
    if o.order_type == "LIMIT" and (o.limit_price is None or o.limit_price <= 0):
        raise SafetyViolation(f"{o.client_order_id}: LIMIT without a price")
    if o.order_type == "MARKET" and o.entrust_type == "QTY" and o.quantity is not None and o.quantity > 1:
        raise SafetyViolation(f"{o.client_order_id}: fractional MARKET quantity must be <= 1")
