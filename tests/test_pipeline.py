import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
from src.data.cleaning import forward_fill_ohlcv, reject_if_missing_reference


def test_forward_fill_marks_filled():
    import datetime
    df = pd.DataFrame({
        "code": ["sh.1"]*5,
        "trade_date": ["2026-01-0%d" % i for i in range(1, 6)],
        "close": [10.0, None, None, 12.0, 13.0],
        "volume": [100, None, None, 120, 130],
    })
    # 2026-01-02,03 假设停牌
    suspended = {("sh.1", datetime.date(2026,1,2)), ("sh.1", datetime.date(2026,1,3))}
    out = forward_fill_ohlcv(df, suspended_set=suspended)
    assert "filled" in out.columns
    assert out.loc[1, "filled"] == 1
    assert out.loc[2, "filled"] == 1


def test_p0_2_no_real_value_wipe():
    # 超限填充仅回退被填充字段，不波及其他字段
    import datetime
    df = pd.DataFrame({
        "code": ["sh.1"]*8,
        "trade_date": ["2026-01-0%d" % i for i in range(1, 9)],
        "open": [10.0, None, None, None, None, None, None, 18.0],
        "close": [10.0, None, None, None, None, None, None, 18.0],
    })
    suspended = {("sh.1", datetime.date(2026,1,i)) for i in range(2,9)}
    out = forward_fill_ohlcv(df, suspended_set=suspended)
    # open 真实值 18.0 未被清空
    assert out.loc[7, "open"] == 18.0


def test_p0_3_gap_not_eligible():
    # 源缺口 (交易日) 不填充
    df = pd.DataFrame({
        "code": ["sh.1"]*3,
        "trade_date": ["2026-01-05", "2026-01-06", "2026-01-07"],  # Mon-Wed
        "close": [10.0, None, 12.0],
    })
    out = forward_fill_ohlcv(df)
    assert pd.isna(out.loc[1, "close"])
    assert out.loc[1, "filled"] == 0


def test_reject_missing_reference():
    df = pd.DataFrame({"trade_date": ["2026-01-01"], "close": [None]})
    assert reject_if_missing_reference(df, ["trade_date", "close"]) is False


def test_financial_not_filled():
    df = pd.DataFrame({
        "code": ["sh.1"]*3,
        "trade_date": ["2026-01-0%d" % i for i in range(1, 4)],
        "close": [10.0, None, 12.0],
        "pe": [15.0, None, 16.0],
    })
    out = forward_fill_ohlcv(df)
    # pe 不在 OHLCV, 不应被填充 (保持 None)
    assert pd.isna(out.loc[1, "pe"])
