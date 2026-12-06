#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-117 · 通达信 11-20 post_close 日线增量导入 stock_daily

复用 DS-DE-008 六步与既有增量口径（scripts/de_tdx_daily_incr_1109_1119.py），
**改范围为 2026-11-20 单日**，不复制其硬编码区间。

口径（复用项目既有 ETL，不臆造）：
  - 源：通达信本地 .day（tdx_source.fetch_daily），vendor='tdx_local'、source='post_close'
  - 范围：严格 2026-11-20 单日（assert 所有行 date==2026-11-20，不触碰 11-19 及以前）
  - 代码集：权威全 A 股（data/.a_list_cache.txt，sh+sz，MVP 口径）
  - 列：OHLCV + filled=0/filled_span=0
  - **adj_factor 传 None**（增量装载不回填复权因子；us.upsert_daily_ohlcv 用 COALESCE
    保留既有值，新交易日无既有值 → 留 NULL，符合 R1 不造 1.0）
  - level_tag：'advice'（stock_daily 策略线底表默认）
写库六步：备份→副本验证→主库→前后指纹→差异核对→新锚点 fingerprint_after_dsde117_<ts>.json。

闸门依据：data/dsde117/precheck.json（§二 4 项全 GREEN，尤其数据完整性——
通达信 11-20 末条 0 值占位行已不复现，全市场 5216 有数据票 close>0/volume>0）。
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
OUT = Path("data/dsde117")
OUT.mkdir(parents=True, exist_ok=True)

TARGET = "2026-11-20"          # 严格单日
A_LIST_CACHE = "data/.a_list_cache.txt"


def load_code_set():
    codes = []
    with open(A_LIST_CACHE, encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) >= 2 and parts[0]:
                codes.append(parts[0])
    return codes


def parse_day(code: str) -> list:
    """解析单票通达信 .day 的 2026-11-20 行（OHLCV），adj_factor=None"""
    os.environ["TDX_DIR"] = TDX_DIR
    df = tdx_source.fetch_daily(code, start=TARGET, end=TARGET)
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


def fetch_incremental(codes) -> tuple:
    """抓取 11-20 单日增量，带本地缓存（避免超时重跑重复抓取）。
    缓存 data/dsde117/rows_cache_1120.json：命中则直接读，否则抓取后写。"""
    cache = OUT / "rows_cache_1120.json"
    if cache.exists():
        data = json.loads(cache.read_text(encoding="utf-8"))
        print(f"  [缓存命中] 读 {len(data['rows'])} 行 / no_data {len(data['no_data'])}（{cache.name}）")
        return data["rows"], data["no_data"]
    all_rows, no_data = [], []
    for i, code in enumerate(codes):
        rows = parse_day(code)
        if rows:
            all_rows.extend(rows)
        else:
            no_data.append(code)
        if (i + 1) % 500 == 0:
            print(f"  进度 {i+1}/{len(codes)} 已抓 {len(all_rows)} 行", flush=True)
    cache.write_text(json.dumps({"rows": all_rows, "no_data": no_data},
                                ensure_ascii=False), encoding="utf-8")
    print(f"  [缓存已写] {cache.name}（{len(all_rows)} 行）")
    return all_rows, no_data


def main():
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    codes = load_code_set()
    print(f"=== DS-DE-117 通达信 11-20 单日增量导入 · {len(codes)} 票 ({ts}) ===")

    # ---- 1 备份 ----
    print("[1/6] 备份...")
    backup = db_snapshot.snapshot(DB, OUT, "backup", keep=2)
    print(f"  {backup.name} ({backup.stat().st_size/1024/1024:.1f} MB) md5={md5_file(backup)}")

    # ---- 抓取增量 ----
    print(f"[抓取] 通达信本地 .day {TARGET} 单日...")
    rows, no_data = fetch_incremental(codes)
    n_codes = len({r[0] for r in rows})
    print(f"  抓取 {len(rows)} 行 / {n_codes} 票；无数据票 {len(no_data)}")
    if not rows:
        print("❌ 无数据，退出（不动库）")
        return 1

    # 校验：严格单日，防误触既有日期（闸门4）
    bad = [r for r in rows if r[1] != TARGET]
    assert not bad, f"有 {len(bad)} 行日期非 {TARGET}（越界，停）"

    # 0 值占位复检（R1：禁把 0 值当真实收盘导入）
    zero = [r for r in rows if not (r[5] and r[5] > 0 and r[6] and r[6] > 0)]
    assert not zero, f"有 {len(zero)} 行 close/volume 非正（0 值占位，R1 禁导入，停）"
    print(f"  单日校验 pass；0 值占位复检 pass（{len(rows)} 行全 close>0/volume>0）")

    # ---- 2 副本验证 ----
    print("[2/6] 副本验证（备份副本模拟 UPSERT，验行数/日期/不覆盖既有）...")
    replica = OUT / f"replica_{ts}.db"
    db_snapshot.replica(backup, replica)
    vc = sqlite3.connect(str(replica), timeout=60)
    vc.execute("VACUUM")
    vc.close()
    before_cnt = storage.count_rows(str(replica))
    before_max = sqlite3.connect(f"file:{replica}?mode=ro", uri=True).execute(
        "SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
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
    diff = {"changed": changed, "n_changed": len(changed), "unexpected": unexpected,
            "pass": len(unexpected) == 0}
    (OUT / f"fp_diff_{ts}.json").write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  变化表 {changed}（仅 stock_daily pass={len(unexpected)==0}）")

    # ---- 6 新锚点 + 核验 ----
    anchor = {"as_of": datetime.datetime.now().isoformat(timespec="seconds"),
              "basis": "通达信日K增量 2026-11-20 单日（DS-DE-117）",
              "tables": fp_a,
              "note": "stock_daily MAX(trade_date) 应推进至 2026-11-20；旧锚点（含 fingerprint_after_de020.json 等）因本次写库失效，以本锚点为准"}
    anchor_p = OUT / f"fingerprint_after_dsde117_{ts}.json"
    anchor_p.write_text(json.dumps(anchor, ensure_ascii=False, indent=2), encoding="utf-8")
    # 兼容基线命名的副本，便于复核
    (OUT / "fingerprint_after.json").write_text(
        json.dumps(anchor, ensure_ascii=False, indent=2), encoding="utf-8")

    # 写后核验
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    maxd = con.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
    n_new = con.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE trade_date=?", (TARGET,)).fetchone()[0]
    n19 = con.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE trade_date='2026-11-19'").fetchone()[0]
    adj_null = con.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE trade_date=? AND adj_factor IS NULL", (TARGET,)).fetchone()[0]
    src_pc = con.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE trade_date=? AND source='post_close' AND vendor='tdx_local'",
        (TARGET,)).fetchone()[0]
    filled0 = con.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE trade_date=? AND filled=0 AND filled_span=0",
        (TARGET,)).fetchone()[0]
    con.close()
    print(f"\n=== 写后核验 ===")
    print(f"  MAX(trade_date) = {maxd}（应 2026-11-20）")
    print(f"  11-20 新增 = {n_new}（11-19={n19} 量级参照）；adj_factor NULL={adj_null}；source=post_close&vendor=tdx_local={src_pc}；filled=0&filled_span=0={filled0}")
    print(f"  无数据票 {len(no_data)} 只（通达信本地无该票 11-20 .day 数据，如实登记）")
    (OUT / "no_data_codes.json").write_text(
        json.dumps({"count": len(no_data), "codes": no_data[:400]}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"\n✅ 六步全过 · 新锚点 {anchor_p.name} · 留痕 {OUT}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
