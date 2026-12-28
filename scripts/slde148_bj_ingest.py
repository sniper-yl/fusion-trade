#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-148 · 北交所本地通达信日线解析入库（零网络）

来源：/home/super/tdx_data/new_tdx/vipdoc/bj/lday/*.day（TDX 32 字节/记录：
      date,open,high,low,close(uint32×100),amount(float32),volume(uint32 股),reserved）
范围：920xxx 股票段（899xxx/810xxx 为指数段，已排除并记录在 bj_inventory.json）
写库：vendor='tdx_local'，source='post_close'，filled=0，filled_span=0，
      adj_factor=NULL（北交所无复权因子源，禁止自造第三套口径），level_tag='advice'
      INSERT OR IGNORE（PK code,trade_date），绝不 UPDATE 现役行
写前：db_snapshot.py 在线一致快照（keep=2 轮转 + quick_check）

用法：
  python scripts/slde148_bj_ingest.py            # dry-run
  python scripts/slde148_bj_ingest.py --apply    # 快照 + 写库 + 对账
"""
from __future__ import annotations

import json
import sqlite3
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slde148"
DB = ROOT / "data" / "fusiontrader.db"
TDX = Path("/home/super/tdx_data/new_tdx/vipdoc/bj/lday")
START = "2010-01-04"


def parse_file(fp: Path) -> list[tuple]:
    n = fp.stat().st_size // 32
    out = []
    with open(fp, "rb") as f:
        for _ in range(n):
            b = f.read(32)
            if len(b) < 32:
                break
            d, o, h, l, c, amt, vol, _r = struct.unpack("<IIIIIfII", b)
            ds = f"{str(d)[:4]}-{str(d)[4:6]}-{str(d)[6:8]}"
            if ds < START:
                continue
            out.append((ds, o / 100.0, h / 100.0, l / 100.0, c / 100.0, float(vol), float(amt)))
    return out


def main() -> int:
    apply = "--apply" in sys.argv
    inv = json.loads((OUT / "bj_inventory.json").read_text(encoding="utf-8"))
    stocks = inv["stocks"]
    rows_by_code = {}
    for s in stocks:
        raw = s["code"].split(".")[1]
        rows_by_code[s["code"]] = parse_file(TDX / f"bj{raw}.day")
    total = sum(len(v) for v in rows_by_code.values())
    print(f"[bj] 股票文件 {len(stocks)}，解析 {total} 行（>= {START}）")

    con = sqlite3.connect(str(DB))
    before = con.execute("select count(*) from stock_daily").fetchone()[0]
    exist = con.execute("select count(*) from stock_daily where code like 'bj.%'").fetchone()[0]
    con.close()
    print(f"[bj] 写前 stock_daily 总行 {before}，其中 bj.% {exist}")

    if not apply:
        print("[bj] dry-run，未写库")
        return 0

    sys.path.insert(0, str(ROOT / "scripts"))
    import db_snapshot
    snap_dir = OUT / "snapshots"
    snap_dir.mkdir(exist_ok=True)
    snap = db_snapshot.snapshot(DB, snap_dir, prefix="slde148", keep=2, verify=True)
    print(f"[snap] {snap}")

    con = sqlite3.connect(str(DB))
    cur = con.cursor()
    ins = 0
    for code, rows in rows_by_code.items():
        for ds, o, h, l, c, v, amt in rows:
            cur.execute("insert or ignore into stock_daily (code,trade_date,open,high,low,close,volume,"
                        "amount,vendor,source,filled,filled_span,adj_factor,level_tag) "
                        "values (?,?,?,?,?,?,?,?,'tdx_local','post_close',0,0,NULL,'advice')",
                        (code, ds, o, h, l, c, v, amt))
            ins += cur.rowcount
    con.commit()
    after = con.execute("select count(*) from stock_daily").fetchone()[0]
    bj_after = con.execute("select count(*) from stock_daily where code like 'bj.%'").fetchone()[0]
    # 现役 sh/sz 行零改动对拍（快照 vs 现库，全表流式 md5）
    import hashlib

    def stream_hash(conn):
        h = hashlib.md5()
        cur = conn.execute("select code,trade_date,open,high,low,close,volume,amount,vendor,source,"
                           "filled,filled_span,adj_factor,level_tag from stock_daily "
                           "where code not like 'bj.%' order by code,trade_date")
        for row in cur:
            h.update(repr(row).encode())
        return h.hexdigest()

    scon = sqlite3.connect(f"file:{snap}?mode=ro", uri=True)
    h_old, h_new = stream_hash(scon), stream_hash(con)
    scon.close()
    con.close()
    diff = 0 if h_old == h_new else 1
    print(f"[bj] 插入 {ins} 行，总行 {before} -> {after}，bj.% {exist} -> {bj_after}，"
          f"现役 sh/sz 全表 md5 一致={h_old == h_new}")
    result = {"snapshot": str(snap), "inserted": ins, "before": before, "after": after,
              "bj_before": exist, "bj_after": bj_after, "existing_diff_codes": diff,
              "existing_md5_before": h_old, "existing_md5_after": h_new,
              "codes": len(rows_by_code)}
    (OUT / "bj_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if diff == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
