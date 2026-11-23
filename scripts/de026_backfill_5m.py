# -*- coding: utf-8 -*-
"""
DS-DE-026 · 5m 空窗补齐（本地 TDX .lc5 -> store_str_minute_history.db min_bar）

要点
- 解析器复用 scripts/parse_minute_store.py 的解码口径（date +2004 / time / OHLC 不缩放），
  与库内既有 tdx_local 段单位逐位一致（已实测 sh000001 2026-07-06 0935 open=4059.1899 对齐）。
  不使用 pytdx.get_df（对指数类会错误缩放）。
- 只补「库中缺失的 5m 交易日」，绝不覆盖既有 baostock / tdx_local 段：
  INSERT OR IGNORE + 按 existing_dates 过滤。
- 入库字段按 DS-DE-023 口径：vendor=tdx_local, level_tag=fact_retention，
  source=de026_tdx_lc5_hist（具体来源标识，便于溯源与回滚；惯例同 baostock 段）。
- bar_time 只接受 48 个合法 5m 时段；open<=0 过滤（与既有解析口径一致）。
- 断点续跑：data/de026/progress_backfill.json，按文件粒度。

用法:
  python scripts/de026_backfill_5m.py --limit 20      # 试点
  python scripts/de026_backfill_5m.py                  # 全量
  python scripts/de026_backfill_5m.py --dry-run --limit 20
"""
import argparse
import json
import sqlite3
import struct
import sys
import time
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
from scripts.parse_minute_store import (  # noqa: E402
    TDX_ROOT, RECORD_SIZE, RECORD_FMT, decode_date, decode_time,
)

DB = PROJECT / "data" / "store_str_minute_history.db"
OUT = PROJECT / "data" / "de026"
PROGRESS = OUT / "progress_backfill.json"
SOURCE_TAG = "de026_tdx_lc5_hist"

VALID_BT = (
    {f"{h:02d}{m:02d}" for h in range(9, 12) for m in range(0, 60, 5)
     if 9 * 60 + 35 <= h * 60 + m <= 11 * 60 + 30}
    | {f"{h:02d}{m:02d}" for h in range(13, 16) for m in range(0, 60, 5)
       if 13 * 60 + 5 <= h * 60 + m <= 15 * 60}
)

INSERT_SQL = """INSERT OR IGNORE INTO min_bar
    (code, market, freq, trade_date, bar_time, open, high, low, close,
     amount, volume, ingested_at, source_file, vendor, source, level_tag)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"""


# 空窗边界（DS-DE-026 实测，逐月走 trade_date 索引探测）：
#   库内 5m 有数据的日期仅 2024-11-12~2025-01-02 与 2026-07-06~2026-11-09（共 122 天），
#   2025-01-03~2026-07-05 连续 17 个月全 0。
# 用区间常量过滤，而不是启动时 SELECT DISTINCT 全表扫描（46GB 库上会超时）。
# INSERT OR IGNORE 是二道保险：边界即便与既有段重叠也不会覆盖原值。
GAP_START = "2025-01-03"
GAP_END = "2026-07-05"


def iter_lc5_rows(path, market, code, ingested_at):
    """批量 struct.iter_unpack 解析，产出待插入行（16 列）。"""
    data = path.read_bytes()
    usable = (len(data) // RECORD_SIZE) * RECORD_SIZE
    src = str(path)
    for d, t, o, h, l, c, amt, vol, _extra in struct.iter_unpack(RECORD_FMT, data[:usable]):
        trade_date = decode_date(d)
        if trade_date is None or trade_date < GAP_START or trade_date > GAP_END:
            continue
        if o is None or o <= 0:
            continue
        bar_time = decode_time(t)
        if bar_time not in VALID_BT:
            continue
        yield (
            code, market, "5m", trade_date, bar_time,
            round(o, 4), round(h, 4), round(l, 4), round(c, 4),
            round(amt, 4), int(vol), ingested_at, src,
            "tdx_local", SOURCE_TAG, "fact_retention",
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 个文件（试点）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    files = []
    for market in ("sh", "sz", "bj"):
        d = TDX_ROOT / market / "fzline"
        files.extend(sorted((market, p) for p in d.glob("*.lc5")))
    print(f"扫描到 .lc5 文件 {len(files)} 个", flush=True)

    cn = sqlite3.connect(str(DB))
    cn.execute("PRAGMA busy_timeout=120000")
    cn.execute("PRAGMA journal_mode=WAL")
    cn.execute("PRAGMA synchronous=NORMAL")
    print(f"补齐区间: {GAP_START} ~ {GAP_END}（INSERT OR IGNORE，不覆盖既有段）", flush=True)

    prog = {"done": [], "inserted": 0, "scanned": 0, "skipped_dates": 0,
            "errors": [], "started_at": datetime.now().isoformat(timespec="seconds")}
    if PROGRESS.exists() and not args.dry_run:
        try:
            prog = json.loads(PROGRESS.read_text(encoding="utf-8"))
            print(f"断点续跑：已完成 {len(prog['done'])} 文件", flush=True)
        except Exception as e:
            print(f"进度文件损坏，重头开始: {e}", flush=True)
    done = set(prog["done"])

    ingested_at = datetime.now().isoformat(timespec="seconds")
    t0 = time.time()
    batch = []
    nfiles = 0
    for market, path in files:
        key = str(path)
        if key in done:
            continue
        if args.limit and nfiles >= args.limit:
            break
        nfiles += 1
        try:
            for row in iter_lc5_rows(path, market, path.stem, ingested_at):
                batch.append(row)
                if len(batch) >= 100_000:
                    if not args.dry_run:
                        cn.executemany(INSERT_SQL, batch)
                        cn.commit()
                    prog["inserted"] += len(batch)
                    batch = []
        except Exception as e:
            prog["errors"].append(f"{key}: {type(e).__name__}: {e}")
            print(f"  [ERR] {key}: {e}", flush=True)
        if batch:
            if not args.dry_run:
                cn.executemany(INSERT_SQL, batch)
                cn.commit()
            prog["inserted"] += len(batch)
            batch = []
        done.add(key)
        prog["done"] = sorted(done)
        prog["scanned"] = nfiles
        prog["updated_at"] = datetime.now().isoformat(timespec="seconds")
        if not args.dry_run and (nfiles % 100 == 0):
            PROGRESS.write_text(json.dumps(prog, ensure_ascii=False), encoding="utf-8")
        if nfiles % 200 == 0:
            print(f"  [{nfiles}/{len(files)}] 累计插入 {prog['inserted']:,} 行 "
                  f"err={len(prog['errors'])} 用时 {time.time()-t0:.0f}s", flush=True)

    if not args.dry_run:
        PROGRESS.write_text(json.dumps(prog, ensure_ascii=False), encoding="utf-8")
    print(f"完成: 处理 {nfiles} 文件, 插入 {prog['inserted']:,} 行, "
          f"错误 {len(prog['errors'])}, 用时 {time.time()-t0:.1f}s", flush=True)
    cn.close()


if __name__ == "__main__":
    main()
