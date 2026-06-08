import pandas as pd

from app.services.backtest import BacktestService


def _signal_series(index, values):
    return pd.Series(values, index=index, dtype=bool)


def test_a_share_t_plus_one_blocks_same_day_exit():
    idx = pd.to_datetime([
        "2026-06-01 10:00:00",
        "2026-06-01 14:00:00",
        "2026-06-02 10:00:00",
    ])
    df = pd.DataFrame(
        {
            "open": [100.0, 101.0, 103.0],
            "high": [101.0, 102.0, 104.0],
            "low": [99.5, 100.5, 102.5],
            "close": [100.5, 101.5, 103.5],
            "volume": [1000, 1200, 1300],
            "high_limit": [110.0, 111.0, 113.0],
            "low_limit": [90.0, 91.0, 93.0],
            "paused": [False, False, False],
        },
        index=idx,
    )
    signals = {
        "open_long": _signal_series(idx, [True, False, False]),
        "close_long": _signal_series(idx, [False, True, True]),
        "open_short": _signal_series(idx, [False, False, False]),
        "close_short": _signal_series(idx, [False, False, False]),
    }

    equity, trades, _ = BacktestService()._simulate_trading_new_format(
        df=df,
        signals=signals,
        initial_capital=10000,
        commission=0.0,
        slippage=0.0,
        leverage=1,
        trade_direction="long",
        strategy_config={"market": "CNStock", "execution": {"signalTiming": "bar_close"}},
    )

    trade_types = [t["type"] for t in trades]
    assert trade_types == ["open_long", "close_long"]
    assert trades[1]["time"].startswith("2026-06-02")
    assert equity[-1]["value"] > 10000


def test_a_share_limit_down_blocks_exit_until_tradable_day():
    idx = pd.to_datetime([
        "2026-06-01 15:00:00",
        "2026-06-02 15:00:00",
        "2026-06-03 15:00:00",
    ])
    df = pd.DataFrame(
        {
            "open": [100.0, 90.0, 92.0],
            "high": [101.0, 90.0, 93.0],
            "low": [99.0, 90.0, 91.0],
            "close": [100.0, 90.0, 92.5],
            "volume": [1000, 800, 900],
            "high_limit": [110.0, 99.0, 101.0],
            "low_limit": [90.0, 90.0, 81.0],
            "paused": [False, False, False],
        },
        index=idx,
    )
    signals = {
        "open_long": _signal_series(idx, [True, False, False]),
        "close_long": _signal_series(idx, [False, True, True]),
        "open_short": _signal_series(idx, [False, False, False]),
        "close_short": _signal_series(idx, [False, False, False]),
    }

    _, trades, _ = BacktestService()._simulate_trading_new_format(
        df=df,
        signals=signals,
        initial_capital=10000,
        commission=0.0,
        slippage=0.0,
        leverage=1,
        trade_direction="long",
        strategy_config={"market": "CNStock", "execution": {"signalTiming": "bar_close"}},
    )

    assert [t["type"] for t in trades] == ["open_long", "close_long"]
    assert trades[1]["time"].startswith("2026-06-03")
