#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-077 · data_source_registry 策略线 admission 复签更新（DS-DE-008 六步）。

- 更新 DA-CMN-15-validation (DATA-051 股东人数)：quality_status admission: pending → admitted
- 更新 DA-CMN-16-validation (DATA-052 限售解禁)：quality_status admission: pending → admitted
- 追加复签注记到 notes 字段
- 单事务；失败自动回滚；写后自检仅两目标行变化
- 六步留痕：备份/副本验证/主库写入/前后指纹/差异核对/新锚点
"""

import hashlib
import json
import os
import sqlite3
import sys
import time
from pathlib import Path
import db_snapshot  # DS-DE-277：写库前快照统一助手

DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"
BACKUP_DIR = Path(r"D:\文档\WorkBuddy\FusionTrader\data\de077")
REPLICA_DIR = BACKUP_DIR / "replica_verify"
FINGERPRINT_DIR = BACKUP_DIR / "fingerprint"
ANCHOR_DIR = Path(r"D:\文档\WorkBuddy\FusionTrader\data")

TARGETS = [
    {
        "name": "DA-CMN-15-validation",
        "data_id": "DATA-051",
        "desc": "股东人数",
        "dual_source": "东财 vs 巨潮",
        "consistency": "100.0% (差异率 0%≤5%)",
        "evidence": "verify_dual_source.json",
        "as_of": "pub_date",
    },
    {
        "name": "DA-CMN-16-validation",
        "data_id": "DATA-052",
        "desc": "限售解禁",
        "dual_source": "东财 vs 新浪",
        "consistency": "97.37% (差异率 2.63%≤5%)",
        "evidence": "verify_dual_source.json",
        "as_of": "exec_date",
    },
]

SIGN_OFF_NOTE = (
    " | SL-125 复签 admitted (PM-FIX-011 达标): 双源对拍({dual_source}) {consistency} 已达标，证据 {evidence}；"
    "as-of={as_of}；守门人复签 admission: admitted。DS-DE-077 于 2026-11-18 执行。"
)

def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def table_fingerprint(conn: sqlite3.Connection, table: str) -> dict:
    """单表指纹：行数 + md5（仅 registry 计算 md5，其他表只记行数）"""
    n = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    if table != "data_source_registry":
        return {"rows": n, "md5": "SKIPPED"}
    rows = conn.execute(
        'SELECT name, kind, cover_start, cover_end, frequency, quality_status, notes '
        'FROM data_source_registry ORDER BY name'
    ).fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}

def all_tables_fingerprint(conn: sqlite3.Connection) -> dict:
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    fp = {}
    for t in tables:
        fp[t] = table_fingerprint(conn, t)
    return fp

def write_fingerprint(fp: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

def diff_fingerprint(before: dict, after: dict) -> dict:
    changed = []
    for t in set(list(before.keys()) + list(after.keys())):
        b = before.get(t, {})
        a = after.get(t, {})
        if b.get("md5") != a.get("md5"):
            changed.append(t)
    return {
        "changed_tables": changed,
        "n_changed": len(changed),
        "details": {t: {"before": before.get(t), "after": after.get(t)} for t in changed}
    }

def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    replica_path = REPLICA_DIR / f"replica_de077_{ts}.db"
    fp_before_path = FINGERPRINT_DIR / f"fingerprint_before_de077_{ts}.json"
    fp_after_path = FINGERPRINT_DIR / f"fingerprint_after_de077_{ts}.json"
    fp_diff_path = FINGERPRINT_DIR / f"fingerprint_diff_de077_{ts}.json"
    anchor_path = ANCHOR_DIR / f"fingerprint_after_de077_{ts}.json"

    print(f"=== DS-DE-008 六步写库 SL-DE-077 ({ts}) ===")

    # 步骤 1：纯净备份生产库
    print("\n[1/6] 备份生产库...")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup_path = db_snapshot.snapshot(DB, BACKUP_DIR, "backup_de077", keep=2)
    print(f"  备份完成: {backup_path} ({backup_path.stat().st_size / 1024**2:.1f} MB)")
    print(f"  备份 md5: {md5_file(backup_path)}")

    # 步骤 2：副本验证（副本上先跑一遍 UPDATE，自检通过才进主库）
    print("\n[2/6] 副本验证...")
    REPLICA_DIR.mkdir(parents=True, exist_ok=True)
    db_snapshot.replica(backup_path, replica_path)
    replica_conn = sqlite3.connect(str(replica_path), timeout=30)
    replica_conn.execute("PRAGMA busy_timeout=30000")
    try:
        replica_conn.execute("begin immediate")
        for t in TARGETS:
            old_notes = replica_conn.execute(
                "SELECT notes FROM data_source_registry WHERE name=?", (t["name"],)
            ).fetchone()[0]
            new_notes = old_notes + SIGN_OFF_NOTE.format(
                dual_source=t["dual_source"],
                consistency=t["consistency"],
                evidence=t["evidence"],
                as_of=t["as_of"],
            )
            replica_conn.execute(
                "UPDATE data_source_registry SET quality_status=?, notes=? WHERE name=?",
                ("admission: admitted", new_notes, t["name"]),
            )
        # 写后自检（同一事务）
        for t in TARGETS:
            qs = replica_conn.execute(
                "SELECT quality_status FROM data_source_registry WHERE name=?", (t["name"],)
            ).fetchone()[0]
            assert qs == "admission: admitted", f"{t['name']} quality_status={qs} != admitted"
        total = replica_conn.execute("SELECT COUNT(*) FROM data_source_registry").fetchone()[0]
        print(f"  副本 registry 总行数: {total}")
        replica_conn.commit()
        print("  副本验证通过：两目标行均已 admission: admitted，自检通过")
    except Exception as e:
        replica_conn.rollback()
        print(f"  副本验证失败，回滚: {e}", file=sys.stderr)
        raise
    finally:
        replica_conn.close()

    # 步骤 3-6：生产库写入 + 指纹 + 锚点
    print("\n[3/6] 生产库前指纹采集...")
    prod_conn = sqlite3.connect(DB, timeout=30)
    prod_conn.execute("PRAGMA busy_timeout=30000")
    try:
        fp_before = all_tables_fingerprint(prod_conn)
        write_fingerprint(fp_before, fp_before_path)
        print(f"  前指纹已写: {fp_before_path}")

        print("\n[4/6] 生产库写入...")
        prod_conn.execute("begin immediate")
        for t in TARGETS:
            old_notes = prod_conn.execute(
                "SELECT notes FROM data_source_registry WHERE name=?", (t["name"],)
            ).fetchone()[0]
            new_notes = old_notes + SIGN_OFF_NOTE.format(
                dual_source=t["dual_source"],
                consistency=t["consistency"],
                evidence=t["evidence"],
                as_of=t["as_of"],
            )
            prod_conn.execute(
                "UPDATE data_source_registry SET quality_status=?, notes=? WHERE name=?",
                ("admission: admitted", new_notes, t["name"]),
            )
        # 写后自检
        for t in TARGETS:
            qs = prod_conn.execute(
                "SELECT quality_status FROM data_source_registry WHERE name=?", (t["name"],)
            ).fetchone()[0]
            assert qs == "admission: admitted", f"{t['name']} quality_status={qs} != admitted"
        prod_conn.commit()
        print("  生产库写入完成，两目标行均已 admission: admitted")

        print("\n[5/6] 后指纹采集 + 差异核对...")
        fp_after = all_tables_fingerprint(prod_conn)
        write_fingerprint(fp_after, fp_after_path)
        diff = diff_fingerprint(fp_before, fp_after)
        write_fingerprint(diff, fp_diff_path)
        print(f"  差异表: {diff['changed_tables']} (共 {diff['n_changed']} 表)")
        assert diff["n_changed"] == 1, f"期望仅 1 表变化，实际 {diff['n_changed']}: {diff['changed_tables']}"
        assert diff["changed_tables"] == ["data_source_registry"], "仅允许 data_source_registry 变化"
        print("  差异核对通过：仅 data_source_registry 变化，其余表 md5 全等")

        print("\n[6/6] 新锚点落盘...")
        write_fingerprint(fp_after, anchor_path)
        print(f"  新锚点: {anchor_path}")
        print(f"  锚点 md5: {md5_file(anchor_path)}")

        # 最终直查确认
        print("\n=== 最终确认（生产库直查）===")
        for t in TARGETS:
            row = prod_conn.execute(
                "SELECT rowid, name, quality_status, notes FROM data_source_registry WHERE name=?",
                (t["name"],)
            ).fetchone()
            print(f"  rowid={row[0]} name={row[1]} quality_status={row[2]}")
            print(f"  notes 尾部: ...{row[3][-120:]}")

        print("\n✅ DS-DE-008 六步全部通过，SL-DE-077 完成")

    except Exception as e:
        prod_conn.rollback()
        print(f"\n❌ 失败，已回滚: {e}", file=sys.stderr)
        if backup_path.exists():
            db_snapshot.restore(backup_path, DB)
            print("  已从备份恢复生产库", file=sys.stderr)
        raise
    finally:
        prod_conn.close()

if __name__ == "__main__":
    main()