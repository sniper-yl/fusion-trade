#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-109 · DA-CMN-14 业绩预告策略线 validation 单源复签落库（按守门人 SL-195 裁定）

改动范围（仅 DA-CMN-14 相关，零越权）：
1. 资产台账 JSON index 52（DA-CMN-14 顶层条目）：
   - status: pending → active
   - health: pending → ok
   - admission: pending → admitted
   - ruling: 补记 SL-195 复签
   - last_verified: 2026-11-18 → 2026-11-20
   - anchor.note: 同步 validation 已复签
2. registry（生产库 data_source_registry 元数据表）DA-CMN-14-validation 行：
   - quality_status: admission: pending → admission: admitted
   - notes: 追加 SL-195 复签记录（禁写「双源交叉验证通过」，如实写单源+业界公告型口径+巨潮抽检）

禁止：动其他资产条目、动 DA-CMN-14-exhibit 系统线行、写生产库业务表、判 gate、触 OOS、起子代理、创建复核报告。
用法：python scripts/slde109_dacmn14_readmit.py [--apply]
  默认 dry-run 只读预演；--apply 才写。
"""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
LEDGER = ROOT / "data" / "底座-数据资产台账.json"
BACKUP = ROOT / "data" / "slde109" / "资产台账_backup_slde109_20261120_140847.json"
WORK = ROOT / "data" / "slde109"
WORK.mkdir(parents=True, exist_ok=True)
DB = ROOT / "data" / "fusiontrader.db"

APPLY = "--apply" in sys.argv
TARGET_IDX = 52          # DA-CMN-14 顶层条目
TARGET_REG = "DA-CMN-14-validation"
EXHIBIT_REG = "DA-CMN-14-exhibit"   # 系统线行，零改动

RULING_NEW = "SL-115/PM-287/SL-125(维持 pending);补登于 SL-140; SL-195按业界公告型单源口径复签(原SL-184/PM-083双源互验口径作废,自创过严纠偏)"
# notes 追加段：禁写「双源交叉验证通过」（PM-088），如实写单源+业界公告型口径+巨潮抽检
NOTES_APPEND = " [SL-DE-109 2026-11-20 按守门人 SL-195 复签] 归类加工型A类(须双源互验)→公告型原始披露(单源),对齐业界(Tushare/聚宽/米筐/Wind/Choice 均内置单源,业绩预告不在双源清单);策略线 validation admission pending→admitted(准入8问全过: 覆盖5648票/105253行, as-of=announce_date forward=0, 报告期与公告日严格区分无前视, source_tag=eastmoney, 指纹六步留痕齐全)。质量保证替代双源=①披露分级type标签(禁预告/快报/正式混用)②防未来函数(announce_date<=as_of, forward=0)③巨潮抽检(命中率22.22%,已对拍项一致率100%,作定期一致性校验非admitted前置)。如实标注: 单源+业界公告型口径+巨潮抽检, 非双源交叉验证(PM-088: 单源≠已验证)。原SL-184/PM-083双源互验口径作废(自创过严纠偏)。系统线exhibit行不在本单范围(归PM+架构另单)。"


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = "APPLY" if APPLY else "DRYRUN"
    print(f"=== SL-DE-109 DA-CMN-14 单源复签落库 ({mode}) {ts} ===")

    # ---------- A. 资产台账 JSON ----------
    print("\n[A] 资产台账 JSON")
    print(f"    改前 md5: {md5(LEDGER)}")
    d = json.loads(LEDGER.read_text(encoding="utf-8"))
    entry = d["assets"][TARGET_IDX]
    assert entry["data_id"] == "DA-CMN-14", f"index {TARGET_IDX} 非 DA-CMN-14: {entry['data_id']}"

    before = {k: entry.get(k) for k in ("status", "health", "admission", "ruling", "last_verified")}
    print(f"    改前 status={before['status']} health={before['health']} admission={before['admission']}")
    print(f"    改前 ruling: {before['ruling']}")

    # 校验改动前值符合预期（防误改）
    assert entry["status"] == "pending" and entry["health"] == "pending" and entry["admission"] == "pending", \
        "改前值非 pending，可能与预期不符，中止"

    entry["status"] = "active"
    entry["health"] = "ok"
    entry["admission"] = "admitted"
    entry["ruling"] = RULING_NEW
    entry["last_verified"] = "2026-11-20"
    entry["anchor"]["note"] = ("registry: DA-CMN-14-validation=admission: admitted(SL-195按业界公告型单源口径复签,2026-11-20)、"
                               "DA-CMN-14-exhibit=system_only;DS-DE-075 实登 8 行")
    after = {k: entry.get(k) for k in ("status", "health", "admission", "ruling", "last_verified")}
    print(f"    改后 status={after['status']} health={after['health']} admission={after['admission']}")
    print(f"    改后 ruling: {after['ruling']}")

    # 比对其他条目是否被误改（仅 index 52 应变化）
    d_before = json.loads(BACKUP.read_text(encoding="utf-8"))
    changed_idx = [i for i, (b, a) in enumerate(zip(d_before["assets"], d["assets"]))
                   if json.dumps(b, sort_keys=True, ensure_ascii=False) != json.dumps(a, sort_keys=True, ensure_ascii=False)]
    print(f"    变化条目索引: {changed_idx}（预期仅 [{TARGET_IDX}]）")

    # ---------- B. registry validation 行 ----------
    print("\n[B] registry DA-CMN-14-validation 行")
    rc = sqlite3.connect(str(DB), timeout=60)
    rc.execute("PRAGMA busy_timeout=60000")
    cur = rc.execute("SELECT quality_status, notes FROM data_source_registry WHERE name=?", (TARGET_REG,)).fetchone()
    if not cur:
        print(f"    ❌ 未找到 {TARGET_REG}"); return
    qs_b, notes_b = cur
    print(f"    改前 quality_status: {qs_b}")
    print(f"    改前 notes 末尾: ...{notes_b[-60:]}")
    assert qs_b == "admission: pending", f"quality_status 非 pending: {qs_b}"
    notes_a = notes_b + NOTES_APPEND
    qs_a = "admission: admitted"
    print(f"    改后 quality_status: {qs_a}")
    print(f"    改后 notes 追加 {len(NOTES_APPEND)} 字符")

    # exhibit 行零改动校验
    ex_b = rc.execute("SELECT quality_status, notes FROM data_source_registry WHERE name=?", (EXHIBIT_REG,)).fetchone()
    print(f"    exhibit 行(零改动): quality_status={ex_b[0]}, notes 长度={len(ex_b[1])}")

    # 禁写「双源交叉验证通过」校验
    assert "双源交叉验证通过" not in NOTES_APPEND and "双源交叉验证通过" not in RULING_NEW, "违规写入双源交叉验证通过字样"
    print("    禁写校验: 未含「双源交叉验证通过」字样 ✅")

    if not APPLY:
        print("\n[DRYRUN] 仅预演，未写库。加 --apply 实际写入。")
        rc.close()
        return

    # ---------- APPLY ----------
    print("\n[APPLY] 写入...")
    # 原文件 indent=1 + CRLF 行尾，须保真避免字节级重新排版其余条目
    _out = json.dumps(d, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")
    LEDGER.write_bytes(_out)
    print(f"    资产台账改后 md5: {md5(LEDGER)}")
    rc.execute("begin immediate")
    rc.execute("UPDATE data_source_registry SET quality_status=?, notes=? WHERE name=?", (qs_a, notes_a, TARGET_REG))
    rc.commit()
    # 复核
    chk = rc.execute("SELECT quality_status FROM data_source_registry WHERE name=?", (TARGET_REG,)).fetchone()[0]
    ex_a = rc.execute("SELECT quality_status, notes FROM data_source_registry WHERE name=?", (EXHIBIT_REG,)).fetchone()
    rc.close()
    print(f"    registry validation 复核: {chk}")
    print(f"    exhibit 行复核(未变): quality_status={ex_a[0]}, notes 长度={len(ex_a[1])}（改前 {len(ex_b[1])}）")
    assert chk == "admission: admitted"
    assert ex_a[0] == ex_b[0] and ex_a[1] == ex_b[1], "exhibit 行被误改！"

    # ---------- diff 落盘 ----------
    diff = {
        "ts": ts,
        "ledger_md5_before": md5(BACKUP),
        "ledger_md5_after": md5(LEDGER),
        "changed_asset_idx": changed_idx,
        "entry_before": before, "entry_after": after,
        "registry_validation": {"quality_status_before": qs_b, "quality_status_after": qs_a,
                                 "notes_len_before": len(notes_b), "notes_len_after": len(notes_a)},
        "registry_exhibit_unchanged": True,
        "exhibit_quality_status": ex_b[0],
    }
    (WORK / f"diff_slde109_{ts}.json").write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[DONE] diff 留痕 diff_slde109_{ts}.json")


if __name__ == "__main__":
    main()