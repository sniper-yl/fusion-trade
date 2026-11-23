# -*- coding: utf-8 -*-
"""DS-DE-013 R4：B5_codes/profile.dat 与 relation.dat pending-probe 补测。

任务要求：逐文件给出「是数据还是配置」判定 + 理由。
方法：
  1. 文件大小、记录结构（定长/变长）初判
  2. 提取可见字符串，判断内容语义（代码/名称 vs 路径/参数键名）
  3. 记录重复模式探测（结构化记录表 vs 配置文本）
  4. 与已知股票列表交叉（profile 是否含全市场代码 → 数据；是否含 ini/xml 键 → 配置）
只读探测，不修改任何源文件。产物：data/tdx_parsed/B5_codes/r4_probe_verdict.json
"""
import json
import os
import re
import struct
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "tdx_parsed", "B5_codes", "r4_probe_verdict.json")

TDX_HQ = r"D:\new_tdx\T0002\hq_cache"
FILES = {
    "profile.dat": os.path.join(TDX_HQ, "profile.dat"),
    "relation.dat": os.path.join(TDX_HQ, "relation.dat"),
}

CODE_RE = re.compile(rb"(?<![0-9A-Za-z])(0[036]\d{4}|3[013]\d{4}|6[013589]\d{4}|9[02]\d{4})(?![0-9A-Za-z])")
ASCII_RUN_RE = re.compile(rb"[\x20-\x7e]{3,}")
GBK_HINT_RE = re.compile(rb"[\xb0-\xf7][\xa1-\xfe]")


def extract_gbk_strings(data: bytes, max_n: int = 40):
    """粗略提取 GBK 中文串（双字节高位段），返回可读样本。"""
    out = []
    i = 0
    n = len(data)
    cur = bytearray()
    while i < n and len(out) < max_n:
        b = data[i]
        if 0x81 <= b <= 0xFE and i + 1 < n and 0x40 <= data[i + 1] <= 0xFE and data[i + 1] != 0x7F:
            cur += data[i:i + 2]
            i += 2
        else:
            if len(cur) >= 4:
                try:
                    s = cur.decode("gbk")
                    if any("\u4e00" <= ch <= "\u9fff" for ch in s):
                        out.append(s)
                except Exception:
                    pass
            cur = bytearray()
            i += 1
    return out


def analyze(name: str, path: str) -> dict:
    with open(path, "rb") as f:
        data = f.read()
    size = len(data)
    head = data[:64]

    # 1) 头部 32 位整数猜测（记录大小 / 记录数）
    head_u32 = list(struct.unpack("<8I", data[:32]))

    # 2) 股票代码统计
    codes = CODE_RE.findall(data)
    uniq_codes = sorted(set(c.decode() for c in codes))

    # 3) ASCII 串样本
    ascii_runs = [m.group() for m in ASCII_RUN_RE.finditer(data[:20000])]
    ascii_sample = [s.decode("ascii", "replace") for s in ascii_runs[:30]]
    ascii_total = len(ASCII_RUN_RE.findall(data))

    # 4) GBK 中文串样本
    gbk_sample = extract_gbk_strings(data[:60000], max_n=25)

    # 5) 配置类特征词扫描（ini/xml/路径键名）
    cfg_markers = [m for m in (b"[", b"]=", b"=", b".ini", b".xml", b"path", b"dir", b"version",
                               b"<", b">", b"true", b"false") if m in data[:4096]]

    # 6) 重复结构探测：找高频固定偏移的 null 分隔串步长
    #    简单做法：统计 null 终止串的间隔分布
    null_pos = []
    start = 0
    while True:
        p = data.find(b"\x00", start)
        if p < 0 or len(null_pos) > 5000:
            break
        null_pos.append(p)
        start = p + 1
    gaps = [null_pos[i + 1] - null_pos[i] for i in range(min(len(null_pos) - 1, 3000))]
    gap_hist = {}
    for g in gaps:
        gap_hist[g] = gap_hist.get(g, 0) + 1
    top_gaps = sorted(gap_hist.items(), key=lambda kv: -kv[1])[:8]

    verdict = {
        "file": name,
        "size_bytes": size,
        "head_64_hex": head.hex(),
        "head_u32_first8": head_u32,
        "stock_codes_total_hits": len(codes),
        "stock_codes_unique": len(uniq_codes),
        "stock_codes_sample": uniq_codes[:15],
        "ascii_runs_head_sample": ascii_sample,
        "ascii_runs_total_file": ascii_total,
        "gbk_strings_sample": gbk_sample,
        "config_markers_in_head": [m.decode() for m in cfg_markers],
        "null_gap_top8": top_gaps,
    }
    return verdict


def main():
    now = datetime.now(timezone(timedelta(hours=8))).isoformat()
    results = {}
    for name, path in FILES.items():
        results[name] = analyze(name, path)

    # 判定逻辑（人工口径写入脚本，判据全部来自上面的证据字段）
    results["_meta"] = {
        "probed_at": now,
        "task": "DS-DE-013 R4 pending-probe 补测",
        "method_note": "只读结构探测：代码密度/GBK语义/配置特征词/记录间隔，闸3内单次取证",
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
