"""通达信本地数据源适配器。方案 B: 原始价，volume×100 转股。"""
import os
import struct
import pandas as pd


def _tdx_dir():
    return os.environ.get("TDX_DIR", "")


def _day_path(code):
    tdx_dir = _tdx_dir()
    if not tdx_dir or not os.path.isdir(tdx_dir):
        return None
    pure = code.split(".")[-1]
    mkt = code.split(".")[0]
    path = os.path.join(tdx_dir, "vipdoc", mkt, "lday", f"{mkt}{pure}.day")
    if os.path.exists(path):
        return path
    for root, _, files in os.walk(tdx_dir):
        for f in files:
            if f.lower() == f"{mkt}{pure}.day":
                return os.path.join(root, f)
    return None


def read_local_daily(code: str) -> pd.DataFrame:
    path = _day_path(code)
    if not path:
        return pd.DataFrame()
    records = []
    with open(path, "rb") as fh:
        data = fh.read()
    rec_size = 32
    for i in range(0, len(data), rec_size):
        chunk = data[i:i + rec_size]
        if len(chunk) < rec_size:
            break
        date_i, open_i, high_i, low_i, close_i, amount_f, vol_i, _ = struct.unpack("<IIIIIfII", chunk)
        y = date_i // 10000
        m = (date_i // 100) % 100
        d = date_i % 100
        trade_date = f"{y:04d}-{m:02d}-{d:02d}"
        records.append({
            "code": code,
            "trade_date": trade_date,
            "open": open_i / 100.0,
            "high": high_i / 100.0,
            "low": low_i / 100.0,
            "close": close_i / 100.0,
            "volume": float(vol_i),
            "amount": float(amount_f),
            "source": "post_close",
        })
    if not records:
        return pd.DataFrame()
    return pd.DataFrame(records)


def fetch_daily(code: str, start: str = None, end: str = None) -> pd.DataFrame:
    df = read_local_daily(code)
    if df.empty:
        return df
    if start:
        df = df[df["trade_date"] >= start]
    if end:
        df = df[df["trade_date"] <= end]
    return df
