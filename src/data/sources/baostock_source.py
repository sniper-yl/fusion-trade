"""Baostock 数据源适配器。方案 B: 取原始价 (adjustflag=3) + adj_factor。"""
import baostock as bs
import pandas as pd


def fetch_daily(code: str, start: str, end: str) -> pd.DataFrame:
    lg = bs.login()
    if lg.error_code != "0":
        raise RuntimeError(f"baostock login failed: {lg.error_msg}")
    try:
        rs = bs.query_history_k_data_plus(
            code,
            "date,code,open,high,low,close,volume,amount",
            start_date=start, end_date=end,
            frequency="d", adjustflag="3",  # 不复权 = 原始价
        )
        rows = []
        while rs.error_code == "0" and rs.next():
            rows.append(rs.get_row_data())
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows, columns=rs.fields)
        df = df.rename(columns={"date": "trade_date"})
        for c in ["open", "high", "low", "close", "volume", "amount"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df["code"] = code
        df["source"] = "post_close"
        adj = fetch_adj_factor(code)
        if not adj.empty:
            # 按除权日区间向前匹配: 每个交易日取 <= 该日的最新 adj_factor
            adj = adj.sort_values("trade_date")
            df = df.sort_values("trade_date")
            adj = adj.sort_values("trade_date")
            df = pd.merge_asof(df, adj, on="trade_date", direction="backward")
        else:
            df["adj_factor"] = None
        return df
    finally:
        bs.logout()


def fetch_adj_factor(code: str) -> pd.DataFrame:
    lg = bs.login()
    if lg.error_code != "0":
        return pd.DataFrame(columns=["trade_date", "adj_factor"])
    try:
        rs = bs.query_adjust_factor(code=code)
        rows = []
        while rs.error_code == "0" and rs.next():
            rows.append(rs.get_row_data())
        if not rows:
            return pd.DataFrame(columns=["trade_date", "adj_factor"])
        df = pd.DataFrame(rows, columns=rs.fields)
        df = df.rename(columns={"dividOperateDate": "trade_date", "backAdjustFactor": "adj_factor"})
        df["adj_factor"] = pd.to_numeric(df["adj_factor"], errors="coerce")
        return df[["trade_date", "adj_factor"]].drop_duplicates()
    finally:
        bs.logout()


def to_storage_rows(df: pd.DataFrame, vendor="baostock"):
    rows = []
    for _, r in df.iterrows():
        rows.append((
            r["code"], r["trade_date"],
            r.get("open"), r.get("high"), r.get("low"), r.get("close"),
            r.get("volume"), r.get("amount"),
            vendor,
            "post_close",
            int(r.get("filled", 0)), int(r.get("filled_span", 0)),
            r.get("adj_factor"),
        ))
    return rows
