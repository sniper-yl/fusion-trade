#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
DS-DE-025 · 申万官方行业分类历史补源（补 DS-DE-024 C 族申万个股映射缺口）

源：申万官方 xls（verify=False, 已实测 HTTP 200）
  https://www.swsresearch.com/swindex/pdf/SwClass2021/StockClassifyUse_stock.xls
列：[股票代码, 计入日期, 行业代码, 更新日期]  共 12,933 行

产物：data/tdx_parsed/C_industry/sw_industry_hist.parquet  (admission: pending)

关键决策（已核实，详见交付报告）：
  1) xls 行业码采用 44xxxx / 48xxxx 体系；本地 incon_tree.SWHY 采用 11xxxx 旧版体系；
     akshare sw_index_* 采用 801xxx/850xxx 指数码体系 —— 三套互不相容。
  2) 若把本地 SWHY 名称按码 join 进 xls，会产生张冠李戴的错误名称（如 51 本地=公用事业 / xls=综合），
     违反「不造假」红线。故 sw_name 字段**留空**，待 PM/守门人提供同编码（44xxxx）申万 2021 分类代码表后回填。
  3) 数据行（股票码 / 计入日期 / 行业码 / 更新日期）完整冻结；仅名称待补，可独立回填不重解析。
"""
import os, json, sqlite3, warnings
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XLS  = os.path.join(ROOT, "data/de025/StockClassifyUse_stock.xls")
OUT  = os.path.join(ROOT, "data/tdx_parsed/C_industry/sw_industry_hist.parquet")
STOCK_META = os.path.join(ROOT, "data/fusiontrader.db")
C_INDUSTRY = os.path.join(ROOT, "data/tdx_parsed/C_industry/stock_industry.parquet")

def norm_code(x) -> str:
    """000001 -> sz.000001 ；920982 -> bj.920982 ；600000 -> sh.600000"""
    c6 = f"{int(x):06d}"
    if c6.startswith("920") or c6.startswith("8") or c6.startswith("4"):
        ex = "bj"
    elif c6.startswith("60") or c6.startswith("68") or c6.startswith("900") or c6.startswith("9"):
        ex = "sh"
    elif c6.startswith("00") or c6.startswith("30") or c6.startswith("200") or c6.startswith("2"):
        ex = "sz"
    else:
        ex = "??"
    return f"{ex}.{c6}"

def main():
    # ---- 1) 读取 xls ----
    df = pd.read_excel(XLS, dtype={"股票代码": "str", "行业代码": "str"})
    df.columns = [c.strip() for c in df.columns]
    raw_rows = len(df)
    # 保真：行业码 6 位（zfill 还原前导零）
    df["行业代码"] = df["行业代码"].astype(str).str.zfill(6)
    df["股票代码"] = df["股票代码"].astype(str).str.zfill(6)
    df["计入日期"] = pd.to_datetime(df["计入日期"], errors="coerce")
    df["更新日期"] = pd.to_datetime(df["更新日期"], errors="coerce")

    # ---- 2) 归一 + 三级拆解 ----
    df["stock_code"]  = df["股票代码"].map(norm_code)
    df["raw_code"]    = df["股票代码"]
    df["sw_code"]     = df["行业代码"]
    df["sw_l1"] = df["sw_code"].str[0:2]
    df["sw_l2"] = df["sw_code"].str[2:4]
    df["sw_l3"] = df["sw_code"].str[4:6]
    df["sw_name"] = None          # 待补（编码不兼容，见模块 docstring）
    df["name_source"] = None
    df["entry_date"]  = df["计入日期"].dt.date
    df["update_date"] = df["更新日期"].dt.date
    df["admission"]   = "pending"

    out = df[["stock_code","raw_code","entry_date","sw_code","sw_l1","sw_l2","sw_l3",
              "sw_name","name_source","update_date","admission"]].copy()
    out = out.sort_values(["stock_code","entry_date"]).reset_index(drop=True)

    # ---- 3) 本地 SWHY 兼容性实测（决定是否 join 名称）----
    swhy = pq.read_table(os.path.join(ROOT,"data/tdx_parsed/C_industry/incon_tree.parquet")).to_pydict()
    swhy_codes = set(swhy["code"])
    xls_codes = set(out["sw_code"])
    overlap = xls_codes & swhy_codes
    join_yield = len(overlap) / len(xls_codes) if xls_codes else 0.0

    # ---- 4) 覆盖率 vs stock_meta（只读）----
    con = sqlite3.connect(f"file:{STOCK_META}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    meta_codes = {r[0] for r in con.execute("SELECT DISTINCT code FROM stock_meta")}
    con.close()
    xls_stocks = set(out["stock_code"])
    cov = len(xls_stocks & meta_codes) / len(meta_codes) if meta_codes else 0.0
    # 未覆盖（xls 有、stock_meta 无）
    not_in_meta = sorted(xls_stocks - meta_codes)

    # ---- 5) 与 C 族 stock_industry.parquet 交叉核对 ----
    cset = set()
    if os.path.exists(C_INDUSTRY):
        c = pq.read_table(C_INDUSTRY).to_pydict()
        cset = set(c["code"])
    cross = len(xls_stocks & cset) / len(xls_stocks) if xls_stocks else 0.0

    # ---- 6) 落盘 ----
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    pq.write_table(pa.Table.from_pandas(out, preserve_index=False), OUT)

    rep = {
        "raw_rows": raw_rows,
        "out_rows": len(out),
        "unique_stocks": len(xls_stocks),
        "sw_code_scheme": "44xxxx/48xxxx (申万 2021 分类码，非指数码)",
        "sw_name_filled": False,
        "sw_name_reason": "本地 SWHY(11xxxx旧版) 与 akshare(801xxx指数码) 均不兼容 xls(44xxxx) 编码；强行 join 张冠李戴，留空待同编码代码表回填",
        "swhy_join_yield": round(join_yield, 4),
        "swhy_overlap_codes": sorted(overlap)[:20],
        "coverage_vs_stock_meta": {
            "stock_meta_total": len(meta_codes),
            "xls_stocks": len(xls_stocks),
            "in_meta": len(xls_stocks & meta_codes),
            "coverage_rate": round(cov, 4),
            "not_in_meta_count": len(not_in_meta),
            "not_in_meta_sample": not_in_meta[:20],
        },
        "cross_check_vs_C_stock_industry": {
            "C_stocks": len(cset),
            "xls_stocks": len(xls_stocks),
            "overlap": len(xls_stocks & cset),
            "overlap_rate": round(cross, 4),
        },
        "admission": "pending",
    }
    json.dump(rep, open(os.path.join(ROOT,"data/de025/de025_report.json"),"w"),
              ensure_ascii=False, indent=2)
    print(json.dumps(rep, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
