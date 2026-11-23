#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-024 · D族辅助：C↔D 行业交叉校验（修复版）
D 族 tdx_blocks.json 的 stock_to_hy / industry 键里代码是 '000001.SZ' 格式，
C 族 stock_industry.parquet 已是 'sz.000001' 格式。先统一归一再比对，避免 0% 假阴性。

输出：data/tdx_parsed/D_concept/c_d_crosscheck.json
"""
import json
import pyarrow.parquet as pq
from collections import defaultdict

C_IND = "data/tdx_parsed/C_industry/stock_industry.parquet"
D_CONCEPT = "data/tdx_parsed/D_concept/tdx_industry_blocks.parquet"
TDX_BLOCKS = "D:/new_tdx/T0002/hq_cache/tdx_blocks.json"
OUT = "data/tdx_parsed/D_concept/c_d_crosscheck.json"


def norm(code):
    """统一为 EX.CODE 格式（sz.000001）。
    C 族已是 'sz.000001'（EX.CODE）；D 族 stock_to_hy 是 '000001.SZ'（CODE.EX）。
    """
    if "." not in code:
        return code
    a, b = code.split(".", 1)
    a, b = a.lower(), b.lower()
    if a in ("sh", "sz", "bj"):   # 已是 EX.CODE
        return f"{a}.{b}"
    return f"{b}.{a}"             # CODE.EX -> EX.CODE


def main():
    # C 族：code -> 通达信行业代码（tdx_industry_code，单一）
    c = pq.read_table(C_IND).to_pydict()
    c_map = {}
    for code, tdx in zip(c["code"], c["tdx_industry_code"]):
        if tdx is not None:
            c_map[norm(code)] = tdx

    # D 族（tdx_blocks.json）：stock_to_hy -> code -> [行业block_code...]
    bj = json.load(open(TDX_BLOCKS, encoding="utf-8"))
    sh = bj.get("stock_to_hy", {})
    d_map = {}
    for raw, codes in sh.items():
        d_map[norm(raw)] = set(codes)

    both = set(c_map) & set(d_map)
    only_c = set(c_map) - set(d_map)
    only_d = set(d_map) - set(c_map)
    matched = 0
    mismatched = 0
    mismatch_samples = []
    for code in both:
        # C 的单一行业码应被 D 的行业码集合包含
        if c_map[code] in d_map[code]:
            matched += 1
        else:
            mismatched += 1
            if len(mismatch_samples) < 10:
                mismatch_samples.append({
                    "code": code,
                    "C_tdx_industry": c_map[code],
                    "D_industry_set": sorted(d_map[code]),
                })

    result = {
        "method": "归一化后按 (code, 通达信行业码) 比对；C 单一行业码 ∈ D 行业码集合 即判一致",
        "C_industry_stocks": len(c_map),
        "D_stock_to_hy_stocks": len(d_map),
        "both": len(both),
        "matched": matched,
        "mismatched": mismatched,
        "match_rate": round(matched / len(both), 4) if both else None,
        "only_in_C": len(only_c),
        "only_in_D": len(only_d),
        "mismatch_samples": mismatch_samples,
        "note": "两者同源 tdxhy：D 取 tdx_blocks.json 的 industry/stock_to_hy，C 取 tdxhy.cfg；"
                "历史 0% 为格式未归一所致，非真实分歧。",
    }
    json.dump(result, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
