# -*- coding: utf-8 -*-
"""
DS-DE-010 · B1 gpcw*.dat 财务报告期文件全量解析

工具：pytdx HistoryFinancialReader（须传**文件路径**，传 BytesIO 会报
      expected str, bytes or os.PathLike —— DS-DE-009 已踩过）
口径：逐期记录成功/失败/空壳；空壳（≤24B）单列，不计成功；不臆测字段语义。
前视：本族无实际公告日（DS-DE-009 B1 实测确定），产物标 as_of: unresolved。
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime
from pathlib import Path

import pandas as pd
from pytdx.reader import HistoryFinancialReader

CW = Path(r"D:\new_tdx\vipdoc\cw")
OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\B1_gpcw")
MIN_REAL_BYTES = 24  # DS-DE-009 判定：<=24B 为空壳


def md5_of(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(CW.glob("gpcw*.dat"))
    reader = HistoryFinancialReader()
    rows, fails, empties = [], [], []
    frames = []
    t0 = datetime.now()

    for p in files:
        period = p.stem.replace("gpcw", "")
        size = p.stat().st_size
        if size <= MIN_REAL_BYTES:
            empties.append({"file": p.name, "period": period, "bytes": size})
            continue
        try:
            df = reader.get_df(str(p))
            if df is None or len(df) == 0:
                fails.append({"file": p.name, "period": period, "bytes": size,
                              "error_type": "EmptyResult", "error_msg": "get_df 返回 None/空",
                              "tried": "HistoryFinancialReader().get_df(str(path))"})
                continue
            sub = df.copy()
            sub.insert(0, "period", period)
            sub.insert(1, "report_date", sub.pop("report_date"))
            frames.append(sub)
            rows.append({"file": p.name, "period": period, "bytes": size,
                         "rows": int(len(df)), "cols": int(df.shape[1]),
                         "report_date_min": str(df["report_date"].min()),
                         "report_date_max": str(df["report_date"].max())})
        except Exception as e:  # noqa: BLE001
            fails.append({"file": p.name, "period": period, "bytes": size,
                          "error_type": type(e).__name__, "error_msg": str(e)[:300],
                          "tried": "HistoryFinancialReader().get_df(str(path))"})

    out_parquet = OUT / "gpcw_all.parquet"
    if frames:
        all_df = pd.concat(frames, ignore_index=True)
        all_df.to_parquet(out_parquet, index=False, compression="zstd")
        total_rows = int(len(all_df))
        total_cols = int(all_df.shape[1])
        uniq_cols = sorted({c for c in all_df.columns})
    else:
        total_rows = total_cols = 0
        uniq_cols = []

    pd.DataFrame(rows).to_csv(OUT / "per_period_ok.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(empties).to_csv(OUT / "per_period_empty.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(fails).to_csv(OUT / "failures.csv", index=False, encoding="utf-8-sig")

    manifest = {
        "family": "B1",
        "source_dir": str(CW),
        "source_files": len(files),
        "real_files": len(rows) + len(fails),
        "ok_files": len(rows),
        "empty_shell_files": len(empties),
        "failed_files": len(fails),
        "rows_total": total_rows,
        "cols_total_max": total_cols,
        "period_min": min((r["period"] for r in rows), default=None),
        "period_max": max((r["period"] for r in rows), default=None),
        "columns_note": "report_date + col1..colN，pytdx 不给科目名映射；科目含义未确证",
        "output_files": {
            "gpcw_all.parquet": {"bytes": out_parquet.stat().st_size if out_parquet.exists() else 0,
                                 "md5": md5_of(out_parquet) if out_parquet.exists() else None},
        },
        "reader": "pytdx.reader.HistoryFinancialReader",
        "as_of": "unresolved",
        "as_of_reason": "gpcw 不含实际公告日（DS-DE-009 B1 实测：659 列逐列日期画像无一为日期主）",
        "forbidden_fields": [
            "任意列按 report_date 回填历史截面（L23 前视）",
            "col* 科目名推断（无对照表，禁止臆造）",
            "本族产物用于因子/回测/gate",
        ],
        "admission": "pending",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "elapsed_sec": round((datetime.now() - t0).total_seconds(), 1),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
