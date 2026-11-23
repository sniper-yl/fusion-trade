# -*- coding: utf-8 -*-
"""
DS-DE-010 · A 档全量解析（只读源文件，产物落 data/tdx_parsed/）

A1 日线   vipdoc/{sh,sz,bj}/lday/*.day   struct '<IIIIIfII'  32B
A2 1分钟  vipdoc/{sh,sz,bj}/minline/*.lc1 struct '<HHfffffII' 32B
A3 5分钟  vipdoc/{sh,sz,bj}/fzline/*.lc5  struct '<HHIIIIfII' 32B
A4 除权除息 T0002/hq_cache/gbbq           pytdx GbbqReader（加密，直接用官方 reader）

设计要点
- 记录格式与 pytdx.reader 逐字段一致（daily_bar_reader / lc_min_bar_reader / min_bar_reader 已核对源码）。
  A1 的 OHLC 系数沿用 pytdx SECURITY_COEFFICIENT；未知板块（bj）pytdx 会 raise，本脚本按 market 直接给系数
  并在 manifest 显式登记所用系数，避免"静默沿用别人的判断"。
- 逐文件解析 → 累积到内存 buffer → 满 CHUNK 个文件落一个 parquet 分片。可中断续跑（done 清单）。
- 失败隔离：单文件异常记 failures.csv，不中断全局。
- 零写库：不 import 项目内任何模块，不碰 data/FusionTrader.db。

用法
  py tdx_parse_a.py --family A1 --markets sh,sz,bj [--limit N] [--chunk 400]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import struct
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

SRC = Path(r"D:\new_tdx")
OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed")
MARKETS = ["sh", "sz", "bj"]

# ---------------------------------------------------------------- 记录格式
FMT = {
    "A1": struct.Struct("<IIIIIfII"),   # date, open, high, low, close, amount(float), volume, reserved
    "A2": struct.Struct("<HHfffffII"),  # date, minute, o, h, l, c, amount, volume, reserved
    "A3": struct.Struct("<HHIIIIfII"),  # date, minute, o, h, l, c (int/100), amount, volume, reserved
}
SUBDIR = {"A1": "lday", "A2": "minline", "A3": "fzline"}
EXT = {"A1": ".day", "A2": ".lc1", "A3": ".lc5"}

# pytdx SECURITY_COEFFICIENT（daily_bar_reader.py 原文照抄），用于对拍
PYTDX_COEF = {
    "SH_A_STOCK": [0.01, 0.01], "SH_B_STOCK": [0.001, 0.01], "SH_INDEX": [0.01, 1.0],
    "SH_FUND": [0.001, 1.0], "SH_BOND": [0.001, 1.0],
    "SZ_A_STOCK": [0.01, 0.01], "SZ_B_STOCK": [0.01, 0.01], "SZ_INDEX": [0.01, 1.0],
    "SZ_FUND": [0.001, 0.01], "SZ_BOND": [0.001, 0.01],
}


def pytdx_security_type(market: str, code_head: str):
    """复刻 pytdx get_security_type 的判定表；bj 返回 None（pytdx 不支持）。"""
    if market == "sz":
        if code_head in ("00", "30"):
            return "SZ_A_STOCK"
        if code_head == "20":
            return "SZ_B_STOCK"
        if code_head == "39":
            return "SZ_INDEX"
        if code_head in ("15", "16"):
            return "SZ_FUND"
        if code_head in ("10", "11", "12", "13", "14"):
            return "SZ_BOND"
    elif market == "sh":
        if code_head == "60":
            return "SH_A_STOCK"
        if code_head == "90":
            return "SH_B_STOCK"
        if code_head in ("00", "88", "99"):
            return "SH_INDEX"
        if code_head in ("50", "51"):
            return "SH_FUND"
        if code_head in ("01", "10", "11", "12", "13", "14"):
            return "SH_BOND"
    return None


def coef_for(market: str, code: str, family: str):
    """返回 (price_coef, volume_coef, source_note)。A1 用 pytdx 表；A2/A3 reader 不做系数。"""
    if family != "A1":
        return (1.0, 1.0, "reader 原值（A2 浮点原值 / A3 OHLC 已 /100）")
    st = pytdx_security_type(market, code[:2])
    if st is not None:
        c = PYTDX_COEF[st]
        return (c[0], c[1], f"pytdx:{st}")
    # pytdx 未覆盖：bj 与 sh 的 68x(科创)/sz 的 8xx(北交无)/其它新板块
    if market == "bj":
        return (0.01, 0.01, "补充:bj 按股票 0.01/0.01（pytdx 未覆盖 bj，本单显式声明）")
    return (0.01, 0.01, "补充:未匹配 pytdx 表，按股票 0.01/0.01（显式声明，非 pytdx 原值）")


def minute_decode(num: int):
    year = num // 2048 + 2004
    month = (num % 2048) // 100
    day = (num % 2048) % 100
    return year, month, day


def hhmm_decode(num: int):
    return num // 60, num % 60


def parse_one(path: Path, family: str, market: str):
    """解析单个源文件 → 返回 (DataFrame, meta)。异常向上抛，由调用方记失败。"""
    raw = path.read_bytes()
    st = FMT[family]
    size = st.size
    n = len(raw) // size
    tail = len(raw) % size
    code = path.stem[2:] if path.stem[:2] in ("sh", "sz", "bj") else path.stem
    rows = list(st.iter_unpack(raw[: n * size]))

    if family == "A1":
        pc, vc, note = coef_for(market, code, family)
        recs = [
            (r[0], r[1] * pc, r[2] * pc, r[3] * pc, r[4] * pc, r[5], r[6] * vc)
            for r in rows
        ]
        df = pd.DataFrame(recs, columns=["date", "open", "high", "low", "close", "amount", "volume"])
    elif family == "A2":
        recs = []
        for r in rows:
            y, mo, d = minute_decode(r[0])
            hh, mi = hhmm_decode(r[1])
            recs.append((y * 10000 + mo * 100 + d, hh * 100 + mi,
                         r[2], r[3], r[4], r[5], r[6], r[7]))
        df = pd.DataFrame(recs, columns=["date", "time", "open", "high", "low", "close", "amount", "volume"])
        note = "reader 原值"
    else:  # A3
        recs = []
        for r in rows:
            y, mo, d = minute_decode(r[0])
            hh, mi = hhmm_decode(r[1])
            recs.append((y * 10000 + mo * 100 + d, hh * 100 + mi,
                         r[2] / 100, r[3] / 100, r[4] / 100, r[5] / 100, r[6], r[7]))
        df = pd.DataFrame(recs, columns=["date", "time", "open", "high", "low", "close", "amount", "volume"])
        note = "reader 原值（OHLC /100）"

    meta = {
        "rows": n, "bytes": len(raw), "tail_bytes": tail,
        "first_date": int(df["date"].iloc[0]) if n else None,
        "last_date": int(df["date"].iloc[-1]) if n else None,
        "coef_note": note,
    }
    df.insert(0, "market", market)
    df.insert(1, "code", code)
    return df, meta


def md5_of(path: Path, limit: int | None = None) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        if limit is None:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        else:
            h.update(f.read(limit))
    return h.hexdigest()


def list_files(family: str, markets: list[str]):
    out = []
    for m in markets:
        d = SRC / "vipdoc" / m / SUBDIR[family]
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if p.suffix.lower() == EXT[family]:
                out.append((m, p))
    return out


def run(family: str, markets: list[str], chunk: int, limit: int | None, resume: bool):
    outdir = OUT / f"{family}_{SUBDIR[family]}"
    outdir.mkdir(parents=True, exist_ok=True)
    shard_dir = outdir / "shards"
    shard_dir.mkdir(exist_ok=True)
    done_path = outdir / "done_shards.json"
    fail_path = outdir / "failures.csv"

    done = {}
    if resume and done_path.exists():
        done = json.loads(done_path.read_text(encoding="utf-8"))

    files = list_files(family, markets)
    if limit:
        files = files[:limit]
    total_src = len(files)
    print(f"[{family}] 源文件 {total_src} 个，市场={markets}", flush=True)

    fail_exists = fail_path.exists()
    fh = open(fail_path, "a", newline="", encoding="utf-8-sig")
    fw = csv.writer(fh)
    if not fail_exists:
        fw.writerow(["rel_path", "market", "code", "error_type", "error_msg", "tried_method"])

    stats = {m: {"files": 0, "rows": 0, "min_date": None, "max_date": None} for m in markets}
    buf, buf_meta = [], []
    n_ok = n_fail = 0
    t0 = time.time()
    shard_idx = len(done)

    def flush_shard():
        nonlocal buf, buf_meta, shard_idx
        if not buf:
            return
        df = pd.concat(buf, ignore_index=True)
        name = f"part-{shard_idx:05d}.parquet"
        target = shard_dir / name
        df.to_parquet(target, index=False, compression="zstd")
        done[name] = {
            "files": len(buf_meta),
            "rows": int(len(df)),
            "md5": md5_of(target),
            "size": target.stat().st_size,
            "meta": buf_meta,
        }
        done_path.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  shard {name}: {len(buf_meta)} files / {len(df)} rows / "
              f"{target.stat().st_size/1e6:.1f}MB", flush=True)
        buf, buf_meta = [], []
        shard_idx += 1

    for i, (m, p) in enumerate(files, 1):
        try:
            df, meta = parse_one(p, family, m)
            if meta["tail_bytes"]:
                raise ValueError(f"文件长度非 32 字节整数倍：余 {meta['tail_bytes']} 字节（尾部不完整记录未解析）")
            buf.append(df)
            buf_meta.append({"file": p.name, **meta})
            stats[m]["files"] += 1
            stats[m]["rows"] += meta["rows"]
            if meta["first_date"] is not None:
                stats[m]["min_date"] = meta["first_date"] if stats[m]["min_date"] is None \
                    else min(stats[m]["min_date"], meta["first_date"])
                stats[m]["max_date"] = meta["last_date"] if stats[m]["max_date"] is None \
                    else max(stats[m]["max_date"], meta["last_date"])
            n_ok += 1
        except Exception as e:  # noqa: BLE001 失败隔离
            n_fail += 1
            fw.writerow([str(p.relative_to(SRC)), m, p.stem, type(e).__name__, str(e)[:200],
                         "struct.iter_unpack " + FMT[family].format])
            fh.flush()
        if len(buf) >= chunk:
            flush_shard()
        if i % 1000 == 0:
            print(f"  ... {i}/{total_src} ok={n_ok} fail={n_fail} "
                  f"{time.time()-t0:.0f}s", flush=True)
    flush_shard()
    fh.close()

    out = {
        "family": family,
        "source_dir": str(SRC / "vipdoc") + "\\{" + ",".join(markets) + "}\\" + SUBDIR[family],
        "source_ext": EXT[family],
        "source_files_listed": total_src,
        "files_ok": n_ok,
        "files_failed": n_fail,
        "rows_total": sum(s["rows"] for s in stats.values()),
        "by_market": stats,
        "shards": len(done),
        "output_dir": str(outdir),
        "output_bytes": sum(v["size"] for v in done.values()),
        "elapsed_sec": round(time.time() - t0, 1),
        "record_format": FMT[family].format,
        "record_size": FMT[family].size,
        "admission": "pending",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "note": "解析≠入库：产物仅供核对，未写入任何数据库",
    }
    (outdir / "manifest.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:2000], flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=["A1", "A2", "A3"])
    ap.add_argument("--markets", default=",".join(MARKETS))
    ap.add_argument("--chunk", type=int, default=400)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--no-resume", action="store_true")
    a = ap.parse_args()
    run(a.family, a.markets.split(","), a.chunk, a.limit, not a.no_resume)


if __name__ == "__main__":
    main()
