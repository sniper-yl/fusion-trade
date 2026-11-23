# -*- coding: utf-8 -*-
"""
DS-DE-010 · B2 gpsh/gpsz/gpbj*.dat 个股财务文件结构探测

R1 红线：本脚本只产出「可被证据支持的结构候选」，不做语义断言。
  每一猜测必须附带可复算的检验证据（记录长整除性、日期串命中率、代码对齐率等）。
  三值判定：可解 / 待解 / 非数据。

用法：py tdx_parse_b2_gps.py [--n 600]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import struct
from datetime import datetime
from pathlib import Path

CW = Path(r"D:\new_tdx\vipdoc\cw")
OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\B2_gps")
random.seed(20261109)


def is_date_u32(v: int) -> bool:
    if not (19900101 <= v <= 20301231):
        return False
    y, m, d = v // 10000, (v // 100) % 100, v % 100
    return 1990 <= y <= 2030 and 1 <= m <= 12 and 1 <= d <= 31


def scan_layout(raw: bytes, rec_len: int, max_off: int = 64):
    """在假设记录长 rec_len 下，统计各偏移处 u32 为合法日期的命中率。"""
    n = len(raw) // rec_len
    if n < 3:
        return {}
    hits = collections.Counter()
    total = 0
    for i in range(n):
        base = i * rec_len
        for off in range(0, min(rec_len, max_off), 4):
            if base + off + 4 > len(raw):
                break
            v = struct.unpack_from("<I", raw, base + off)[0]
            if is_date_u32(v):
                hits[off] += 1
        total += 1
    return {off: (c, round(c / total, 4)) for off, c in sorted(hits.items())}


def size_factors(sizes: list[int]):
    """所有 size 的公共因子（<=4096），用于候选记录长。"""
    from math import gcd
    g = 0
    for s in sizes:
        g = gcd(g, s)
    cands = [d for d in range(4, 4097, 4) if g % d == 0]
    return g, cands


def probe_file(p: Path):
    raw = p.read_bytes()
    rec = {"file": p.name, "bytes": len(raw), "head_64_hex": raw[:64].hex()}
    # 是否含可读 ASCII 代码
    try:
        txt = raw[:64].decode("gbk")
        rec["head_gbk"] = txt
    except Exception:
        rec["head_gbk"] = None
    # u32 日期命中（整文件，按 4 字节步长）
    ndate = 0
    dvals = []
    for off in range(0, len(raw) - 4, 4):
        v = struct.unpack_from("<I", raw, off)[0]
        if is_date_u32(v):
            ndate += 1
            if len(dvals) < 8:
                dvals.append((off, v))
    rec["u32_date_hits"] = ndate
    rec["u32_date_samples"] = dvals
    rec["u32_slots"] = len(raw) // 4
    # float 合理性：短区间内 float32 是否落在 [-1e9,1e9] 且非 inf/nan
    okf = 0
    for off in range(0, min(len(raw), 4096) - 4, 4):
        f = struct.unpack_from("<f", raw, off)[0]
        if f == f and abs(f) < 1e9:
            okf += 1
    rec["float_plausible_ratio_1k"] = round(okf / max(1, (min(len(raw), 4096) // 4)), 3)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=600)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    groups = {
        "gpsh": sorted(CW.glob("gpsh*.dat")),
        "gpsz": sorted(CW.glob("gpsz*.dat")),
        "gpbj": sorted(CW.glob("gpbj*.dat")),
    }
    report = {"generated_at": datetime.now().isoformat(timespec="seconds"), "groups": {}}

    for name, files in groups.items():
        sizes = [p.stat().st_size for p in files]
        g, cands = size_factors(sizes)
        sample = random.sample(files, min(a.n, len(files)))
        probes = [probe_file(p) for p in sample]
        # 记录长候选：用样本总量的 gcd + 单个文件 size 的最小公共因子
        sd = collections.Counter(sizes).most_common(5)
        hit_rate = sum(1 for r in probes if r["u32_date_hits"] > 0) / max(1, len(probes))
        # 头部一致性：前 16 字节跨文件是否一致
        heads = collections.Counter(r["head_64_hex"][:32] for r in probes)
        report["groups"][name] = {
            "files": len(files),
            "bytes_total": sum(sizes),
            "size_min": min(sizes) if sizes else None,
            "size_max": max(sizes) if sizes else None,
            "size_median": sorted(sizes)[len(sizes) // 2] if sizes else None,
            "size_gcd": g,
            "rec_len_candidates(<=4096,4对齐)": cands[:20],
            "size_top5": sd,
            "sample_n": len(probes),
            "u32_date_hit_file_ratio": round(hit_rate, 3),
            "head16_identical_ratio": round(heads.most_common(1)[0][1] / max(1, len(probes)), 3)
            if heads else 0,
            "head_examples": [r["head_gbk"] for r in probes[:3]],
            "float_plausible_ratio_avg": round(
                sum(r["float_plausible_ratio_1k"] for r in probes) / max(1, len(probes)), 3),
            "per_file_probe": probes[:20],
        }

    # 单文件深度探测：对 3 个文件试各候选记录长的日期命中分布
    deep = {}
    for name, files in groups.items():
        if not files:
            continue
        for p in files[:3]:
            raw = p.read_bytes()
            deep[p.name] = {"bytes": len(raw), "layouts": {}}
            for rl in (16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60, 64):
                if len(raw) % rl != 0:
                    continue
                sc = scan_layout(raw, rl)
                if sc:
                    deep[p.name]["layouts"][str(rl)] = sc
    report["deep_layout_scan"] = deep

    (OUT / "probe_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "per_file_probe"}
                      for k, v in report["groups"].items()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
