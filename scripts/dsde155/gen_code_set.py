#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-155 · 生成 R-1 股票代码集缓存 data/.a_list_cache.txt

背景
----
run_daily_incremental 第一步即读 data/.a_list_cache.txt（load_code_set），
文件缺失立即 FileNotFoundError。该文件位于 /data/（gitignore 排除），
不随仓库分发，新环境/迁移后必须重建，否则每个交易日必然失败。

两种口径
--------
1) --source akshare（原代码路径，get_authoritative_a_list）
   akshare.stock_zh_a_spot_em() 拉东财全 A 列表。口径最正宗，与 Windows 侧一致。
   缺点：东财按 IP 限流（Push2RateLimitError），重建时可能需等 5~40 分钟。

2) --source local（默认，离线兜底）
   库内 stock_daily 全部 distinct code ∪ 本地通达信 vipdoc 文件名过滤。
   纯基于已存在事实，不联网、不造数；覆盖率与原口径相差约 0.3%（新股/退市股）。

过滤规则（与 src/data/universe_etl.py 一致）
  sh: 6 开头（主板 600/601/603/605 + 科创板 688），排除指数与基金
  sz: 0 或 3 开头，排除 399 指数（创业板 300/301 保留）
  北交所 8/4/9 开头一律排除（MVP 口径）

用法
----
  python scripts/dsde155/gen_code_set.py                 # 离线口径（默认）
  python scripts/dsde155/gen_code_set.py --source akshare # 官方口径
  python scripts/dsde155/gen_code_set.py --dry-run        # 只统计不写
"""
import argparse
import glob
import os
import sqlite3
import sys
import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / ".a_list_cache.txt"
DB = ROOT / "data" / "fusiontrader.db"


def _valid(mkt: str, plain: str) -> bool:
    if len(plain) != 6 or not plain.isdigit():
        return False
    if mkt == "sh":
        return plain[0] == "6"
    if mkt == "sz":
        return plain[0] in ("0", "3") and not plain.startswith("399")
    return False


def from_local(tdx_dir: Path) -> tuple[set, int, int]:
    """库内全量 code ∪ 本地 .day 文件名。返回 (codes, db_n, tdx_n)"""
    codes, db_n = set(), 0
    if DB.exists():
        con = sqlite3.connect(str(DB), timeout=30)
        con.execute("PRAGMA query_only=1")
        for (c,) in con.execute("SELECT DISTINCT code FROM stock_daily"):
            c = (c or "").strip()
            if c.startswith("sh.") or c.startswith("sz."):
                codes.add(c)
                db_n += 1
        con.close()
    tdx_n = 0
    for mkt in ("sh", "sz"):
        for p in glob.glob(str(tdx_dir / "vipdoc" / mkt / "lday" / "*.day")):
            base = os.path.basename(p)[:-4]
            m, plain = base[:2], base[2:]
            if m != mkt or not _valid(mkt, plain):
                continue
            k = f"{m}.{plain}"
            if k not in codes:
                codes.add(k)
                tdx_n += 1
    return codes, db_n, tdx_n


def from_akshare() -> set:
    sys.path.insert(0, str(ROOT))
    from src.data.universe_etl import get_authoritative_a_list
    return {pref for pref, _plain, _ex in get_authoritative_a_list(use_cache=False)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["local", "akshare"], default="local")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--tdx-dir", default=os.environ.get("TDX_DIR") or "/home/kelvin/tdx_data/new_tdx")
    args = ap.parse_args()

    db_n = tdx_n = -1
    if args.source == "local":
        codes, db_n, tdx_n = from_local(Path(args.tdx_dir))
    else:
        try:
            codes = from_akshare()
        except Exception as e:
            print(f"[ERR] akshare 口径失败：{type(e).__name__}: {e}")
            print("      可改用 --source local（离线兜底）")
            return 2

    if not codes:
        print("[ERR] 结果为空，拒绝写入（避免生成空代码集导致全量 no_data）")
        return 3

    out = sorted(codes, key=lambda x: (x.split(".")[0], x.split(".")[1]))
    n_sh = sum(1 for c in out if c.startswith("sh."))
    n_sz = sum(1 for c in out if c.startswith("sz."))

    print(f"口径={args.source}  合计={len(out)}  (sh={n_sh}, sz={n_sz})")
    if args.source == "local":
        print(f"  db 贡献={db_n}  本地增量补充={tdx_n}  TDX_DIR={args.tdx_dir}")

    if args.dry_run:
        print(f"[dry-run] 未写入 {OUT}")
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for c in out:
            m, plain = c.split(".")
            f.write(f"{m}.{plain}\t{plain}\t{m}\n")
    print(f"已写入 {OUT}  ({OUT.stat().st_size} B)  @ {datetime.datetime.now().isoformat(timespec='seconds')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
