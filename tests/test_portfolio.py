from datetime import date
from decimal import Decimal

import pytest

from donchian.portfolio import (AccountSnapshot, PlannedOrder, Position, Quote, SafetyViolation, build_buy_orders,
                                build_sell_orders, check_plan, Plan, client_order_id, plan_orders, size_entries)
from donchian.strategy import Signals, SymbolState

D = date(2026, 12, 11)


def sig(exits=(), entries=()):
    s = Signals(date=D, exits=list(exits), entries=list(entries))
    return s


def test_client_order_id_is_deterministic_and_short():
    a = client_order_id(D, "XLRE", "BUY", "F")
    assert a == client_order_id(D, "XLRE", "BUY", "F") == "DC20261211XLREBF"
    assert len(a) <= 32 and a.isalnum()
    assert a != client_order_id(D, "XLRE", "SELL", "F")
    assert a != client_order_id(date(2026, 12, 14), "XLRE", "BUY", "F")
    with pytest.raises(SafetyViolation):
        client_order_id(D, "XLK", "SHORT", "F")


def test_sizing_equity_over_five(cfg):
    sized, skipped = size_entries(["A", "B"], equity=100, cash=100, invested=0, cfg=cfg)
    assert sized == [("A", 20.0), ("B", 20.0)] and not skipped


def test_sizing_with_too_little_cash_buys_less_then_skips(cfg):
    sized, skipped = size_entries(["A", "B", "C"], equity=100, cash=27, invested=0, cfg=cfg)
    assert sized == [("A", 20.0), ("B", 7.0)]
    assert len(skipped) == 1 and skipped[0].startswith("C")


def test_fractional_minimum_skips_small_orders(cfg):
    sized, skipped = size_entries(["A"], equity=100, cash=4.99, invested=0, cfg=cfg)
    assert sized == [] and "minimum" in skipped[0]
    sized, _ = size_entries(["A"], equity=100, cash=5.00, invested=0, cfg=cfg)
    assert sized == [("A", 5.0)]


def test_per_order_cap_and_invested_cap(cfg):
    sized, _ = size_entries(["A"], equity=1000, cash=1000, invested=0, cfg=cfg)
    assert sized == [("A", 50.0)]  # equity/5 = 200, capped at $50
    cfg.max_invested_pct = 0.5
    sized, skipped = size_entries(["A", "B", "C"], equity=100, cash=100, invested=40, cfg=cfg)
    assert sized == [("A", 10.0)]  # room = 50 - 40


def test_buy_under_one_share_is_single_fractional_market_by_amount(cfg):
    orders = build_buy_orders("XLK", 20.0, Quote(150.0, 150.1, 150.05), D, cfg)
    assert len(orders) == 1
    o = orders[0]
    assert (o.side, o.order_type, o.entrust_type, o.amount) == ("BUY", "MARKET", "AMOUNT", Decimal("20.00"))
    assert o.client_order_id == "DC20261211XLKBF"


def test_buy_over_one_share_splits_whole_limit_and_fractional_remainder(cfg):
    orders = build_buy_orders("XLRE", 50.0, Quote(19.99, 20.0, 20.0), D, cfg)
    w, f = orders
    assert (w.order_type, w.quantity, w.limit_price) == ("LIMIT", Decimal(2), Decimal("20.06"))
    assert f.order_type == "MARKET" and f.amount == Decimal("9.88")
    assert w.est_value + f.est_value <= 50.0


def test_sell_whole_position(cfg):
    p = Position("XLF", Decimal("1.37"), 50.0)
    w, f = build_sell_orders(p, Quote(50.0, 50.1, 50.0), D, cfg)
    assert (w.order_type, w.quantity, w.limit_price) == ("LIMIT", Decimal(1), Decimal("49.85"))
    assert (f.order_type, f.quantity) == ("MARKET", Decimal("0.37"))


def test_exits_processed_before_entries_free_a_slot(cfg):
    held = {s: Position(s, Decimal("0.2"), 100.0) for s in ["XLK", "XLF", "XLV", "XLY", "XLP"]}
    snap = AccountSnapshot(settled_cash=30.0, net_liquidation=130.0, positions=held)
    q = {s: Quote(None, None, 100.0) for s in cfg.universe}
    plan = plan_orders(sig(exits=["XLP"], entries=["XLE", "XLU"]), snap, q, D, cfg)
    assert [o.side for o in plan.orders] == ["SELL", "BUY"]
    assert plan.orders[0].symbol == "XLP" and plan.orders[1].symbol == "XLE"
    assert any(s.startswith("XLU") and "slot" in s for s in plan.skipped)
    # sale proceeds are unsettled: the buy is sized from the $30 settled cash only
    assert plan.orders[1].amount == Decimal("26.00")  # equity 130 / 5


def test_no_entries_when_full(cfg):
    held = {s: Position(s, Decimal("0.2"), 100.0) for s in ["XLK", "XLF", "XLV", "XLY", "XLP"]}
    snap = AccountSnapshot(settled_cash=100.0, net_liquidation=200.0, positions=held)
    plan = plan_orders(sig(entries=["XLE"]), snap, {"XLE": Quote(None, None, 90.0)}, D, cfg)
    assert plan.orders == []


def test_positions_outside_universe_are_ignored(cfg):
    snap = AccountSnapshot(settled_cash=100.0, net_liquidation=10_100.0,
                           positions={"AAPL": Position("AAPL", Decimal(50), 200.0)})
    plan = plan_orders(sig(exits=["AAPL"], entries=["XLE"]), snap, {"XLE": Quote(None, None, 90.0)}, D, cfg)
    assert [o.symbol for o in plan.orders] == ["XLE"]
    assert plan.orders[0].amount == Decimal("20.00")  # sized from bot equity ($100), not $10,100


def test_safety_rejects_short_and_overspend(cfg):
    snap = AccountSnapshot(settled_cash=10.0, net_liquidation=10.0, positions={})
    sell = PlannedOrder("DC20261211XLKSF", "XLK", "SELL", "MARKET", "QTY", quantity=Decimal("0.5"))
    with pytest.raises(SafetyViolation, match="short"):
        check_plan(Plan([sell]), snap, cfg)
    buy = PlannedOrder("DC20261211XLKBF", "XLK", "BUY", "MARKET", "AMOUNT", amount=Decimal("20"))
    with pytest.raises(SafetyViolation, match="settled cash"):
        check_plan(Plan([buy]), snap, cfg)
    big = PlannedOrder("DC20261211XLKBF", "XLK", "BUY", "MARKET", "AMOUNT", amount=Decimal("60"))
    with pytest.raises(SafetyViolation, match="cap"):
        check_plan(Plan([big]), AccountSnapshot(1000.0, 1000.0), cfg)
    other = PlannedOrder("DC20261211AAPLBF", "AAPL", "BUY", "MARKET", "AMOUNT", amount=Decimal("10"))
    with pytest.raises(SafetyViolation, match="universe"):
        check_plan(Plan([other]), AccountSnapshot(1000.0, 1000.0), cfg)


def test_config_refuses_margin_and_tiny_minimum(cfg):
    from donchian.config import ConfigError
    cfg.max_invested_pct = 1.5
    with pytest.raises(ConfigError):
        cfg.validate()
    cfg.max_invested_pct = 1.0
    cfg.min_order_usd = 1.0
    with pytest.raises(ConfigError):
        cfg.validate()


def test_default_universe_includes_gdx_sil_soxl():
    from donchian.config import DEFAULT_UNIVERSE, SECTOR_ETFS
    assert {"GDX", "SIL", "SOXL"} <= set(DEFAULT_UNIVERSE)
    assert len(SECTOR_ETFS) == 11 and set(SECTOR_ETFS) < set(DEFAULT_UNIVERSE)


def test_non_fractionable_buys_whole_shares_only(cfg):
    from donchian.portfolio import Instrument
    q = {"SOXL": Quote(None, 15.0, 15.0), "GDX": Quote(None, 60.0, 60.0)}
    inst = {"SOXL": Instrument("SOXL", fractionable=False), "GDX": Instrument("GDX", fractionable=False)}
    plan = plan_orders(sig(entries=["SOXL", "GDX"]), AccountSnapshot(100.0, 100.0), q, D, cfg, inst)
    assert [(o.symbol, o.order_type, o.quantity) for o in plan.orders] == [("SOXL", "LIMIT", Decimal(1))]
    assert any(s.startswith("GDX") and "not fractionable" in s for s in plan.skipped)


def test_inverse_etfs_are_in_default_universe_and_long_only():
    from donchian.config import DEFAULT_UNIVERSE, INVERSE_PAIRS
    assert {"SOXS", "DUST", "ERY", "SKF", "REW"} <= set(DEFAULT_UNIVERSE)
    assert all(bull in DEFAULT_UNIVERSE for bull in INVERSE_PAIRS.values())
    assert len(DEFAULT_UNIVERSE) <= 20  # one bars request


def test_never_hold_both_sides_of_a_pair(cfg):
    snap = AccountSnapshot(100.0, 120.0, {"SOXL": Position("SOXL", Decimal("0.5"), 40.0)})
    q = {s: Quote(None, None, 40.0) for s in cfg.universe}
    plan = plan_orders(sig(entries=["SOXS", "DUST"]), snap, q, D, cfg)
    assert [o.symbol for o in plan.orders] == ["DUST"]
    assert any(s.startswith("SOXS") and "opposite" in s for s in plan.skipped)
    # if SOXL exits the same day, SOXS may be bought
    plan = plan_orders(sig(exits=["SOXL"], entries=["SOXS"]), snap, q, D, cfg)
    assert [(o.side, o.symbol) for o in plan.orders] == [("SELL", "SOXL"), ("BUY", "SOXS")]
    # both sides breaking out the same day: only the higher ranked one
    plan = plan_orders(sig(entries=["GDX", "DUST"]), AccountSnapshot(100.0, 100.0), q, D, cfg)
    assert [o.symbol for o in plan.orders] == ["GDX"]


def test_paper_mode_sizing_for_100k(cfg, monkeypatch):
    from donchian.config import load_settings
    monkeypatch.delenv("BOT_PER_ORDER_CAP_USD", raising=False)
    monkeypatch.delenv("BOT_PAPER_PER_ORDER_CAP_USD", raising=False)
    assert load_settings(mode="live").per_order_cap_usd == 50.0
    paper = load_settings(mode="paper")
    assert paper.per_order_cap_usd == 25_000.0
    sized, _ = size_entries(["XLK", "SKF"], equity=100_000, cash=100_000, invested=0, cfg=paper)
    assert sized == [("XLK", 20_000.0), ("SKF", 20_000.0)]
    legs = build_buy_orders("XLK", 20_000.0, Quote(154.0, 154.2, 154.1), D, paper)
    w, f = legs
    assert (w.order_type, w.quantity, w.limit_price) == ("LIMIT", Decimal(129), Decimal("154.66"))
    assert f.order_type == "MARKET" and 5 <= float(f.amount) < 154.2
    assert w.est_value + f.est_value <= 20_000.0
