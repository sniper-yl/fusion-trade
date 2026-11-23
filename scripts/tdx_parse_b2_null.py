# -*- coding: utf-8 -*-
"""
B2 假阳性检验（零假设校验）

目的：证明 tdx_parse_b2_gps.py 里的 "u32_date_hits>0" 极可能是巧合，
     不能当作「文件含日期字段」的证据。

方法：
  1. 随机 u32 命中 is_date_u32 的实测频率 p
  2. 对 B2 样本文件，按 p 计算「期望命中数」与「期望命中>0 的文件比例」
  3. 与 probe_report.json 实测值对比

真阳性应有结构：同偏移重复命中、日期随记录单调、日期集中在季末（0331/0630/0930/1231）。
"""
from __future__ import annotations

import collections
import json
import random
import struct
from pathlib import Path

CW = Path(r"D:\new_tdx\vipdoc\cw")
OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\B2_gps")


def is_date_u32(v: int) -> bool:
    if not (19900101 <= v <= 20301231):
        return False
    y, m, d = v // 10000, (v // 100) % 100, v % 100
    return 1990 <= y <= 2030 and 1 <= m <= 12 and 1 <= d <= 31


def random_p(n: int = 2_000_000) -> float:
    rng = random.Random(20261109)
    hits = sum(1 for _ in range(n) if is_date_u32(rng.getrandbits(32)))
    return hits / n


def file_scan(p: Path):
    raw = p.read_bytes()
    slots = len(raw) // 4
    hits = 0
    off_hits = collections.Counter()
    vals = []
    for i in range(slots):
        v = struct.unpack_from("<I", raw, i * 4)[0]
        if is_date_u32(v):
            hits += 1
            off_hits[i * 4] += 1
            if len(vals) < 20:
                vals.append(v)
    qend = sum(1 for v in vals if (v % 10000) in (331, 630, 930, 1231))
    return {"file": p.name, "bytes": len(raw), "slots": slots, "hits": hits,
            "repeat_offsets": sum(1 for c in off_hits.values() if c > 1),
            "sample_dates": vals, "quarter_end_in_samples": qend}


def main():
    p = random_p()
    out = {"random_hit_rate": p, "theory": 14975 / 2**32, "files": []}
    for grp in ("gpsh", "gpsz", "gpbj"):
        for f in sorted(CW.glob(f"{grp}*.dat"))[:10]:
            r = file_scan(f)
            r["expected_hits"] = round(r["slots"] * p, 2)
            out["files"].append(r)
    # 汇总
    tot_slots = sum(r["slots"] for r in out["files"])
    tot_hits = sum(r["hits"] for r in out["files"])
    out["summary"] = {
        "files_scanned": len(out["files"]),
        "total_slots": tot_slots,
        "observed_hits": tot_hits,
        "expected_hits_random": round(tot_slots * p, 1),
        "observed_per_file_mean": round(tot_hits / len(out["files"]), 2),
        "files_with_zero_hit": sum(1 for r in out["files"] if r["hits"] == 0),
        "files_with_repeat_offset": sum(1 for r in out["files"] if r["repeat_offsets"] > 0),
        "quarter_end_ratio_in_samples": round(
            sum(r["quarter_end_in_samples"] for r in out["files"]) /
            max(1, sum(len(r["sample_dates"]) for r in out["files"])), 3),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "null_hypothesis.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False, indent=1))
    print("random_p =", p, " theory =", 14975 / 2**32)


if __name__ == "__main__":
    main()
