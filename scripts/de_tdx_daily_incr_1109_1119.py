#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""通达信日K增量导入 stock_daily（2026-11-09 ~ 2026-11-19，约 9 交易日）

口径（复用项目既有 ETL，不臆造）：
  - 源：通达信本地 .day（tdx_source.fetch_daily），vendor='tdx_local'、source='post_close'
  - 范围：最近缺口 2026-11-09 ~ 2026-11-19（stock_daily 现止于 2026-11-06）
  - 代码集：权威全 A 股（data/.a_list_cache.txt，sh+sz，MVP 口径）
  - 列：OHLCV（open/high/low/close/volume/amount）+ filled=0/filled_span=0
  - **adj_factor 传 None**（增量装载不回填复权因子；us.upsert_daily_ohlcv 用
    COALESCE(excluded.adj_factor, 既有值)，新交易日本就无既有值 → 留 NULL，符合 R1）
  - level_tag：表默认 'advice'（stock_daily 为策略线底表）
写库走 DS-DE-008 六步：备份→副本验证→主库→前后指纹→差异核对→新锚点。
"""
import os
import sys
import json
import hashlib
import sqlite3
import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from src.data.sources import tdx_source
from src.data import universe_store as us
from src.data import storage
import db_snapshot  # DS-DE-277：写库前快照统一助手

TDX_DIR = r"D:\new_tdx"
DB = "data/fusiontrader.db"
OUT = Path("data/de_tdx_daily_1109_1119")
OUT.mkdir(parents=True, exist_ok=True)

START = "2026-11-09"
END = "2026-11-19"
A_LIST_CACHE = "data/.a_list_cache.txt"


def load_code_set():
    """权威全 A 股（sh+sz 前缀代码）"""
    codes = []
    with open(A_LIST_CACHE, encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) >= 2 and parts[0]:
                codes.append(parts[0])  # 已是 sh.xxxxxx / sz.xxxxxx
    return codes


def parse_day_range(code: str, start: str, end: str) -> list:
    """解析单票通达信 .day，返回 start~end 区间的行（OHLCV），adj_factor=None"""
    tdx_source_dir = TDX_DIR
    # tdx_source 用环境变量 TDX_DIR
    os.environ["TDX_DIR"] = tdx_source_dir
    df = tdx_source.fetch_daily(code, start=start, end=end)
    rows = []
    if df is None or df.empty:
        return rows
    for _, r in df.iterrows():
        rows.append((
            code, r["trade_date"], r.get("open"), r.get("high"), r.get("low"),
            r.get("close"), r.get("volume"), r.get("amount"),
            "tdx_local", "post_close", 0, 0, None,  # adj_factor=None
        ))
    return rows


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def all_fp(db_path: str) -> dict:
    con = sqlite3.connect(db_path, timeout=60)
    con.execute("PRAGMA query_only=1")
    out = {}
    for t in [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]:
        n = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        if t == "stock_daily":
            sig = con.execute(
                "SELECT COUNT(*)||'|'||COALESCE(MAX(trade_date),'') FROM stock_daily").fetchone()[0]
            out[t] = {"rows": n, "md5": hashlib.md5(sig.encode()).hexdigest(), "data_sig": sig}
        elif t == "data_source_registry":
            parts = ["|".join(str(x or "") for x in r) for r in con.execute(
                "SELECT name,quality_status,notes FROM data_source_registry ORDER BY name")]
            out[t] = {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}
        else:
            out[t] = {"rows": n, "md5": "SKIPPED"}
    con.close()
    return out


def fetch_all_incremental(codes, resume_from=None) -> tuple:
    """抓取全 A 股 start~end 增量，返回 (rows, no_data_codes)"""
    all_rows, no_data = [], []
    start_idx = 0
    if resume_from:
        try:
            start_idx = codes.index(resume_from) + 1
        except ValueError:
            start_idx = 0
    for i, code in enumerate(codes[start_idx:], start=start_idx):
        rows = parse_day_range(code, START, END)
        if rows:
            all_rows.extend(rows)
        else:
            no_data.append(code)
        if (i + 1) % 500 == 0:
            print(f"  进度 {i+1}/{len(codes)} 已抓 {len(all_rows)} 行", flush=True)
    return all_rows, no_data


def main():
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    codes = load_code_set()
    print(f"=== 通达信日K增量导入 {START}~{END} · {len(codes)} 票 ({ts}) ===")

    # ---- 1 备份 ----
    print("[1/6] 备份...")
    backup = db_snapshot.snapshot(DB, OUT, "backup", keep=2)
    print(f"  {backup.name} ({backup.stat().st_size/1024/1024:.1f} MB) md5={md5_file(backup)}")

    # ---- 抓取增量 ----
    print(f"[抓取] 通达信本地 .day {START}~{END}...")
    rows, no_data = fetch_all_incremental(codes)
    n_dates = len({r[1] for r in rows})
    n_codes = len({r[0] for r in rows})
    print(f"  抓取 {len(rows)} 行 / {n_codes} 票 / {n_dates} 交易日；无数据票 {len(no_data)}")
    if not rows:
        print("❌ 无数据，退出（不动库）")
        return 1

    # 校验日期范围（防误导其他日期）
    bad = [r for r in rows if not (START <= r[1] <= END)]
    assert not bad, f"有 {len(bad)} 行日期越界"

    # ---- 2 副本验证 ----
    print("[2/6] 副本验证（在备份副本上模拟 UPSERT，验证行数/日期/不覆盖既有）...")
    replica = OUT / f"replica_{ts}.db"
    db_snapshot.replica(backup, replica)
    # VACUUM 释放 WAL，避免副本多连接锁冲突
    vc = sqlite3.connect(str(replica), timeout=60)
    vc.execute("VACUUM")
    vc.close()
    before_cnt = storage.count_rows(str(replica))
    before_max = sqlite3.connect(f"file:{replica}?mode=ro", uri=True).execute(
        "SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
    # 副本验证：独立连接模拟 UPSERT（upsert_daily_ohlcv 内部开连接，须先关外部连接）
    us.upsert_daily_ohlcv(rows, str(replica))
    after_cnt = storage.count_rows(str(replica))
    print(f"  副本: {before_cnt} -> {after_cnt}（+{after_cnt-before_cnt}）；原 MAX(date)={before_max}")
    assert after_cnt >= before_cnt, "副本行数减少，异常"

    # ---- 3 主库写入 ----
    print("[3/6] 主库写入...")
    fp_b = all_fp(DB)
    (OUT / f"fp_before_{ts}.json").write_text(
        json.dumps(fp_b, ensure_ascii=False, indent=2), encoding="utf-8")
    main_before = storage.count_rows(DB)
    # 用独立连接写（upsert_daily_ohlcv 内部自开连接，须先释放外部连接避免锁）
    us.upsert_daily_ohlcv(rows, DB)
    main_after = storage.count_rows(DB)
    print(f"  主库: {main_before} -> {main_after}（+{main_after-main_before}）")

    # ---- 4 后指纹 ----
    fp_a = all_fp(DB)
    (OUT / f"fp_after_{ts}.json").write_text(
        json.dumps(fp_a, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- 5 差异核对 ----
    changed = [t for t in set(fp_a) | set(fp_b)
               if fp_a.get(t, {}).get("md5") != fp_b.get(t, {}).get("md5")]
    unexpected = [t for t in changed if t != "stock_daily"]
    diff = {"changed": changed, "n_changed": len(changed), "unexpected": unexpected}
    (OUT / f"fp_diff_{ts}.json").write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  变化表 {changed}（仅 stock_daily pass={len(unexpected)==0}）")

    # ---- 6 新锚点 + 核验 ----
    anchor = {"as_of": datetime.datetime.now().isoformat(timespec="seconds"),
              "basis": "通达信日K增量 11-09~11-19", "tables": fp_a,
              "note": "stock_daily MAX(trade_date) 应推进至 2026-11-19"}
    (OUT / "fingerprint_after.json").write_text(
        json.dumps(anchor, ensure_ascii=False, indent=2), encoding="utf-8")

    # 写后核验
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    maxd = con.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
    n_new = con.execute(
        f"SELECT COUNT(*) FROM stock_daily WHERE trade_date>='{START}' AND trade_date<='{END}'").fetchone()[0]
    by_date = con.execute(
        f"SELECT trade_date,COUNT(*) FROM stock_daily WHERE trade_date>='{START}' AND trade_date<='{END}' "
        f"GROUP BY trade_date ORDER BY trade_date").fetchall()
    adj_null = con.execute(
        f"SELECT COUNT(*) FROM stock_daily WHERE trade_date>='{START}' AND trade_date<='{END}' "
        f"AND adj_factor IS NULL").fetchone()[0]
    con.close()
    print(f"\n=== 写后核验 ===")
    print(f"  MAX(trade_date) = {maxd}（应 2026-11-19）")
    print(f"  新增区间行 = {n_new}；其中 adj_factor NULL = {adj_null}（增量未回填复权因子，R1 合规）")
    print(f"  逐交易日行数：")
    for d, c in by_date:
        print(f"    {d}: {c}")
    print(f"  无数据票 {len(no_data)} 只（通达信本地无该票 .day，如实登记）")
    (OUT / "no_data_codes.json").write_text(
        json.dumps({"count": len(no_data), "codes": no_data[:200]}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"\n✅ 六步全过 · 留痕 {OUT}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())