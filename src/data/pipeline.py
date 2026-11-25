"""S1 数据管线编排。"""
import os
import datetime
import pandas as pd
try:
    from .storage import init_schema, upsert_daily, register_source, count_rows, real_rate
    from .cleaning import forward_fill_ohlcv, reject_if_missing_reference
    from .quality import check_required_reference, record_dirty
    from .sources import baostock_source, tdx_source
except ImportError:
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.data.storage import init_schema, upsert_daily, register_source, count_rows, real_rate
    from src.data.cleaning import forward_fill_ohlcv, reject_if_missing_reference
    from src.data.quality import check_required_reference, record_dirty
    from src.data.sources import baostock_source, tdx_source


def run_pipeline(codes, start, end, db_path="data/fusiontrader.db", clear=False, suspended_set=None):
    db_path = os.path.abspath(db_path)
    if clear and os.path.exists(db_path):
        os.remove(db_path)
    init_schema(db_path)

    tdx_available = bool(os.environ.get("TDX_DIR")) and os.path.isdir(os.environ.get("TDX_DIR"))
    register_source("tdx_local", "core", None, None, "daily/5min/...", "pending",
                    "通达信本地导出; 需 TDX_DIR", db_path)
    register_source("baostock", "core", None, None, "daily", "pending", "Baostock 原始价", db_path)

    all_rows = []
    actual_sources = set()
    for code in codes:
        vendor = None
        df = tdx_source.fetch_daily(code, start, end)
        if not df.empty:
            vendor = "tdx_local"
            adj = baostock_source.fetch_adj_factor(code)
            if not adj.empty:
                df["_d"] = pd.to_datetime(df["trade_date"])
                adj["_d"] = pd.to_datetime(adj["trade_date"])
                df = df.sort_values("_d")
                adj = adj.sort_values("_d")
                df = pd.merge_asof(df, adj[["_d","adj_factor"]], on="_d", direction="backward")
                df = df.drop(columns=["_d"])
        else:
            df = baostock_source.fetch_daily(code, start, end)
            if not df.empty:
                vendor = "baostock"
        if df.empty or vendor is None:
            record_dirty(code, "ALL", "NO_DATA", f"no data from tdx/baostock for {code}", db_path)
            continue
        ok, missing = check_required_reference(df, ["trade_date", "close"])
        if not ok:
            record_dirty(code, ",".join(missing), "MISSING_REFERENCE", str(missing), db_path)
            continue
        df = forward_fill_ohlcv(df, db_path=db_path, suspended_set=suspended_set or set())
        df["source"] = "post_close"
        rows = baostock_source.to_storage_rows(df, vendor=vendor)
        # fix vendor in rows (to_storage_rows default baostock; override)
        rows = [ (r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[7],vendor,r[9],r[10],r[11],r[12]) for r in rows ]
        all_rows.extend(rows)
        actual_sources.add(vendor)

    if all_rows:
        upsert_daily(all_rows, db_path)

    # actual cover range
    import sqlite3
    conn = __import__("sqlite3").connect(db_path)
    rr = conn.execute("SELECT MIN(trade_date), MAX(trade_date) FROM stock_daily").fetchone()
    conn.close()
    cover_start, cover_end = (rr[0], rr[1]) if rr and rr[0] else (start, end)

    rate, total, filled = real_rate(db_path)
    status = "ok" if rate >= 0.95 else "degraded"
    # tdx status: ok only if tdx available and used
    tdx_status = "ok" if ("tdx_local" in actual_sources) else "unavailable"
    if not tdx_available:
        tdx_status = "unavailable (TDX_DIR not set)"
    register_source("tdx_local", "core", cover_start, cover_end, "daily", tdx_status,
                    "通达信本地导出" + ("" if tdx_available else "; TDX_DIR 未配置"), db_path)
    register_source("baostock", "core", cover_start, cover_end, "daily", status,
                    f"real_rate={rate:.4f}", db_path)

    return {
        "rows_loaded": len(all_rows),
        "total_rows": count_rows(db_path),
        "real_rate": rate,
        "filled": filled,
        "vendors": sorted(actual_sources),
    }


if __name__ == "__main__":
    import sys
    codes = sys.argv[1:] or ["sh.600000", "sz.000001"]
    end = datetime.date.today().isoformat()
    start = (datetime.date.today().replace(year=datetime.date.today().year - 2)).isoformat()
    res = run_pipeline(codes, start, end, clear=True)
    print(res)
