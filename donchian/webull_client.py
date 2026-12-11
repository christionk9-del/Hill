"""Thin wrapper around the official Webull OpenAPI Python SDK (webull-openapi-python-sdk).

Everything else in the bot talks to the `Broker` interface below, so tests use a fake
and never touch the network. Endpoints used (Trading API v3 / Market Data API):
  GET  /trading/accounts/list              account_v2.get_account_list
  GET  /trading/assets/balances/get        account_v2.get_account_balance
  GET  /trading/assets/positions/list      account_v2.get_account_position
  GET  /trading/orders/open-orders/list    order_v3.list_order_open
  GET  /trading/orders/get                 order_v3.get_order_detail
  POST /trading/orders/preview             order_v3.preview_order
  POST /trading/orders/place               order_v3.place_order
  POST /trading/orders/cancel              order_v3.cancel_order
  POST /market-data/stocks/bars/list       market_data.get_batch_history_bar
  GET  /market-data/stocks/snapshots/list  market_data.get_snapshot
  GET  /trading/instruments/stocks/profiles/list  instrument.list_instruments
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Protocol

import pandas as pd

from .config import HOSTS, Credentials, Settings
from .data import bars_from_api_result
from .portfolio import AccountSnapshot, Instrument, PlannedOrder, Position, Quote

log = logging.getLogger(__name__)

TERMINAL_STATUSES = {"FILLED", "CANCELLED", "FAILED"}


@dataclass(frozen=True)
class AccountInfo:
    account_id: str
    account_class: str
    account_type: str


@dataclass(frozen=True)
class OrderInfo:
    client_order_id: str
    symbol: str
    side: str
    status: str
    total_quantity: Decimal
    filled_quantity: Decimal
    filled_price: float
    order_type: str = ""

    @property
    def terminal(self) -> bool:
        return self.status in TERMINAL_STATUSES


class BrokerError(RuntimeError):
    pass


class Broker(Protocol):
    def list_accounts(self) -> list[AccountInfo]: ...
    def snapshot(self, account_id: str) -> AccountSnapshot: ...
    def open_orders(self, account_id: str) -> list[OrderInfo]: ...
    def get_order(self, account_id: str, client_order_id: str) -> OrderInfo | None: ...
    def preview(self, account_id: str, order: PlannedOrder) -> dict: ...
    def place(self, account_id: str, order: PlannedOrder) -> dict: ...
    def cancel(self, account_id: str, client_order_id: str) -> dict: ...
    def quotes(self, symbols: list[str]) -> dict[str, Quote]: ...
    def instruments(self, symbols: list[str]) -> dict[str, Instrument]: ...


def order_payload(o: PlannedOrder) -> dict:
    """Request body for one order (Place Order API, combo_type NORMAL)."""
    body = {
        "combo_type": "NORMAL",
        "client_order_id": o.client_order_id,
        "symbol": o.symbol,
        "instrument_type": "EQUITY",
        "market": "US",
        "side": o.side,
        "order_type": o.order_type,
        "entrust_type": o.entrust_type,
        "time_in_force": "DAY",              # fractional orders: DAY only
        "support_trading_session": "CORE",   # fractional orders: regular hours only
    }
    if o.entrust_type == "AMOUNT":
        body["total_cash_amount"] = str(o.amount)
    else:
        body["quantity"] = format(o.quantity.normalize(), "f")
    if o.order_type == "LIMIT":
        body["limit_price"] = str(o.limit_price)
    return body


def _dec(x) -> Decimal:
    try:
        return Decimal(str(x)) if x not in (None, "") else Decimal(0)
    except Exception:
        return Decimal(0)


def _f(x) -> float:
    try:
        return float(x) if x not in (None, "") else 0.0
    except (TypeError, ValueError):
        return 0.0


def _order_infos(group: dict) -> list[OrderInfo]:
    out = []
    for o in group.get("orders") or []:
        out.append(OrderInfo(
            client_order_id=o.get("client_order_id") or group.get("client_order_id", ""),
            symbol=o.get("symbol", ""), side=o.get("side", ""), status=o.get("status", ""),
            total_quantity=_dec(o.get("total_quantity")), filled_quantity=_dec(o.get("filled_quantity")),
            filled_price=_f(o.get("filled_price")), order_type=o.get("order_type", "")))
    return out


class _RateLimiter:
    """Simple per-endpoint spacing. Production limits for balance/positions/order queries are 2 per 2s."""

    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self._last: dict[str, float] = {}
        self._lock = threading.Lock()

    def wait(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            gap = now - self._last.get(key, 0.0)
            if gap < self.min_interval:
                time.sleep(self.min_interval - gap)
            self._last[key] = time.monotonic()


class WebullBroker:
    """Broker + bar source backed by the official SDK."""

    def __init__(self, creds: Credentials, cfg: Settings):
        from webull.core.client import ApiClient

        self.creds = creds
        self.cfg = cfg
        self.env = creds.env
        self._limiter = _RateLimiter(1.1 if self.env == "production" else 2.1)
        cfg.log_dir.mkdir(parents=True, exist_ok=True)
        token_dir = Path(cfg.token_dir) / self.env
        token_dir.mkdir(parents=True, exist_ok=True)

        self.api = ApiClient(creds.app_key, creds.app_secret, "us", timeout=20, connect_timeout=10)
        self.api.add_endpoint("us", HOSTS[self.env])
        self.api.set_token_dir(str(token_dir))
        # Send SDK logs to a file (WARNING and up) instead of the SDK's default stdout + DEBUG file.
        self.api.set_file_logger(path=str(cfg.log_dir / f"webull_sdk_{self.env}.log"), log_level=logging.WARNING)
        self._trade = None
        self._data = None

    # -- lazy clients: creating one runs the SDK's token (2FA) initialisation --------------
    @property
    def trade(self):
        if self._trade is None:
            from webull.trade.trade_client import TradeClient
            self._trade = TradeClient(self.api)
        return self._trade

    @property
    def data(self):
        if self._data is None:
            from webull.data.data_client import DataClient
            self._data = DataClient(self.api)
        return self._data

    def _call(self, key: str, fn, *args, **kwargs):
        self._limiter.wait(key)
        for attempt in range(4):
            try:
                res = fn(*args, **kwargs)
            except Exception as e:  # SDK raises ServerException / ClientException
                status = getattr(e, "http_status", None)
                if status == 429 and attempt < 3:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise BrokerError(f"{key} failed (HTTP {status}): {type(e).__name__}: {getattr(e, 'error_code', '')} "
                                  f"{getattr(e, 'error_msg', '') or e}") from None
            if res.status_code == 429 and attempt < 3:
                time.sleep(2 * (attempt + 1))
                continue
            if res.status_code != 200:
                raise BrokerError(f"{key} returned HTTP {res.status_code}")
            return res.json()
        raise BrokerError(f"{key}: rate limited")

    # -- Broker interface -------------------------------------------------------------------
    def list_accounts(self) -> list[AccountInfo]:
        data = self._call("accounts", self.trade.account_v2.get_account_list)
        items = data if isinstance(data, list) else data.get("data") or data.get("accounts") or []
        return [AccountInfo(a.get("account_id", ""), a.get("account_class", ""), a.get("account_type", ""))
                for a in items]

    def snapshot(self, account_id: str) -> AccountSnapshot:
        bal = self._call("balance", self.trade.account_v2.get_account_balance, account_id)
        settled = None
        for a in bal.get("account_currency_assets") or []:
            if (a.get("currency") or "").upper() == "USD":
                settled = a.get("settled_cash")
        if settled in (None, ""):
            log.warning("balance has no USD settled_cash; treating settled cash as 0 (no buys)")
        net_liq = _f(bal.get("total_net_liquidation_value"))
        pos = self._call("positions", self.trade.account_v2.get_account_position, account_id)
        items = pos if isinstance(pos, list) else pos.get("data") or pos.get("holdings") or []
        positions = {}
        for p in items:
            if (p.get("instrument_type") or "EQUITY").upper() not in ("EQUITY", "STOCK", "ETF"):
                continue
            q = _dec(p.get("quantity"))
            if q == 0:
                continue
            sym = p.get("symbol", "")
            positions[sym] = Position(sym, q, _f(p.get("last_price")), _f(p.get("cost_price")))
        return AccountSnapshot(settled_cash=_f(settled), net_liquidation=net_liq, positions=positions)

    def open_orders(self, account_id: str) -> list[OrderInfo]:
        out, key = [], None
        for _ in range(20):
            data = self._call("open_orders", self.trade.order_v3.list_order_open, account_id, pagination_key=key)
            for g in data.get("data") or []:
                out.extend(_order_infos(g))
            key = data.get("pagination_key")
            if not key:
                break
        return out

    def get_order(self, account_id: str, client_order_id: str) -> OrderInfo | None:
        try:
            data = self._call("order_detail", self.trade.order_v3.get_order_detail, account_id, client_order_id)
        except BrokerError as e:
            if "NOT_FOUND" in str(e).upper() or "404" in str(e) or "417" in str(e):
                return None
            raise
        infos = _order_infos(data or {})
        for i in infos:
            if i.client_order_id == client_order_id:
                return i
        return infos[0] if infos else None

    def preview(self, account_id: str, order: PlannedOrder) -> dict:
        return self._call("preview", self.trade.order_v3.preview_order, account_id, [order_payload(order)])

    def place(self, account_id: str, order: PlannedOrder) -> dict:
        return self._call("place", self.trade.order_v3.place_order, account_id, [order_payload(order)])

    def cancel(self, account_id: str, client_order_id: str) -> dict:
        return self._call("cancel", self.trade.order_v3.cancel_order, account_id, client_order_id)

    def quotes(self, symbols: list[str]) -> dict[str, Quote]:
        out = {}
        for i in range(0, len(symbols), 20):
            batch = symbols[i:i + 20]
            data = self._call("snapshot", self.data.market_data.get_snapshot, ",".join(batch), "US_ETF")
            items = data if isinstance(data, list) else data.get("result") or data.get("data") or []
            for s in items:
                last = _f(s.get("price")) or _f(s.get("close"))
                if last > 0:
                    out[s.get("symbol")] = Quote(bid=_f(s.get("bid")) or None, ask=_f(s.get("ask")) or None, last=last)
        return out

    def instruments(self, symbols: list[str]) -> dict[str, Instrument]:
        """Tradable status and fractionable flag (GET /trading/instruments/stocks/profiles/list)."""
        out = {}
        for i in range(0, len(symbols), 100):
            batch = symbols[i:i + 100]
            data = self._call("instruments", self.data.instrument.list_instruments, symbols=",".join(batch),
                              category="US_STOCK")
            items = data if isinstance(data, list) else data.get("data") or []
            for it in items:
                sym = it.get("symbol")
                if not sym:
                    continue
                frac = it.get("fractionable")
                out[sym] = Instrument(sym, status=it.get("status") or "NT",
                                      fractionable=frac is True or str(frac).lower() == "true",
                                      leveraged_factor=_f(it.get("etf_leveraged_factor")))
        return out

    # -- BarSource ---------------------------------------------------------------------------
    def get_daily_bars(self, symbols: list[str], count: int, end_time_ms: int | None = None) -> dict[str, pd.DataFrame]:
        data = self._call("bars", self.data.market_data.get_batch_history_bar, symbols, "US_ETF", "D",
                          count=str(count), real_time_required=True, trading_sessions="RTH", end_time=end_time_ms)
        return bars_from_api_result(data)

    def keepalive(self) -> None:
        """Any signed call keeps a 2FA token valid (it lapses after 15 days without calls)."""
        self.list_accounts()
