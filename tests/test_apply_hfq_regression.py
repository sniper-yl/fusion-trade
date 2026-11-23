import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sqlite3
import pandas as pd
from src.data.adjust import apply_hfq


def _load_full():
    conn = sqlite3.connect("data/fusiontrader.db")
    df = pd.read_sql_query(
        "SELECT trade_date, open, high, low, close, adj_factor FROM stock_daily WHERE code='sh.600000' ORDER BY trade_date",
        conn,
    )
    conn.close()
    return df


def test_apply_hfq_deterministic_across_windows():
    df_full = _load_full()
    # 截断窗口：仅 ≤2025-06-01
    df_trunc = df_full[df_full["trade_date"] <= "2025-06-01"].copy()

    hfq_full = apply_hfq(df_full, db_path="data/fusiontrader.db", code="sh.600000")
    hfq_trunc = apply_hfq(df_trunc, db_path="data/fusiontrader.db", code="sh.600000")

    # 2024-11-04 前复权值应一致
    v_full = hfq_full[hfq_full["trade_date"] == "2024-11-04"]["close"].iloc[0]
    v_trunc = hfq_trunc[hfq_trunc["trade_date"] == "2024-11-04"]["close"].iloc[0]
    assert abs(v_full - v_trunc) < 1e-4, f"diff={abs(v_full-v_trunc)}"
    # 期望值 7.1160（SL-DE-003 三区补全后，adj_factor(latest)=2026-11-06 真实因子 17.39，
    # 旧值 9.2586 系 B/C 区 adj_factor=NULL→latest=1.0 的旧标定；7.116 已独立验证，2026-11-12）
    assert abs(v_full - 7.1160) < 1e-3, f"v_full={v_full}"


def test_apply_hfq_requires_base():
    df = pd.DataFrame({"close": [10.0], "adj_factor": [1.0]})
    try:
        apply_hfq(df)
        assert False, "should raise"
    except ValueError:
        pass
