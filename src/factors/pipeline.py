"""S2 因子计算 + 验证流水线。"""
import os, sys, json, datetime, sqlite3
import pandas as pd
try:
    from src.data.storage import get_conn, init_schema
    from src.data.adjust import apply_hfq
    from src.indicators import compute_all as indicators_compute_all
    from . import validation, custom
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.data.storage import get_conn, init_schema
    from src.data.adjust import apply_hfq
    from src.indicators import compute_all as indicators_compute_all
    from src.factors import validation, custom


def load_hfq(code, db_path):
    conn = get_conn(db_path)
    df = pd.read_sql_query(
        "SELECT trade_date,open,high,low,close,volume,amount,adj_factor FROM stock_daily WHERE code=? ORDER BY trade_date",
        conn, params=(code,),
    )
    conn.close()
    if df.empty:
        raise ValueError(f"no data for {code}")
    if df["adj_factor"].isna().any():
        raise ValueError(f"adj_factor NULL for {code} (R1: reject)")
    hfq = apply_hfq(df, db_path=db_path, code=code)
    return hfq


def compute_factors(df):
    return indicators_compute_all(df)


def run(code, db_path="data/fusiontrader.db"):
    init_schema(db_path)
    db_path = os.path.abspath(db_path)
    hfq = load_hfq(code, db_path)
    factors, sg002_status = compute_factors(hfq)
    existing = {}
    results = []
    for name, series in factors.items():
        r = validation.validate_factor(name, series, hfq, existing_factors=existing)
        results.append(r)
        existing[name] = series
    conn = get_conn(db_path)
    ts = datetime.datetime.now().isoformat()
    # P1-3: 该 code 旧行置 is_latest=0
    conn.execute("UPDATE factor_validation_results SET is_latest=0 WHERE code=?", (code,))
    for r in results:
        conn.execute(
            """INSERT INTO factor_validation_results
               (ts,code,factor,ic,rankic,icir,t_value,ic_win_rate,monotonicity,ic_decay,
                corr_ok,passed,gates,source,is_latest,evaluation_method,turnover_value,net,
                ic_recent,ic_6m,decay_note,n_samples,cross_section_periods,min_period_n)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ts, code, r["factor"], r["ic"], r["rankic"], r["icir"], r["t_value"],
             r["ic_win_rate"], json.dumps(r["monotonicity"]), r["ic_decay"],
             1 if r["corr_ok"] else 0, None,  # B-4: 单票 passed 恒 None, 不作为准入依据
             json.dumps({**r["gates"], "note": "单票时序，不作为准入依据"}),
             "post_close", 1, r["evaluation_method"], r["turnover_value"], r["net"],
             r["ic_recent"], r["ic_6m"], r.get("decay_note"), r.get("n_samples"),
             None, None),  # 区分字段: 单票时序行恒 NULL
        )
    builtin = len([n for n in factors if n not in custom.list_custom()])
    cc = len(custom.list_custom())
    # G#3: 登记"IC 方法未校准"全局 caveat
    caveat = (
        "IC method not calibrated: single-stock time-series correlation, n=2 stocks; "
        "cross-sectional thresholds (0.03/0.5/2.0) not recalibrated; not a valid admission "
        "basis (D-9). Pending universe expansion."
    )
    conn.execute(
        "INSERT INTO factor_pool_scale (ts,builtin_count,custom_count,total_count,caveat) VALUES (?,?,?,?,?)",
        (ts, builtin, cc, builtin + cc, caveat),
    )
    conn.commit()
    conn.close()
    return {"code": code, "factors": len(factors), "sg002_status": sg002_status,
            "passed": sum(1 for r in results if r.get("passed")), "results": results,
            "n_samples": {r["factor"]: r.get("n_samples") for r in results}}


if __name__ == "__main__":
    import sys
    if sys.argv[1:]:
        codes = sys.argv[1:]
    else:
        try:
            from src.data import universe_store
            rds = universe_store.get_rebalance_dates(db_path="data/fusiontrader.db")
            codes = universe_store.load_universe(rds[-1]) if rds else ["sh.600000", "sz.000001"]
        except Exception:
            codes = ["sh.600000", "sz.000001"]
    for c in codes:
        print(run(c))
