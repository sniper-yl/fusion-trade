# -*- coding: utf-8 -*-
"""DS-DE-009 B1-2 补充：gpcw 658 列画像——找「日期形态」列（回答有无公告日字段）

启发式：逐列统计非零值中落在 [19900101, 20301231] 且前 4 位∈19xx/20xx、月日合法的占比。
某列若 >80% 非零值都是合法 YYYYMMDD 日期形态 → 标为「候选日期列」，再人工核语义。
"""
import io
import json
import os
import struct
import sys

import pandas as pd
from pytdx.reader.history_financial_reader import HistoryFinancialReader


def looks_like_date(v):
    try:
        iv = int(v)
    except (ValueError, TypeError):
        return False
    if not (19900101 <= iv <= 20301231):
        return False
    y, md = divmod(iv, 10000)
    if y < 1990 or y > 2030:
        return False
    m, d = divmod(md, 100)
    return 1 <= m <= 12 and 1 <= d <= 31


def profile(path):
    df = HistoryFinancialReader().get_df(path)
    out = {"file": os.path.basename(path), "rows": len(df), "date_cols": []}
    for c in df.columns:
        if c == "report_date":
            continue
        s = pd.to_numeric(df[c], errors="coerce").dropna()
        s = s[s != 0]
        if len(s) < 20:
            continue
        hit = s.map(looks_like_date).mean()
        if hit > 0.8:
            out["date_cols"].append({"col": c, "n_nonzero": int(len(s)),
                                     "date_shape_ratio": round(float(hit), 3),
                                     "sample": [int(x) for x in s.head(5)]})
    out["n_cols_scanned"] = len(df.columns) - 1
    return out, df


def main():
    cw = r"D:\new_tdx\vipdoc\cw"
    res = []
    periods = ["gpcw20241231.dat", "gpcw20250930.dat", "gpcw20260630.dat",
               "gpcw20161231.dat"]
    dfs = {}
    for p in periods:
        fp = os.path.join(cw, p)
        if not os.path.exists(fp):
            res.append({"file": p, "missing": True})
            continue
        r, df = profile(fp)
        res.append(r)
        dfs[p] = df
        print(p, "rows=%d 候选日期列=%d: %s" %
              (r["rows"], len(r["date_cols"]),
               [d["col"] for d in r["date_cols"]]))
    out = {"probe_time": __import__("time").strftime("%Y-%m-%d %H:%M:%S"),
           "purpose": "658列画像找日期形态列（判定gpcw是否自带公告日）",
           "results": res}
    # 对候选列：给出该列在最新年报期的取值分布（判断像报告期末日、更新日期还是公告日）
    for p, df in dfs.items():
        for c in [d["col"] for d in next(r for r in res if r["file"] == p)["date_cols"]]:
            s = pd.to_numeric(df[c], errors="coerce").dropna()
            s = s[s != 0]
            vc = s.astype("int64").value_counts().head(8)
            out.setdefault("candidate_detail", []).append(
                {"file": p, "col": c, "top_values": {str(k): int(v) for k, v in vc.items()},
                 "n_unique": int(s.nunique())})
    json.dump(out, open("data/de009_b12_cols.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(out.get("candidate_detail", []), ensure_ascii=False, indent=1)[:1500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
