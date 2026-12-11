from datetime import date, datetime, timedelta
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from donchian import market
from donchian.execution import OrderJob, kill_switch_reason, resolve_dry_run, run_order_job
from donchian.portfolio import Position, Quote

from .conftest import FakeBars, FakeBroker

TRADE_DAY = date(2026, 12, 11)       # a Friday session
SIGNAL_DAY = date(2026, 12, 10)


def bars_ending(closes, end=SIGNAL_DAY):
    days, d = [], end
    while len(days) < len(closes):
        if market.is_session(d):
            days.append(d)
        d -= timedelta(days=1)
    days.reverse()
    c = np.asarray(closes, float)
    return pd.DataFrame({"open": c, "high": c + 0.5, "low": c - 0.5, "close": c, "volume": 1.0},
                        index=pd.Index(days, name="date"))


def universe_bars(breakouts=(), breakdowns=()):
    out = {}
    for s in ("XLK", "XLF", "XLV", "XLY", "XLP", "XLE", "XLI", "XLB", "XLU", "XLRE", "XLC", "GDX", "SIL", "SOXL"):
        closes = [100.0] * 60
        if s in breakouts:
            closes[-1] = 103.0
        if s in breakdowns:
            closes[-1] = 97.0
        out[s] = bars_ending(closes)
    return out


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, secs):
        self.t += timedelta(seconds=secs)


def job(cfg, broker, bars, clock, mode="paper", dry=False):
    return OrderJob(broker, FakeBars(bars), cfg, "ACCT1234", "sandbox", mode, dry, clock=clock, sleep=clock.sleep)


def at(h, m):
    return datetime(2026, 12, 11, h, m, tzinfo=market.ET)


def test_places_exits_then_entries_and_rerun_never_double_submits(cfg):
    b = FakeBroker(settled_cash=100.0, positions={"XLP": Position("XLP", Decimal("0.2"), 100.0)})
    bars = universe_bars(breakouts=["XLE", "XLK"], breakdowns=["XLP"])
    clock = Clock(at(9, 35))
    res = job(cfg, b, bars, clock).run()
    assert res.stopped is None, res.summary()
    assert [o.side for o in b.placed] == ["SELL", "BUY", "BUY"]
    assert b.placed[0].symbol == "XLP"
    assert all(o.client_order_id.startswith("DC20261211") for o in b.placed)
    first = len(b.placed)

    # Same day rerun: every id already exists at the broker -> nothing new is placed.
    b.positions = {}
    res2 = job(cfg, b, bars, Clock(at(9, 40))).run()
    assert len(b.placed) == first
    assert any("already submitted" in s for s in res2.final_status.values())


def test_kill_switch_file_blocks_everything(cfg):
    (cfg.project_dir / "KILL").write_text("")
    b = FakeBroker()
    res = job(cfg, b, universe_bars(breakouts=["XLE"]), Clock(at(9, 35))).run()
    assert "kill switch" in res.stopped and b.placed == [] and b.calls == []


def test_kill_switch_env_blocks_everything(cfg, monkeypatch):
    monkeypatch.setenv("BOT_DISABLED", "1")
    assert kill_switch_reason(cfg)
    b = FakeBroker()
    res = job(cfg, b, universe_bars(breakouts=["XLE"]), Clock(at(9, 35))).run()
    assert b.placed == [] and "kill switch" in res.stopped


def test_live_requires_env_confirmation(monkeypatch):
    assert resolve_dry_run("live", False) is True
    monkeypatch.setenv("LIVE_TRADING_CONFIRMED", "YES")  # must be exactly "yes"
    assert resolve_dry_run("live", False) is True
    monkeypatch.setenv("LIVE_TRADING_CONFIRMED", "yes")
    assert resolve_dry_run("live", False) is False
    assert resolve_dry_run("live", True) is True
    assert resolve_dry_run("signals", False) is True


def test_dry_run_places_nothing(cfg):
    b = FakeBroker()
    res = job(cfg, b, universe_bars(breakouts=["XLE"]), Clock(at(9, 35)), mode="live", dry=True).run()
    assert b.placed == [] and b.previewed == [] and res.plan.orders


@pytest.mark.parametrize("klass", ["ROTH_IRA", "FUTURES", "INDIVIDUAL_CASH"])
def test_refuses_any_account_but_individual_margin(cfg, klass):
    b = FakeBroker(account_class=klass)
    res = run_order_job(job(cfg, b, universe_bars(breakouts=["XLE"]), Clock(at(9, 35))), cfg)
    assert "AccountGuardError" in res.stopped and b.placed == []


def test_refuses_unknown_account_id(cfg):
    b = FakeBroker(account_id="SOMETHINGELSE")
    res = run_order_job(job(cfg, b, universe_bars(breakouts=["XLE"]), Clock(at(9, 35))), cfg)
    assert "AccountGuardError" in res.stopped and b.placed == []


def test_missing_account_env_refuses(monkeypatch):
    from donchian.config import ConfigError, load_credentials
    monkeypatch.setenv("WEBULL_APP_KEY", "k" * 10)
    monkeypatch.setenv("WEBULL_APP_SECRET", "s" * 10)
    monkeypatch.delenv("WEBULL_ACCOUNT_ID", raising=False)
    with pytest.raises(ConfigError):
        load_credentials("production")


def test_holiday_and_closed_market_do_nothing(cfg):
    b = FakeBroker()
    res = job(cfg, b, universe_bars(breakouts=["XLE"]), Clock(datetime(2026, 12, 25, 9, 35, tzinfo=market.ET))).run()
    assert "not a trading day" in res.stopped and b.placed == []
    res = job(cfg, b, universe_bars(breakouts=["XLE"]), Clock(at(9, 0))).run()
    assert "not open" in res.stopped and b.placed == []


def test_late_run_does_not_submit(cfg):
    b = FakeBroker()
    res = job(cfg, b, universe_bars(breakouts=["XLE"]), Clock(at(11, 0))).run()
    assert b.placed == [] and any("submit window" in w for w in res.warnings)


def test_unfilled_orders_cancelled_at_cutoff(cfg):
    b = FakeBroker(fill=False)
    clock = Clock(at(9, 35))
    res = job(cfg, b, universe_bars(breakouts=["XLE"]), clock).run()
    assert b.cancelled == ["DC20261211XLEBF"]
    assert clock.t >= at(10, 0)


def test_broker_is_source_of_truth_on_reconcile(cfg):
    from donchian.execution import StateStore
    StateStore(cfg.state_dir / "sandbox.json").save({"positions": {"XLK": "0.5"}})
    b = FakeBroker(positions={})
    res = job(cfg, b, universe_bars(), Clock(at(9, 35))).run()
    assert any("trusting broker" in w for w in res.warnings)
    assert StateStore(cfg.state_dir / "sandbox.json").load()["positions"] == {}


def test_stale_data_symbol_is_skipped(cfg):
    bars = universe_bars(breakouts=["XLE"])
    bars["XLE"] = bars["XLE"].iloc[:-1]   # no bar for the signal day
    b = FakeBroker()
    res = job(cfg, b, bars, Clock(at(9, 35))).run()
    assert b.placed == [] and any("XLE" in w for w in res.warnings)


def test_not_tradable_or_unknown_instrument_is_not_bought(cfg):
    from donchian.portfolio import Instrument
    b = FakeBroker(instruments={"XLE": Instrument("XLE", status="NT")})
    res = job(cfg, b, universe_bars(breakouts=["XLE", "SOXL"]), Clock(at(9, 35))).run()
    assert [o.symbol for o in b.placed] == ["SOXL"]
    assert any("XLE" in s and "not tradable" in s for s in res.plan.skipped)

    class NoInfo(FakeBroker):
        def instruments(self, symbols):
            return {}
    b2 = NoInfo()
    res2 = job(cfg, b2, universe_bars(breakouts=["GDX"]), Clock(at(9, 35))).run()
    assert b2.placed == [] and any("no instrument info" in w for w in res2.warnings)
