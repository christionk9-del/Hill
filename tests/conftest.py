"""Shared fixtures. Any attempt to open a network connection fails the test."""
from __future__ import annotations

import socket
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from donchian.config import Settings
from donchian.portfolio import AccountSnapshot, Instrument, Position, Quote
from donchian.webull_client import AccountInfo, BrokerError, OrderInfo


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def guard(*a, **k):
        raise RuntimeError("tests must not touch the network")
    monkeypatch.setattr(socket, "create_connection", guard)
    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.delenv("BOT_DISABLED", raising=False)
    monkeypatch.delenv("LIVE_TRADING_CONFIRMED", raising=False)


@pytest.fixture
def cfg(tmp_path) -> Settings:
    s = Settings(project_dir=tmp_path, data_dir=tmp_path / "bars", log_dir=tmp_path / "logs",
                 state_dir=tmp_path / "state", token_dir=tmp_path / "conf", poll_seconds=1)
    return s.validate()


def make_bars(closes, start=date(2026, 1, 2), spread=0.5, highs=None, lows=None) -> pd.DataFrame:
    """Daily bars on consecutive weekdays. high/low default to close +/- spread."""
    days, d = [], start
    while len(days) < len(closes):
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    c = np.asarray(closes, float)
    h = np.asarray(highs, float) if highs is not None else c + spread
    lo = np.asarray(lows, float) if lows is not None else c - spread
    return pd.DataFrame({"open": c, "high": h, "low": lo, "close": c, "volume": 1000.0},
                        index=pd.Index(days, name="date"))


class FakeBroker:
    """In-memory broker. Records every call; never touches the network."""

    def __init__(self, account_class="INDIVIDUAL_MARGIN", account_id="ACCT1234", settled_cash=100.0,
                 positions=None, quotes=None, fill=True, instruments=None):
        self.accounts = [AccountInfo(account_id, account_class, "MARGIN"),
                         AccountInfo("ROTH9999", "ROTH_IRA", "CASH"), AccountInfo("FUT8888", "FUTURES", "FUTURES")]
        self.settled_cash = settled_cash
        self.positions = positions or {}
        self._quotes = quotes or {}
        self.orders: dict[str, OrderInfo] = {}
        self.placed, self.previewed, self.cancelled = [], [], []
        self.fill = fill
        self._instruments = instruments or {}
        self.calls = []

    def list_accounts(self):
        self.calls.append("list_accounts")
        return self.accounts

    def snapshot(self, account_id):
        assert account_id == self.accounts[0].account_id, "bot touched another account"
        mv = sum(float(p.quantity) * p.last_price for p in self.positions.values())
        return AccountSnapshot(self.settled_cash, self.settled_cash + mv, dict(self.positions))

    def open_orders(self, account_id):
        return [o for o in self.orders.values() if not o.terminal]

    def get_order(self, account_id, coid):
        o = self.orders.get(coid)
        if o and not o.terminal and self.fill:
            o = OrderInfo(o.client_order_id, o.symbol, o.side, "FILLED", o.total_quantity, o.total_quantity, 1.0)
            self.orders[coid] = o
        return o

    def preview(self, account_id, order):
        self.previewed.append(order)
        return {}

    def place(self, account_id, order):
        assert account_id == self.accounts[0].account_id, "bot touched another account"
        if order.client_order_id in self.orders:
            raise BrokerError("duplicate client_order_id")
        self.placed.append(order)
        self.orders[order.client_order_id] = OrderInfo(order.client_order_id, order.symbol, order.side, "SUBMITTED",
                                                       order.quantity or Decimal(0), Decimal(0), 0.0)
        return {"client_order_id": order.client_order_id}

    def cancel(self, account_id, coid):
        self.cancelled.append(coid)
        o = self.orders[coid]
        self.orders[coid] = OrderInfo(coid, o.symbol, o.side, "CANCELLED", o.total_quantity, Decimal(0), 0.0)
        return {}

    def instruments(self, symbols):
        return {s: self._instruments.get(s, Instrument(s)) for s in symbols}

    def quotes(self, symbols):
        return {s: self._quotes.get(s, Quote(None, None, 50.0)) for s in symbols}


class FakeBars:
    def __init__(self, bars):
        self.bars = bars
        self.requests = 0

    def get_daily_bars(self, symbols, count, end_time_ms=None):
        self.requests += 1
        end = datetime.fromtimestamp(end_time_ms / 1000, timezone.utc).date() if end_time_ms else None
        out = {}
        for s in symbols:
            df = self.bars.get(s)
            if df is None:
                continue
            if end:
                df = df[df.index <= end]
            out[s] = df.tail(count)
        return out
