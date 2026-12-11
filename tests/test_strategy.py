import math

import numpy as np
import pandas as pd

from donchian.strategy import add_indicators, evaluate, rank_entries, select_entries, wilder_atr

from .conftest import make_bars


def test_prior_high_excludes_signal_day_and_uses_exactly_20_sessions():
    # 30 flat bars at 100 with one spike high of 120 on bar 5 (index 4).
    closes = [100.0] * 30
    highs = [100.5] * 30
    highs[4] = 120.0
    df = add_indicators(make_bars(closes, highs=highs))
    d = list(df.index)
    # On bar index 24 the prior 20 sessions are 4..23, which include the spike.
    assert df.loc[d[24], "prior_high"] == 120.0
    # On bar index 25 the window is 5..24: the spike has rolled out.
    assert df.loc[d[25], "prior_high"] == 100.5
    # The signal day's own high never counts: make bar 26 a huge high.
    highs2 = list(highs)
    highs2[26] = 200.0
    df2 = add_indicators(make_bars(closes, highs=highs2))
    assert df2.loc[d[26], "prior_high"] == 100.5
    assert df2.loc[d[27], "prior_high"] == 200.0


def test_prior_low_excludes_signal_day_and_uses_exactly_10_sessions():
    closes = [100.0] * 25
    lows = [99.5] * 25
    lows[5] = 80.0
    df = add_indicators(make_bars(closes, lows=lows))
    d = list(df.index)
    assert df.loc[d[15], "prior_low"] == 80.0   # window 5..14
    assert df.loc[d[16], "prior_low"] == 99.5   # window 6..15
    lows2 = list(lows)
    lows2[20] = 1.0
    df2 = add_indicators(make_bars(closes, lows=lows2))
    assert df2.loc[d[20], "prior_low"] == 99.5   # own low excluded
    assert df2.loc[d[21], "prior_low"] == 1.0


def test_not_enough_history_gives_no_signal():
    df = add_indicators(make_bars([100.0] * 20))
    assert math.isnan(df["prior_high"].iloc[19])
    assert not math.isnan(add_indicators(make_bars([100.0] * 21))["prior_high"].iloc[20])


def test_entry_needs_close_strictly_above_prior_high():
    closes = [100.0] * 25
    highs = [101.0] * 25
    closes[-1] = 101.0  # equal: no entry
    ind = {"AAA": add_indicators(make_bars(closes, highs=highs))}
    day = ind["AAA"].index[-1]
    assert evaluate(ind, set(), day).entries == []
    closes[-1] = 101.01
    ind = {"AAA": add_indicators(make_bars(closes, highs=highs))}
    assert evaluate(ind, set(), day).entries == ["AAA"]
    # already held: no entry
    assert evaluate(ind, {"AAA"}, day).entries == []


def test_exit_only_when_held_and_close_below_prior_low():
    closes = [100.0] * 25
    closes[-1] = 99.0  # below prior low of 99.5
    ind = {"AAA": add_indicators(make_bars(closes))}
    day = ind["AAA"].index[-1]
    assert evaluate(ind, {"AAA"}, day).exits == ["AAA"]
    assert evaluate(ind, set(), day).exits == []


def test_wilder_atr_matches_hand_calculation():
    df = make_bars([10, 11, 12, 11, 13, 12], spread=1.0)
    atr = wilder_atr(df, 3)
    tr = [2.0, 2.0, 2.0, 2.0, 3.0, 2.0]  # high-low=2; |13.5-... | etc.
    # recompute TR exactly
    h, lo, c = df["high"].values, df["low"].values, df["close"].values
    tr = [h[0] - lo[0]] + [max(h[i] - lo[i], abs(h[i] - c[i - 1]), abs(lo[i] - c[i - 1])) for i in range(1, 6)]
    exp = [np.nan, np.nan, np.mean(tr[:3])]
    for i in range(3, 6):
        exp.append((exp[-1] * 2 + tr[i]) / 3)
    np.testing.assert_allclose(atr.values[2:], exp[2:])
    assert np.isnan(atr.values[:2]).all()


def test_ranking_by_breakout_strength_over_atr():
    def series(jump, vol):
        closes = list(100 + np.sin(np.arange(40)) * vol)
        closes[-1] = max(closes[:-1]) + vol + jump
        return add_indicators(make_bars(closes, spread=vol))
    ind = {"LOWVOL": series(1.0, 0.5), "HIGHVOL": series(1.0, 3.0), "MID": series(2.0, 1.0)}
    day = ind["MID"].index[-1]
    sig = evaluate(ind, set(), day)
    scores = {s: sig.states[s].score for s in sig.entries}
    assert sig.entries == sorted(scores, key=lambda s: -scores[s])
    assert set(sig.entries) == {"LOWVOL", "HIGHVOL", "MID"}


def test_slot_limit():
    ranked = ["A", "B", "C", "D"]
    assert select_entries(ranked, held_after_exits=3, max_positions=5) == ["A", "B"]
    assert select_entries(ranked, held_after_exits=5, max_positions=5) == []
    assert select_entries(ranked, held_after_exits=0, max_positions=5) == ranked
