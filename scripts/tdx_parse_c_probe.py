# -*- coding: utf-8 -*-
"""
DS-DE-010 - C 档: 未公开二进制 / 结构不明族 - 结构探测

验收要求 (派单 二章 C 档):
  C-1 逐族结构探测: 魔数 / 头 64 字节 / 记录长是否可推 / 有无可识别日期串 /
      是否压缩或加密容器; 三值判定 (可解 / 待解 / 非数据) + 依据
  C-2 可解者: 按 B 档同等标准全量解析 (本脚本只判定)
  C-3 待解者: 写「待解析 + 卡在哪 + 已试方法清单」, 留白即合规收口
  C-4 非数据者: 移入 D 档排除清单并给理由

R1: 禁止臆造字段 / 猜数值含义 / 用文件名当语义。判定只依据可复算的字节事实。
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
import zipfile
import zlib
from collections import Counter
from datetime import datetime
from pathlib import Path

T = Path(r"D:/new_tdx")
HQ = T / "T0002" / "hq_cache"
OUT = Path(r"D:/文档/WorkBuddy/FusionTrader/data/tdx_parsed/C_probe")


def md5_of(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def entropy(b):
    if not b:
        return 0.0
    c = Counter(b)
    n = len(b)
    return round(-sum((v / n) * math.log2(v / n) for v in c.values()), 3)


def printable_ratio(b):
    if not b:
        return 0.0
    ok = sum(1 for x in b if x in (9, 10, 13) or 32 <= x < 127 or x >= 0x80)
    return round(ok / len(b), 3)


def is_date_u32(v):
    if not (19900101 <= v <= 20301231):
        return False
    y, m, d = v // 10000, (v // 100) % 100, v % 100
    return 1990 <= y <= 2030 and 1 <= m <= 12 and 1 <= d <= 31


def probe(p, max_read=1 << 20):
    raw = p.read_bytes()
    head = raw[:65536]
    rec = {
        "file": str(p.relative_to(T)),
        "bytes": len(raw),
        "md5": md5_of(p),
        "magic_hex": raw[:8].hex(),
        "head64_hex": raw[:64].hex(),
        "entropy_64k": entropy(head),
        "printable_64k": printable_ratio(head),
    }
    try:
        rec["head64_gbk"] = raw[:64].decode("gbk", "ignore")
    except Exception:
        rec["head64_gbk"] = None
    # zip / gzip / zlib 容器判定
    rec["is_zip"] = zipfile.is_zipfile(p)
    rec["is_gzip"] = raw[:2] == b"\x1f\x8b"
    z_ok = False
    if len(raw) > 12:
        try:
            zlib.decompressobj().decompress(raw[: min(len(raw), 1 << 20)])
            z_ok = True
        except Exception:
            pass
    rec["zlib_prefix_ok"] = z_ok
    # 记录长可推性: size 的小因子
    from math import gcd
    cands = []
    for d in (4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096):
        if len(raw) % d == 0:
            cands.append(d)
    rec["size_divisible_by"] = cands
    # 4 字节日期命中
    slots = len(raw) // 4
    hits = 0
    for i in range(min(slots, max_read // 4)):
        if is_date_u32(struct.unpack_from("<I", raw, i * 4)[0]):
            hits += 1
    rec["u32_date_hits_sampled_slots"] = min(slots, max_read // 4)
    rec["u32_date_hits"] = hits
    # 定长重复模式: 取 512 字节窗口内最常见 4 字节串占比
    wins = Counter(raw[i:i + 4] for i in range(0, min(len(raw) - 4, 4096), 4))
    rec["top_4byte_pattern_ratio"] = round(wins.most_common(1)[0][1] / max(1, sum(wins.values())), 3) if wins else 0
    return rec


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    targets = [
        HQ / "sh.th2", HQ / "sz.th2", HQ / "bj.th2",
        HQ / "sh.tcu", HQ / "sz.tcu", HQ / "bj.tcu",
        HQ / "sh.tfz", HQ / "sz.tfz", HQ / "bj.tfz",
        HQ / "ds_stk.dat", HQ / "sbdiv.dat", HQ / "sbcwdata.dat",
        HQ / "hkcwdata.dat", HQ / "hkqxinfo.dat", HQ / "hkqxinfo2.dat",
        HQ / "tipinfo.dat", HQ / "shsz.tdf", HQ / "gbbq.map", HQ / "base.map",
        HQ / "zhb.zip", HQ / "shs.tnf", HQ / "szs.tnf", HQ / "bjs.tnf",
        HQ / "tdxstat.cfg", HQ / "tdxstat2.cfg",
        HQ / "profile.dat", HQ / "relation.dat",
        HQ / "infoharbor_block.dat", HQ / "spblock.dat",
    ]
    targets += sorted(HQ.glob("addcode_bj.cfg"))
    targets += sorted(HQ.glob("*.ini"))
    targets += [T / "T0002" / "signals" / x for x in
                ("datacfg.dat", "signals_sys_20001.dat")]
    targets += sorted((T / "BlockMap").glob("*.dat"))
    targets += sorted((T / "T0002" / "gs_bak").glob("*.dat"))[:3]
    targets += sorted((T / "vipdoc" / "cw").glob("*.zip"))[:2]

    out = {"generated_at": datetime.now().isoformat(timespec="seconds"), "files": []}
    for p in targets:
        if not p.exists():
            out["files"].append({"file": str(p.relative_to(T)), "status": "missing"})
            continue
        try:
            out["files"].append(probe(p))
        except Exception as e:
            out["files"].append({"file": str(p.relative_to(T)), "status": "error",
                                 "error": type(e).__name__ + ": " + str(e)[:200]})

    (OUT / "probe_report.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in out["files"]:
        if r.get("status"):
            print(f"{r['file']:42s} {r['status']}")
        else:
            print(f"{r['file']:42s} {r['bytes']:>12,d} H={r['entropy_64k']:<6} "
                  f"P={r['printable_64k']:<6} zip={r['is_zip']} gz={r['is_gzip']} "
                  f"date={r['u32_date_hits']:<6} magic={r['magic_hex']}")
    print("written:", OUT / "probe_report.json")


if __name__ == "__main__":
    main()
