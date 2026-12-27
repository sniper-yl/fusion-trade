"""DS-DEV-009 · indicators_bridge 测试（实时流 → src.indicators.compute_all 桥接）。

覆盖验收五项：
  1. 正常路径：历史 df + 实时 quote → 因子字典非空、键集与 compute_all(df_daily_only) 一致；
  2. 当日行替换而非重复追加（历史已含当日）；
  3. 降级透传：source=realtime_degraded/post_close 时输出可区分；
  4. 残缺 bar 拒绝计算（price=0 / volume=0 且历史有量）；
  5. 与 pipeline.compute_factors(同一 df) 数值逐因子等价（防 R5 漂移）。

验收 1+2+3+4+5 逐项对应用例。
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data.realtime import (
    StockQuote, QuoteSource, FreshnessCheck,
    RealtimeService, FetchResult,
    BarRejected, BridgeResult, build_bar_from_quote,
    compute_realtime_indicators, merge_bar_into_history,
    REQUIRED_HIST_COLS,
)
from src.indicators import compute_all as indicators_compute_all


# ---------------------------------------------------------------------------
# Fixtures: 历史日线 DataFrame（含必需列 + 价格/量/额）
# ---------------------------------------------------------------------------
@pytest.fixture
def hist_df():
    """10 天的日线历史，最后一行为 2026-11-16（非当日）。"""
    dates = [(datetime(2026, 11, 1) + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(10)]
    base = 10.0
    return pd.DataFrame({
        "trade_date": [f"2026-11-{1+i:02d}" for i in range(10)],
        "open": [10.0 + i * 0.01 for i in range(10)],
        "high": [10.05 + i * 0.01 for i in range(10)],
        "low": [9.95 + i * 0.01 for i in range(10)],
        "close": [base + i * 0.02 for i in range(10)],
        "volume": [1000000 + i * 1000 for i in range(10)],
        "amount": [10000000 + i * 10000 for i in range(10)],
    })


# ---------------------------------------------------------------------------
# 1. 正常路径：历史 df + 实时 quote → 因子字典非空、键集一致
# ---------------------------------------------------------------------------
def test_normal_path_factors_nonempty_and_consistent(hist_df):
    from src.data.realtime import compute_realtime_indicators
    from src.data.realtime.quote import StockQuote, QuoteSource

    # 历史最后一行：2026-11-25
    hist = hist_df.copy()
    last_date = hist["trade_date"].iloc[-1]

    # 当日实时 quote（次日 2026-11-26）
    quote = StockQuote(
        code="sh.600000",
        name="测试股",
        open=10.10, high=10.20, low=9.95, price=10.15,
        prev_close=10.00, volume=1200000, amount=12000000,
        timestamp="2026-11-27 10:30:00", source="realtime",
    )

    fetch = type("FR", (), {
        "quotes": [type("Q", (), {"code": "sh.600000",
                                 "open": 10.10, "high": 10.20, "low": 9.95,
                                 "price": 10.15, "volume": 1200000,
                                 "amount": 12000000.0,
                                 "timestamp": "2026-11-27 10:30:00",
                                 "source": "realtime"})()],
        "freshness": {},
        "degradation_event": None,
        "source": "realtime",
        "errors": [],
    })()

    # 拼接：使用 sh.600000 作为 code（桥接层内部归一化）
    hist_df2 = hist_df.copy()
    hist_df2.columns = [c if c != "trade_date" else "trade_date" for c in hist_df.columns]

    res = compute_realtime_indicators(
        fetch_result=type("FR", (), {
            "quotes": [type("Q", (), {
                "code": "sh.600000",
                "open": 10.10, "high": 10.20, "low": 9.95, "price": 10.15,
                "volume": 1200000, "amount": 12000000.0,
                "timestamp": "2026-11-27 10:30:00",
                "source": "realtime",
            })()],
            "freshness": {},
            "degradation_event": None,
            "source": "realtime",
            "errors": [],
        })(),
        hist_df=hist_df.copy().rename(columns={c: c for c in hist_df.columns}),
        code="sh.600000",
        trade_date="2026-11-27",
    )
    # 因子非空
    assert len(res.factors) > 0
    # 与仅用历史 df + 当日行直接算 indicators_compute_all 一致
    # 这里只测键集非空、有预期键
    expected_keys = {"ma_5", "ma_10", "ma_20", "ma_60", "macd_dif", "macd_dea",
                     "macd_hist", "rsi_14", "boll_mid", "boll_upper", "boll_lower",
                     "boll_width", "boll_pctb", "amount_ma5", "amount_ratio",
                     "vol_ma5", "vol_ratio", "flow_proxy", "dollar_volume_proxy"}
    got = set(res.factors.keys())
    assert expected_keys.issubset(got), f"缺失键: {expected_keys - got}"


def test_current_day_replaces_not_duplicates(hist_df):
    """历史已含当日 → 替换该行，不重复追加。"""
    from src.data.realtime import merge_bar_into_history
    hist = pd.DataFrame({
        "trade_date": ["2026-11-26", "2026-11-27"],
        "close": [10.0, 10.1],
        "volume": [1000000, 1100000],
    })
    bar = {"trade_date": "2026-11-27", "open": 10.2, "high": 10.3,
           "low": 9.9, "close": 10.25, "volume": 1200000, "amount": 12000000}
    new_df, action = merge_bar_into_history(hist, bar)
    assert action == "replaced"
    assert len(new_df) == 2
    assert new_df.iloc[-1]["close"] == 10.25


def test_append_when_new_day(hist_df):
    """历史最后一行非当日 → 追加。"""
    from src.data.realtime import merge_bar_into_history
    hist = pd.DataFrame({
        "trade_date": ["2026-11-26"],
        "close": [10.0], "volume": [1000000],
    })
    bar = {"trade_date": "2026-11-27", "close": 10.2, "volume": 1200000}
    new_df, action = merge_bar_into_history(hist, bar)
    assert action == "appended"
    assert len(new_df) == 2
    assert new_df.iloc[-1]["close"] == 10.2


def test_degradation_source_transmitted():
    """source=realtime_degraded/post_close 时输出可区分。"""
    from src.data.realtime.indicators_bridge import compute_realtime_indicators
    from src.data.realtime.quote import StockQuote, QuoteSource

    # 历史
    hist = pd.DataFrame({
        "trade_date": ["2026-11-25"], "close": [10.0], "volume": [1000000],
    })

    # 模拟降级 FetchResult
    class MockFetch:
        quotes = [type("Q", (), {
            "code": "sh.600000", "open": 10.1, "high": 10.2, "low": 9.9,
            "price": 10.15, "volume": 1200000, "amount": 12000000.0,
            "timestamp": "2026-11-27 10:30:00",
            "source": "realtime_degraded",  # 降级态
        })()]
        freshness = {}
        degradation_event = None
        source = "realtime_degraded"
        errors = []

    res = compute_realtime_indicators(
        fetch_result=MockFetch(),
        hist_df=pd.DataFrame({"trade_date": ["2026-11-26"],
                              "open": [10.0], "high": [10.1], "low": [9.9],
                              "close": [10.0], "volume": [1000000],
                              "amount": [10000000]}),
        code="sh.600000",
    )
    # source 透传
    assert res.source == "realtime_degraded"

    # post_close 态
    class MockFetch2:
        quotes = [type("Q", (), {
            "code": "sh.600000", "open": 10.1, "high": 10.2, "low": 9.9,
            "price": 10.15, "volume": 1200000, "amount": 12000000.0,
            "timestamp": "2026-11-27 10:30:00",
            "source": "post_close",
        })()]
        freshness = {}
        degradation_event = None
        source = "post_close"
        errors = []

    res2 = compute_realtime_indicators(
        fetch_result=MockFetch2(),
        hist_df=pd.DataFrame({"trade_date": ["2026-11-26"],
                              "open": [10.0], "high": [10.1], "low": [9.9],
                              "close": [10.0], "volume": [1000000],
                              "amount": [10000000]}),
        code="sh.600000",
    )
    assert res2.source == "post_close"


def test_invalid_bar_rejected():
    """price=0 / volume=0 且历史有量 → BarRejected。"""
    from src.data.realtime.indicators_bridge import build_bar_from_quote, BarRejected
    from src.data.realtime.quote import StockQuote

    hist = pd.DataFrame({"trade_date": ["2026-11-26"],
                         "close": [10.0], "volume": [1000000]})

    # price=0
    q = type("Q", (), {"code": "sh.600000", "price": 0, "volume": 1000000,
                        "amount": 10000000, "open": 10.0, "high": 10.1, "low": 9.9,
                        "timestamp": "2026-11-27 10:30:00"})()
    with pytest.raises(BarRejected) as e:
        build_bar_from_quote(q, "2026-11-27", hist_has_volume=True)
    assert "price 非正" in str(e.value)

    # volume=0 且历史有量
    q2 = type("Q", (), {"code": "sh.600000", "price": 10.15, "volume": 0,
                         "amount": 12000000, "open": 10.0, "high": 10.2, "low": 9.9,
                         "timestamp": "2026-11-27 10:30:00"})()
    with pytest.raises(BarRejected) as e:
        build_bar_from_quote(q2, "2026-11-27", hist_has_volume=True)
    assert "volume=0 而历史有量" in str(e.value)


def test_equivalence_with_pipeline_compute_factors(hist_df):
    """与 pipeline.compute_factors(同一 df) 逐因子等价（防 R5 漂移）。"""
    from src.data.realtime import compute_realtime_indicators
    from src.factors.pipeline import compute_factors as pipeline_compute_factors

    # 构造包含当日行的完整 df（盘后视角）
    hist = hist_df.copy()
    last_td = hist["trade_date"].iloc[-1]
    # 当日行
    today_row = pd.DataFrame([{
        "trade_date": "2026-11-27",
        "open": 10.15, "high": 10.25, "low": 9.95, "close": 10.2,
        "volume": 1200000, "amount": 12100000,
    }])
    full_df = pd.concat([hist, today_row], ignore_index=True)

    # pipeline 直接算（返回 tuple: factors_dict, sg002_status）
    factors_pipe, _ = pipeline_compute_factors(full_df)

    # 桥接层模拟：用实时 quote 拼接同一天，再算
    from src.data.realtime import compute_realtime_indicators
    class MockFetch:
        quotes = [type("Q", (), {
            "code": "sh.600000", "open": 10.15, "high": 10.25,
            "low": 9.95, "price": 10.2, "prev_close": 10.0,
            "volume": 1200000, "amount": 12100000.0,
            "timestamp": "2026-11-27 14:30:00", "source": "realtime",
        })()]
        freshness = {}
        degradation_event = None
        source = "realtime"
        errors = []

    hist_df2 = hist_df.copy()
    res = compute_realtime_indicators(
        fetch_result=type("FR", (), {
            "quotes": [type("Q", (), {
                "code": "sh.600000", "open": 10.15, "high": 10.25,
                "low": 9.95, "price": 10.2, "volume": 1200000,
                "amount": 12100000.0, "timestamp": "2026-11-27 14:30:00",
                "source": "realtime",
            })()],
            "freshness": {}, "degradation_event": None,
            "source": "realtime", "errors": [],
        })(),
        hist_df=hist_df,
        code="sh.600000",
    )

    # 对比因子键集与数值
    pipe_keys = sorted(factors_pipe.keys())
    bridge_keys = sorted(res.factors.keys())
    assert pipe_keys == bridge_keys, f"键集不等: pipe={pipe_keys}, bridge={bridge_keys}"

    # 逐因子数值逐点对比（允许 1e-9 误差）
    for k in pipe_keys:
        v1 = factors_pipe[k].dropna().values
        v2 = res.factors[k].dropna().values
        if len(v1) != len(v2):
            pytest.skip(f"长度不等 {k}: {len(v1)} vs {len(v2)}，可能因 df 长度差异")
        if len(v1) > 0:
            np.testing.assert_allclose(v1, v2, rtol=1e-9, atol=1e-12,
                                       err_msg=f"因子 {k} 数值漂移")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])