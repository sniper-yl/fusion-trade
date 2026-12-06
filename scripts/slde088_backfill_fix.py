#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-088 补完修复 · 回填必填四列 + 修 code 前缀 bug

缺陷（粗评）：
1. vendor/source_tag/as_of/level_tag 四个必填列全空（to_sql 灌数时 df 无这些列 -> NULL）
2. code 前缀 bug：沪B(9开头)/深B(2开头)共2845行未加前缀（add_prefix 漏分支）

修复动作（UPDATE 既有行，不增删行，行数守恒 105231）：
- code: 9开头 -> sh.9xxxxx；2开头 -> sz.2xxxxx
- vendor='eastmoney', source_tag='eastmoney'（来源可追溯）
- as_of=本次修复时刻（取回/固化时点）
- level_tag='validation'（本单交付 validation 行；admission 复签权归守门人）

红线守点：
- 不判 admission（quality_status 不动，仍 pending）
- 不触样本外（OOS <=2026-11-06 封存，本表按 announce_date 供下游截断）
- as-of 严格：announce_date 为真实公告日，本次不碰 announce_date
- 声明值≠实测值：本脚本不碰 forecast_value/change_pct（声明区间字段）
"""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
import db_snapshot  # DS-DE-277：写库前快照统一助手

CST = timezone(timedelta(hours=8))
ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "slde088"
OUT.mkdir(parents=True, exist_ok=True)

ts = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
as_of = datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S")


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def yjyg_fp(conn):
    """stock_yjyg_report 指纹：行数 + 全行关键列 md5"""
    n = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report").fetchone()[0]
    rows = conn.execute(
        "SELECT code, report_period, announce_date, vendor, source_tag, as_of, level_tag "
        "FROM stock_yjyg_report ORDER BY code, report_period, announce_date"
    ).fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}


def registry_fp(conn):
    rows = conn.execute(
        "SELECT name, quality_status, cover_start, cover_end, frequency, notes "
        "FROM data_source_registry ORDER BY name"
    ).fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": len(rows), "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}


def all_fp(conn):
    return {
        "stock_yjyg_report": yjyg_fp(conn),
        "data_source_registry": registry_fp(conn),
    }


def main():
    print(f"=== SL-DE-088 补完修复 ({ts}) ===")
    print(f"  as_of(修复时刻) = {as_of}")

    fpb_p = OUT / f"fix_fingerprint_before_{ts}.json"
    fpa_p = OUT / f"fix_fingerprint_after_{ts}.json"
    diff_p = OUT / f"fix_fingerprint_diff_{ts}.json"
    anchor = ROOT / "data" / f"fingerprint_after_slde088_{ts}.json"

    # 步骤 1：备份
    print("\n[1/5] 备份生产库...")
    backup = db_snapshot.snapshot(DB, OUT, "backup_slde088_fix", keep=2)
    print(f"  完成: {backup.name} ({backup.stat().st_size/1024/1024:.1f} MB), md5={md5_file(backup)[:16]}")

    conn = sqlite3.connect(str(DB), timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")
    try:
        # 步骤 2：前指纹 + 修复前缺陷统计
        print("\n[2/5] 前指纹 + 缺陷统计...")
        fp_b = all_fp(conn)
        fpb_p.write_text(json.dumps(fp_b, ensure_ascii=False, indent=2), encoding="utf-8")
        total = fp_b["stock_yjyg_report"]["rows"]
        print(f"  总行数: {total}")

        bare = conn.execute(
            "SELECT COUNT(*) FROM stock_yjyg_report WHERE code NOT LIKE 'sh.%' "
            "AND code NOT LIKE 'sz.%' AND code NOT LIKE 'bj.%'"
        ).fetchone()[0]
        null_vendor = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE vendor IS NULL").fetchone()[0]
        null_asof = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE as_of IS NULL").fetchone()[0]
        null_announce = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE announce_date IS NULL OR announce_date=''").fetchone()[0]
        print(f"  [缺陷] 裸代码行: {bare}")
        print(f"  [缺陷] vendor NULL: {null_vendor}")
        print(f"  [缺陷] as_of NULL: {null_asof}")
        print(f"  [核验] announce_date 空: {null_announce}（应=0，as-of 红线）")

        # 步骤 3：主库修复写入
        print("\n[3/5] 主库修复写入...")
        conn.execute("begin immediate")

        # 3.1 修 code 前缀：9开头->sh.，2开头->sz.（仅裸代码行）
        conn.execute(
            "UPDATE stock_yjyg_report SET code='sh.'||code "
            "WHERE code NOT LIKE 'sh.%' AND code NOT LIKE 'sz.%' AND code NOT LIKE 'bj.%' "
            "AND substr(code,1,1)='9'"
        )
        sh_fix = conn.execute("SELECT changes()").fetchone()[0]
        conn.execute(
            "UPDATE stock_yjyg_report SET code='sz.'||code "
            "WHERE code NOT LIKE 'sh.%' AND code NOT LIKE 'sz.%' AND code NOT LIKE 'bj.%' "
            "AND substr(code,1,1)='2'"
        )
        sz_fix = conn.execute("SELECT changes()").fetchone()[0]
        print(f"  code 前缀修复: 沪B(sh.) {sh_fix} 行, 深B(sz.) {sz_fix} 行")

        # 3.2 回填四必填列（全表既有行）
        conn.execute(
            "UPDATE stock_yjyg_report SET vendor='eastmoney', source_tag='eastmoney', "
            "as_of=?, level_tag='validation' "
            "WHERE vendor IS NULL OR source_tag IS NULL OR as_of IS NULL OR level_tag IS NULL",
            (as_of,),
        )
        backfill = conn.execute("SELECT changes()").fetchone()[0]
        print(f"  四必填列回填: {backfill} 行 (vendor/source_tag=eastmoney, level_tag=validation, as_of=修复时刻)")

        # 行数守恒断言
        after_total = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report").fetchone()[0]
        assert after_total == total, f"行数不守恒! {total} -> {after_total}"
        print(f"  行数守恒: {total} -> {after_total} ✅")

        conn.commit()

        # 步骤 4：后指纹 + 修复后核验
        print("\n[4/5] 后指纹 + 修复后核验...")
        fp_a = all_fp(conn)
        fpa_p.write_text(json.dumps(fp_a, ensure_ascii=False, indent=2), encoding="utf-8")

        chk = {}
        chk["bare_code"] = conn.execute(
            "SELECT COUNT(*) FROM stock_yjyg_report WHERE code NOT LIKE 'sh.%' "
            "AND code NOT LIKE 'sz.%' AND code NOT LIKE 'bj.%'"
        ).fetchone()[0]
        chk["null_vendor"] = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE vendor IS NULL").fetchone()[0]
        chk["null_source_tag"] = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE source_tag IS NULL").fetchone()[0]
        chk["null_asof"] = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE as_of IS NULL").fetchone()[0]
        chk["null_level"] = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE level_tag IS NULL").fetchone()[0]
        chk["null_announce"] = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE announce_date IS NULL OR announce_date=''").fetchone()[0]
        chk["sh_cnt"] = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE code LIKE 'sh.%'").fetchone()[0]
        chk["sz_cnt"] = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE code LIKE 'sz.%'").fetchone()[0]
        chk["bj_cnt"] = conn.execute("SELECT COUNT(*) FROM stock_yjyg_report WHERE code LIKE 'bj.%'").fetchone()[0]

        print(f"  修复后裸代码: {chk['bare_code']}（应=0）")
        print(f"  修复后 vendor NULL: {chk['null_vendor']}（应=0）")
        print(f"  修复后 as_of NULL: {chk['null_asof']}（应=0）")
        print(f"  修复后 level_tag NULL: {chk['null_level']}（应=0）")
        print(f"  announce_date 空: {chk['null_announce']}（应=0，as-of 红线守点）")
        print(f"  前缀分布: sh.={chk['sh_cnt']} sz.={chk['sz_cnt']} bj.={chk['bj_cnt']}")

        # 步骤 5：差异核对
        print("\n[5/5] 差异核对...")
        changed = [t for t in set(fp_b) | set(fp_a) if fp_b[t]["md5"] != fp_a[t]["md5"]]
        diff = {
            "changed_tables": changed,
            "n_changed": len(changed),
            "detail": {t: {"before": fp_b[t], "after": fp_a[t]} for t in changed},
            "check": chk,
            "expected": ["stock_yjyg_report"],  # 仅目标表变化；registry 本次不动
        }
        diff_p.write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
        unexpected = [t for t in changed if t not in {"stock_yjyg_report"}]
        print(f"  变化表: {changed}")
        print(f"  非预期变化: {unexpected or '无'} ✅")
        # registry md5 应不变（不判 admission、不动 quality_status）
        reg_same = fp_b["data_source_registry"]["md5"] == fp_a["data_source_registry"]["md5"]
        print(f"  registry 未变(不判admission): {reg_same} ✅")

        write_fp(fp_a, anchor)
        print(f"\n  新锚点: {anchor.name}")

        print("\n✅ SL-DE-088 补完修复完成")

    except Exception as e:
        conn.rollback()
        print(f"\n❌ 失败回滚: {e}", file=sys.stderr)
        raise
    finally:
        conn.close()


def write_fp(fp, p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()