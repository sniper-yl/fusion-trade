#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-286 · C1 口径污染行改写（14 码 610 行 · R3 豁免·用户授权）— 数据工程

派单 派单-DS-DE-286-C1口径污染改写-数据工程.md（#584 / PM-1095 / R11 预取 DS-QA-231）。
284 caveat C1 处置：用户 2026-12-06 授权 R3 豁免，改写 14 码 610 行既有口径污染（DS-DE-199 残留），
使复权价连续。范围锁 610 行，既有正确行（含同码其他行）零改动。

污染构成（本脚本精确探测，与派单总数 610 一致）：
  - 13 码 × 9 行 = 117 行：adj_factor=1.0（前复权口径值），routeA≠1.0 → 改写=routeA
  - sz.000001 493 行：adj_factor=0.324×routeA（混合锚点）→ 改写=routeA
  （派单 §一 表「12 码×9=108」系构成笔误，实为 13 码×9=117；总数 610 为权威口径）

改写口径（硬约束·唯一）：
  - 改写值 = 同日期 routeA（DS-DE-200 路线A，TDX gbbq 单源递推，284 回补同源同口径）——禁引入第三套复权口径
  - 禁自创/禁插值/禁倒推（R1）；routeA 全从既有 200 路线计算
守卫：
  - 写库前快照：db_snapshot.snapshot()（唯一合法路径，硬规矩 3）
  - 仅 UPDATE 610 行（WHERE code+trade_date 唯一键），其他行/列零改动
  - 写后 checkpoint(TRUNCATE)；md5 前后对照；对账（610 行改写，全库其他行不变）
  - level_tag 全 'advice' 未动；OHLC/volume 未动
用法：
  python -I scripts/dsde286_rewrite_c1_pollution.py --dry-run   # 探测+核对，不写库
  python -I scripts/dsde286_rewrite_c1_pollution.py --write     # 快照 + UPDATE 610 + 验证
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "dsde286"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "scripts"))
import db_snapshot  # noqa: E402

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "routeA", ROOT / "scripts" / "dsde200_backfill_adjfactor_routeA.py")
_ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ra)

CODES = ["sh.600082", "sh.600094", "sh.600513", "sh.600596", "sh.600758", "sh.601975",
         "sz.000001", "sz.000488", "sz.000921", "sz.002181",
         "sz.300150", "sz.300477", "sz.301192", "sz.301321"]
EXPECT_TOTAL = 610
TOL = 1e-6  # 口径判定阈值（|db/routeA - 1| > TOL = 污染）
PROFILE: dict = {"task": "DS-DE-286", "script": Path(__file__).name, "codes": CODES}


def md5_of(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_pollution(con) -> list[tuple]:
    """探测 14 码污染行 → [(code, trade_date, old_value, routeA_value, level_tag)]。"""
    events = _ra.load_gbbq_events()
    polluted = []
    for code in CODES:
        rows = con.execute(
            "SELECT trade_date, adj_factor, level_tag FROM stock_daily "
            "WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date", (code,)).fetchall()
        dcl = _ra.load_day_closes(code)
        if dcl is None:
            continue  # no_day：无污染可写（如实登记）
        dates, closes = dcl
        fs = _ra.compute_factor_series(code, dates, closes, events.get(code, []))
        for td, db, tag in rows:
            d = int(td.replace("-", ""))
            if d in fs and fs[d] > 1e-9:
                r = db / fs[d]
                if abs(r - 1.0) > TOL:
                    polluted.append((code, td, db, fs[d], tag))
    return polluted


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    PROFILE["mode"] = "dry_run" if args.dry_run else "write"

    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=rw", uri=True, timeout=30)
    con.execute("PRAGMA busy_timeout = 60000")
    jm = con.execute("PRAGMA journal_mode").fetchone()[0]
    assert jm in ("wal", "delete"), f"journal_mode={jm}"
    polluted = detect_pollution(con)

    # 构成统计
    by_code = {}
    for code, td, old, ra_, tag in polluted:
        by_code.setdefault(code, []).append((td, old, ra_, tag))
    comp = {c: len(v) for c, v in by_code.items()}
    n_1 = sum(1 for c in by_code if c != "sz.000001")
    n_sz = len(by_code.get("sz.000001", []))
    PROFILE["detection"] = {
        "total": len(polluted), "codes_9rows": n_1, "sz000001_rows": n_sz,
        "per_code": comp,
        "level_tag_all_advice": all(t == "advice" for *_, t in polluted),
    }
    print(f"[探测] 污染行={len(polluted)}（期望 {EXPECT_TOTAL}）；13码×9 + sz.000001×{n_sz}；"
          f"level_tag 全 advice={all(t=='advice' for *_,t in polluted)}")
    if len(polluted) != EXPECT_TOTAL:
        print(f"[abort] 探测 {len(polluted)} != 期望 {EXPECT_TOTAL}，范围不符，停手", file=sys.stderr)
        con.close()
        return 1
    assert all(t == "advice" for *_, t in polluted), "level_tag 非全部 advice"

    # 范围锁断言：同码其他行（db=routeA）与全库其他行零改动由快照对拍证明（写后）
    if args.dry_run:
        (OUT / "evidence_dry_run.json").write_text(
            json.dumps(PROFILE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        # 改写前后对照表（抽样 + 全量摘要）
        tbl = [{"code": c, "trade_date": td, "old": old, "new_routeA": ra_} for c, td, old, ra_, _ in polluted]
        (OUT / "pollution_before_after.json").write_text(
            json.dumps({"total": len(tbl), "rows": tbl[:3], "n": len(tbl)}, ensure_ascii=False,
                       indent=2, default=str), encoding="utf-8")
        print("[dry-run] 未写库；结果见 evidence_dry_run.json")
        con.close()
        return 0

    # ---- 写库前安全快照（唯一助手）----
    snap = db_snapshot.snapshot(DB, str(OUT), "backup_dsde286", keep=2)
    PROFILE["snapshot"] = str(snap)
    md5_before = md5_of(DB)
    print(f"[快照] {Path(snap).name}")

    # ---- 范围锁基线（快照 ATTACH 只读作写前参照）----
    before_tables = con.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    snap_uri = f"file:{Path(PROFILE['snapshot']).as_posix()}?mode=ro&immutable=1"
    con.execute(f"ATTACH DATABASE '{snap_uri}' AS snap")

    # ---- UPDATE 610 行（WHERE code+trade_date 唯一键，仅 adj_factor）----
    con.execute("BEGIN IMMEDIATE")
    n_updated = 0
    for code, td, old, ra_, tag in polluted:
        cur = con.execute(
            "UPDATE stock_daily SET adj_factor=? WHERE code=? AND trade_date=? AND adj_factor IS ?",
            (float(ra_), code, td, old))
        n_updated += cur.rowcount
    con.commit()
    assert n_updated == EXPECT_TOTAL, f"UPDATE 行数 {n_updated} != {EXPECT_TOTAL}"

    ck_passive = con.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
    ck_trunc = con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    after_tables = con.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    md5_after = md5_of(DB)

    # ---- 范围锁对拍（快照 vs 现库，全列 SQL EXCEPT，排除 610 行）----
    ALLC = "code,trade_date,open,high,low,close,volume,amount,vendor,source,filled,filled_span,adj_factor,level_tag"
    keys_610 = [(c, td) for c, td, *_ in polluted]
    n_except = con.execute(
        "SELECT COUNT(*) FROM ("
        f" SELECT {ALLC} FROM stock_daily"
        f" WHERE (code,trade_date) NOT IN ({','.join(['(?,?)']*len(keys_610))})"
        " EXCEPT"
        f" SELECT {ALLC} FROM snap.stock_daily"
        f" WHERE (code,trade_date) NOT IN ({','.join(['(?,?)']*len(keys_610))})"
        ")", [x for kv in keys_610 for x in kv] * 2).fetchone()[0]
    n_except_r = con.execute(
        "SELECT COUNT(*) FROM ("
        f" SELECT {ALLC} FROM snap.stock_daily"
        f" WHERE (code,trade_date) NOT IN ({','.join(['(?,?)']*len(keys_610))})"
        " EXCEPT"
        f" SELECT {ALLC} FROM stock_daily"
        f" WHERE (code,trade_date) NOT IN ({','.join(['(?,?)']*len(keys_610))})"
        ")", [x for kv in keys_610 for x in kv] * 2).fetchone()[0]
    # 610 行：现库值 = routeA（逐行核对）+ level_tag 未动
    routeA_map = {(c, td): ra_ for c, td, _, ra_, _ in polluted}
    bad_610 = [kv for kv in con.execute(
        "SELECT code,trade_date,adj_factor,level_tag FROM stock_daily "
        f"WHERE (code,trade_date) IN ({','.join(['(?,?)']*len(keys_610))})",
        [x for kv in keys_610 for x in kv]).fetchall()
        if abs(kv[2] - routeA_map[(kv[0], kv[1])]) > 1e-6 or kv[3] != "advice"]
    con.close()

    assert after_tables == before_tables, f"表数 {before_tables}→{after_tables}"
    assert n_except == 0 and n_except_r == 0, \
        f"范围外改动 {n_except}/{n_except_r}（0=锁死）"
    assert not bad_610, f"610 行改写核对失败 {len(bad_610)}：{bad_610[:2]}"
    assert md5_before != md5_after, "md5 未变（写库未生效）"
    PROFILE["after_write"] = {
        "updated": n_updated,
        "checkpoint_passive": list(ck_passive), "checkpoint_truncate": list(ck_trunc),
        "table_count": {"before": before_tables, "after": after_tables},
        "range_lock": {"except_outside": n_except, "except_outside_reverse": n_except_r,
                       "changed_outside": n_except + n_except_r,
                       "bad_610_verify": len(bad_610)},
    }
    PROFILE["md5"] = {"before": md5_before, "after": md5_after, "changed": True}
    print(f"[对账] UPDATE {n_updated} 行；范围外改动 {len(changed_outside)}（0=锁死）；"
          f"md5 {md5_before[:16]}→{md5_after[:16]}；checkpoint TRUNCATE={list(ck_trunc)}")
    # 改写前后对照表
    tbl = [{"code": c, "trade_date": td, "old": old, "new_routeA": ra_} for c, td, old, ra_, _ in polluted]
    (OUT / "pollution_before_after.json").write_text(
        json.dumps({"total": len(tbl), "rows": tbl}, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
    (OUT / "evidence_profile.json").write_text(
        json.dumps(PROFILE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"[done] profile -> {OUT/'evidence_profile.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
