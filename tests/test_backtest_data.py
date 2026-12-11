from datetime import date

import numpy as np
import pandas as pd

from donchian.backtest import run_backtest
from donchian.data import bars_from_api_result, fetch_history, load_cached, save_cached, update_cache
from donchian.logs import RedactFilter

from .conftest import FakeBars, make_bars


def test_backtest_trades_on_next_open_with_slippage(cfg):
    closes = [100.0] * 25 + [105.0] + [106.0] * 5 + [90.0] + [90.0] * 3
    bars = {"AAA": make_bars(closes)}
    bars["AAA"]["open"] = bars["AAA"]["close"] + 1.0  # opens differ from closes
    res = run_backtest(bars, cfg, start=bars["AAA"].index[0])
    t = res.trades[0]
    d = list(bars["AAA"].index)
    assert t.entry_date == d[26] and np.isclose(t.entry_price, 107.0 * 1.0005)  # signal on 25, fill at 26 open
    assert t.cost == 20.0                                                         # equity 100 / 5
    assert t.exit_date == d[32] and np.isclose(t.exit_price, 91.0 * 0.9995)      # close<low on 31, sell 32 open
    assert np.isclose(res.ending_value, 80 + t.proceeds)


def test_backtest_settlement_lag_delays_cash(cfg):
    closes = [100.0] * 25 + [105.0] + [106.0] * 5 + [90.0] + [90.0] * 3
    bars = {"AAA": make_bars(closes)}
    r0 = run_backtest(bars, cfg, start=bars["AAA"].index[0])
    r1 = run_backtest(bars, cfg, start=bars["AAA"].index[0], settlement_lag=1)
    assert np.isclose(r0.ending_value, r1.ending_value)


def test_parse_api_bars_and_cache_roundtrip(cfg):
    payload = {"result": [{"symbol": "XLK", "result": [
        {"time": "2026-12-10T05:00:00.000+0000", "open": "158.80", "close": "154.20", "high": "162.10",
         "low": "153.955", "volume": "17635457"},
        {"time": "2026-12-09T05:00:00.000+0000", "open": "158.38", "close": "160.87", "high": "161.00",
         "low": "157.19", "volume": "12181381"}]}]}
    bars = bars_from_api_result(payload)
    df = bars["XLK"]
    assert list(df.index) == [date(2026, 12, 9), date(2026, 12, 10)]
    assert df.loc[date(2026, 12, 10), "low"] == 153.955
    save_cached(cfg.data_dir, "XLK", df)
    back = load_cached(cfg.data_dir, ["XLK"])["XLK"]
    pd.testing.assert_frame_equal(back, df, check_dtype=False, check_names=False)


def test_fetch_history_pages_backwards(cfg):
    full = make_bars(list(np.linspace(50, 60, 1500)), start=date(2021, 1, 4))
    src = FakeBars({"XLK": full})
    got = fetch_history(src, ["XLK"], full.index[200], full.index[-1])["XLK"]
    assert got.index[0] == full.index[200] and got.index[-1] == full.index[-1]
    assert src.requests >= 2


def test_update_cache_redownloads_after_adjustment(cfg):
    df = make_bars([100.0] * 300, start=date(2025, 1, 1))
    save_cached(cfg.data_dir, "XLK", df)
    adjusted = df.copy()
    adjusted[["open", "high", "low", "close"]] /= 2   # a 2-for-1 split restates history
    out = update_cache(FakeBars({"XLK": adjusted}), cfg.data_dir, ["XLK"], df.index[0], df.index[-1])
    assert np.isclose(out["XLK"]["close"].iloc[0], 50.0)


def test_log_redaction():
    f = RedactFilter(["supersecretvalue"])
    import logging
    r = logging.LogRecord("x", logging.INFO, "", 0, "key=%s headers {'x-app-key': 'abc123'}", ("supersecretvalue",), None)
    f.filter(r)
    assert "supersecretvalue" not in r.msg and "abc123" not in r.msg
