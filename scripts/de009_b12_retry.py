# -*- coding: utf-8 -*-
"""DS-DE-009 B1-2 修正路：pytdx HistoryFinancialReader 传路径调用 + 逐期全量记录"""
import glob
import json
import os
import struct
import sys

cw = r"D:\new_tdx\vipdoc\cw"
OUT = "data/de009_b12_fix.json"


def main():
    from pytdx.reader.history_financial_reader import HistoryFinancialReader
    gpcw = sorted(glob.glob(os.path.join(cw, "gpcw*.dat")))
    res = {"n_files": len(gpcw), "per_period": [], "struct_probe": None}
    ok = none = err = 0
    cols_sample = None
    for p in gpcw:
        base = os.path.basename(p)
        period = base[4:12]
        size = os.path.getsize(p)
        if size <= 24:
            res["per_period"].append({"period": period, "size": size,
                                      "status": "empty_skipped"})
            continue
        try:
            df = HistoryFinancialReader().get_df(p)
            if df is None:
                res["per_period"].append({"period": period, "size": size,
                                          "status": "none"})
                none += 1
            else:
                res["per_period"].append({"period": period, "size": size,
                                          "status": "ok", "rows": len(df)})
                ok += 1
                if cols_sample is None:
                    cols_sample = {"period": period,
                                   "columns": [str(c) for c in df.columns],
                                   "row0": {str(k): str(v) for k, v in
                                            df.iloc[0].head(60).items()}
                                   if len(df) else None}
        except Exception as e:
            res["per_period"].append({"period": period, "size": size,
                                      "status": "error", "error": str(e)[:150]})
            err += 1
    res["summary"] = {"ok": ok, "none": none, "error": err,
                      "empty": sum(1 for x in res["per_period"]
                                  if x["status"] == "empty_skipped")}
    res["columns_sample"] = cols_sample
    # 结构探测（供报告"卡在哪"用）：头部 16B 各解释 + 首条记录 ASCII 代码起点
    p = os.path.join(cw, "gpcw20111231.dat")
    with open(p, "rb") as f:
        h = f.read(40)
    res["struct_probe"] = {
        "file": os.path.basename(p), "size": os.path.getsize(p),
        "u32_le_0_4": struct.unpack("<I", h[0:4])[0],
        "u32_le_4_8": struct.unpack("<I", h[4:8])[0],
        "u32_le_8_12": struct.unpack("<I", h[8:12])[0],
        "u32_le_12_16": struct.unpack("<I", h[12:16])[0],
        "ascii_at_16": h[16:22].decode("ascii", "replace"),
        "fit_n_stock_2632": (os.path.getsize(p) - 16) / 2632.0,
        "head_hex": h.hex()}
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("summary:", json.dumps(res["summary"]))
    if cols_sample:
        print("columns(%d):" % len(cols_sample["columns"]),
              ",".join(cols_sample["columns"][:30]))
    print("struct_probe:", json.dumps(res["struct_probe"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
