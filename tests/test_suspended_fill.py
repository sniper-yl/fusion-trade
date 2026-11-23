import sys, os, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
from src.data.cleaning import forward_fill_ohlcv


def test_suspended_fill():
    df = pd.DataFrame({
        "code": ["sh.1"] * 5,
        "trade_date": ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09"],
        "close": [10.0, None, None, None, 13.0],
    })
    suspended = {("sh.1", datetime.date(2026, 1, 6)),
                 ("sh.1", datetime.date(2026, 1, 7)),
                 ("sh.1", datetime.date(2026, 1, 8))}
    out = forward_fill_ohlcv(df, suspended_set=suspended)
    # 3 日停牌缺口全部填充
    assert out.loc[1, "filled"] == 1
    assert out.loc[2, "filled"] == 1
    assert out.loc[3, "filled"] == 1
    # span 连续递增：第1/2/3 个填充日 span = 1/2/3
    assert out.loc[1, "filled_span"] == 1
    assert out.loc[2, "filled_span"] == 2
    assert out.loc[3, "filled_span"] == 3


def test_source_gap_not_filled():
    # 用临时库验证台账登记，避免污染生产库 quality_ledger
    import sqlite3, tempfile, os
    from src.data.storage import init_schema
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    try:
        init_schema(tmp.name)
        df = pd.DataFrame({
            "code": ["sh.1"] * 3,
            "trade_date": ["2026-01-05", "2026-01-06", "2026-01-07"],
            "close": [10.0, None, 12.0],
        })
        out = forward_fill_ohlcv(df, db_path=tmp.name)
        assert pd.isna(out.loc[1, "close"])
        assert out.loc[1, "filled"] == 0
        # quality_ledger 应有 GAP_NOT_ELIGIBLE
        c = sqlite3.connect(tmp.name)
        n = c.execute("SELECT COUNT(*) FROM quality_ledger WHERE issue_type='GAP_NOT_ELIGIBLE'").fetchone()[0]
        assert n >= 1
        c.close()
    finally:
        os.unlink(tmp.name)
