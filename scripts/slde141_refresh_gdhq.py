#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-141 · stock_gdhq_factor 派生表增量刷新（12-02 → 12-04，数据保鲜）— 数据工程

索引 #5017 · 派单 派单-SL-DE-141-gdhq派生表增量刷新-数据工程.md
归口：PM-1091 裁定——gdhq 派生表刷新归策略线（源表 stock_gdhq_change 已由 DS-DE-279 回补至 12-04）。

本单为 SL-DE-140 已验证链路的增量续跑（SL-DE-140 已结案 SL-300）：
  - 公式唯一源 = data/slde138/build_gdhq_factor.py（禁改动）；本脚本 **import slde140.build_gdhq**
    逐字复用（slde140 为 QA-118 PASS 验证脚本，其 build_gdhq 与 build_gdhq_factor.py L108-113 逐字一致）。
  - 仅 gdhq 链：禁碰 dzjy 链（SL-DE-140 已闭环）、禁碰源表 stock_gdhq_change（只读 mode=ro&immutable=1）。
  - 增量 INSERT only：零 DELETE/DROP/REPLACE/UPDATE 既有行（§三-B）。
  - 写库前安全快照：db_snapshot.snapshot()（硬规矩 3，唯一助手，禁裸 cp/copy2）。
  - 写后 checkpoint(TRUNCATE)；md5 前后对照；对账（before+n = after，MAX=12-04）。
用法：
  python -I scripts/slde141_refresh_gdhq.py --dry-run     # 只算 + 登记落盘，不写库
  python -I scripts/slde141_refresh_gdhq.py --write       # 快照 + INSERT + 验证
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db_snapshot  # noqa: E402
# 逐字复用 SL-DE-140 已验证口径（QA-118 PASS；build_gdhq == build_gdhq_factor.py L108-113）
from slde140_backfill_factors import (  # noqa: E402
    build_gdhq, gdhq_extreme, table_stats, md5_of, conn_ro,
    guard_no_rebuild_path, T_GDHQ, S_GDHQ, DB, OUT as OUT140,
    RATIO_EXT, AMOUNT_EXT, PASSIVE_REASONS,
)

# ---- 本单窗口（派单 §一：12-02~12-04，源表 32 行）----
GDHQ_WIN = ("2026-12-02", "2026-12-04")
EXPECT_MAX = "2026-12-04"
EXPECT_SRC_ROWS = 32
REPO = Path(DB).parent.parent
OUT = REPO / "data" / "slde141"
OUT.mkdir(parents=True, exist_ok=True)
PROFILE: dict = {"task": "SL-DE-141", "script": Path(__file__).name, "window": GDHQ_WIN}

GD_COLS = ["code", "name", "person_name", "position", "change_date", "filing_date",
           "change_reason", "direction", "strength_ratio", "strength_amount",
           "factor_value", "as_of", "source"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    PROFILE["mode"] = "dry_run" if args.dry_run else "write"
    guard_no_rebuild_path()

    md5_before = md5_of(DB)
    c = conn_ro()
    before = table_stats(c)
    gd, gd_sk, gd_anom, gd_prof = build_gdhq(GDHQ_WIN, c)
    gd_ext = gdhq_extreme(gd)
    # 源异常/跳过/极端登记
    anom_note = gd_anom[["code", "name", "person_name", "position", "change_date", "filing_date",
                         "change_reason", "change_shares", "shares_before", "avg_price"]] \
        if len(gd_anom) else gd_anom
    anom_note.to_csv(OUT / "gdhq_source_anomaly_registry.csv", index=False)
    gd_sk[["code", "name", "person_name", "change_date", "filing_date", "change_reason",
           "change_shares", "shares_before", "avg_price", "skip_scope", "skip_reason"]] \
        .to_csv(OUT / "gdhq_r4_skip_registry.csv", index=False)
    gd_ext.to_csv(OUT / "gdhq_extreme_registry.csv", index=False)
    # 既有行日期重叠断言（增量窗口 vs 库内既有 change_date，应零交集）
    existing_dates = set(r[0] for r in c.execute(f"SELECT DISTINCT change_date FROM {T_GDHQ}"))
    overlap = set(gd["change_date"]) & existing_dates
    c.close()
    PROFILE["before"] = before
    PROFILE["gdhq_e1"] = gd_prof
    PROFILE["registries"] = {
        "anomaly_rows": int(len(gd_anom)), "skip_rows": int(len(gd_sk)),
        "skip_breakdown": gd_prof["skip_breakdown"],
        "extreme_rows": int(len(gd_ext)),
        "insert_rows": int(len(gd)),
    }
    print(f"[gdhq] 窗口 {GDHQ_WIN}: 源 {gd_prof['src_rows']} 行, 异常排除 {gd_prof['anomaly_rows']} 行, "
          f"可用 {gd_prof['ok_rows']} 行; direction={gd_prof['direction_dist']}")
    print(f"[登记] 跳过 {len(gd_sk)} 行 ({gd_prof['skip_breakdown']}), 源异常 {len(gd_anom)} 行, "
          f"极端 {len(gd_ext)} 行")
    if overlap:
        print(f"[abort] 窗口与库内既有 change_date 重叠 {sorted(overlap)}", file=sys.stderr)
        return 1
    print("[冲突] PASS —— 增量窗口与既有行零日期交集")

    if args.dry_run:
        (OUT / "evidence_dry_run.json").write_text(
            json.dumps(PROFILE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print("[dry-run] 未写库；结果见 evidence_dry_run.json")
        return 0

    # ---- 写库前安全快照（唯一助手）----
    snap = db_snapshot.snapshot(DB, str(OUT), "backup_slde141", keep=2)
    PROFILE["snapshot"] = str(snap)
    print(f"[快照] {Path(snap).name}")

    # ---- 增量 INSERT（零 DELETE/DROP/REPLACE/UPDATE）----
    wcon = sqlite3.connect(DB)
    before_tables = wcon.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    gd = gd.copy()
    gd["source"] = "post_close"
    wcon.executemany(
        f"INSERT INTO {T_GDHQ} (code, name, person_name, position, change_date, filing_date,"
        " change_reason, direction, strength_ratio, strength_amount, factor_value, as_of, source)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        list(gd[GD_COLS].itertuples(index=False, name=None)))
    print(f"[INSERT] {T_GDHQ} +{len(gd)} 行")
    wcon.commit()
    after_tables = wcon.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    ck_passive = wcon.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
    ck_trunc = wcon.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    n_after = wcon.execute(f"SELECT COUNT(*) FROM {T_GDHQ}").fetchone()[0]
    max_after = wcon.execute(f"SELECT MAX(change_date) FROM {T_GDHQ}").fetchone()[0]
    min_after = wcon.execute(f"SELECT MIN(change_date) FROM {T_GDHQ}").fetchone()[0]
    wcon.close()

    # ---- 对账 + 断言 ----
    assert after_tables == before_tables, f"[zero-touch] 表数量 {before_tables}→{after_tables}"
    assert n_after == before[T_GDHQ]["rows"] + len(gd), \
        f"[对账] {T_GDHQ} {before[T_GDHQ]['rows']}+{len(gd)} != {n_after}"
    assert max_after == EXPECT_MAX, f"[MAX] {max_after} != {EXPECT_MAX}"
    assert min_after == before[T_GDHQ]["min"], f"[MIN] {min_after} != 既有 MIN"
    md5_after = md5_of(DB)
    PROFILE["after_write"] = {
        "table_count": {"before": before_tables, "after": after_tables},
        "checkpoint_passive": list(ck_passive), "checkpoint_truncate": list(ck_trunc),
        "rows_after": n_after, "max_change_date": max_after, "min_change_date": min_after,
        "inserted": int(len(gd)),
    }
    PROFILE["md5"] = {"before": md5_before, "after": md5_after, "changed": md5_before != md5_after}
    print(f"[对账] {T_GDHQ} {before[T_GDHQ]['rows']}+{len(gd)}={n_after} OK; "
          f"MAX={max_after}(期望 {EXPECT_MAX}); MIN={min_after} 不变")
    print(f"[md5] before={md5_before} after={md5_after} DIFF={md5_before != md5_after}")
    (OUT / "evidence_profile.json").write_text(
        json.dumps(PROFILE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"[done] profile -> {OUT/'evidence_profile.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
