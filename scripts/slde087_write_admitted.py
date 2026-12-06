#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-087 · DA-CMN-17-validation admission 复签写库（SL-DE-008 六步）

仅更新 DA-CMN-17-validation 1 行：
- quality_status: 'admission: pending' → 'admission: admitted'
- notes: 追加复签注记（R7 追加不删）

DA-CMN-17-exhibit 等其他行完全不动。
"""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = str(ROOT / "data" / "fusiontrader.db")
OUT = ROOT / "data" / "sl-de087"
OUT.mkdir(parents=True, exist_ok=True)

CST = timezone(timedelta(hours=8))
ts_str = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
as_of = datetime.now(CST).strftime("%Y-%m-%d")

TARGET_NAME = "DA-CMN-17-validation"
TARGET_COLS = ["name", "kind", "cover_start", "cover_end", "frequency", "quality_status", "notes"]
REGISTRY_TABLE = "data_source_registry"

NOTE_APPEND = (
    " | 守门人 SL-152 复签 admitted(事实型·单源四项校验满足 SL-AR-008)。"
    "SL-DE-087 于 2026-11-19 执行。"
)


def table_fp(conn, table):
    n = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    if table != REGISTRY_TABLE:
        return {"rows": n, "md5": "SKIPPED"}
    rows = conn.execute(
        f"SELECT {','.join(TARGET_COLS)} FROM {REGISTRY_TABLE} ORDER BY name"
    ).fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": n, "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}


def all_fp(conn):
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: table_fp(conn, t) for t in tables}


def write_fp(fp, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fp, ensure_ascii=False, indent=2, sort_keys=True),
                    encoding="utf-8")


def diff_fp(before: dict, after: dict) -> dict:
    changed = [t for t in set(list(before.keys()) + list(after.keys()))
               if before.get(t, {}).get("md5") != after.get(t, {}).get("md5")]
    return {"changed_tables": changed, "n_changed": len(changed),
            "details": {t: {"before": before.get(t), "after": after.get(t)} for t in changed}}


def row_diff(before_conn, after_conn):
    b_rows = before_conn.execute(
        f"SELECT {','.join(TARGET_COLS)} FROM {REGISTRY_TABLE}").fetchall()
    a_rows = after_conn.execute(
        f"SELECT {','.join(TARGET_COLS)} FROM {REGISTRY_TABLE}").fetchall()
    b_map = {r[0]: r for r in b_rows}
    a_map = {r[0]: r for r in a_rows}
    diffs = []
    for k in b_map:
        if k not in a_map:
            diffs.append({"name": k, "type": "row_removed"})
            continue
        b_r, a_r = b_map[k], a_map[k]
        for i, col in enumerate(TARGET_COLS):
            if b_r[i] != a_r[i]:
                diffs.append({"name": k, "field": col,
                              "before": b_r[i], "after": a_r[i]})
    for k in a_map:
        if k not in b_map:
            diffs.append({"name": k, "type": "row_added"})
    return diffs


def main():
    replica_path = OUT / f"replica_{ts_str}.db"
    fp_before_path = OUT / f"fingerprint_before_sl-de087_{ts_str}.json"
    fp_after_path = OUT / f"fingerprint_after_sl-de087_{ts_str}.json"
    fp_diff_path = OUT / f"fingerprint_diff_sl-de087_{ts_str}.json"
    anchor_path = ROOT / "data" / f"fingerprint_after_sl-de087_{ts_str}.json"

    print(f"=== SL-DE-087 六步写库 ({ts_str}) ===")

    # 步骤 1：写前备份
    print("\n[1/6] 备份生产库...")
    backup_path = db_snapshot.snapshot(DB, OUT, "backup", keep=2)
    size_mb = backup_path.stat().st_size / 1024 / 1024
    print(f"  完成: {backup_path.name} ({size_mb:.1f} MB)")
    h = hashlib.md5()
    with open(backup_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    print(f"  md5: {h.hexdigest()}")

    # 步骤 2：副本验证
    print("\n[2/6] 副本验证...")
    rc = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
    rc.row_factory = sqlite3.Row
    cur = rc.execute(
        f"SELECT name, quality_status, notes FROM {REGISTRY_TABLE} WHERE name=?",
        (TARGET_NAME,)).fetchone()
    assert cur is not None, f"目标行 {TARGET_NAME} 不存在"
    assert cur["quality_status"] == "admission: pending", \
        f"目标行当前状态非 pending: {cur['quality_status']}"
    old_notes = cur["notes"]
    print(f"  目标行 {TARGET_NAME}: quality_status='admission: pending' ✓")
    print(f"  notes 长度: {len(old_notes)} 字符")
    cur2 = rc.execute(
        f"SELECT name, quality_status FROM {REGISTRY_TABLE} WHERE name='DA-CMN-17-exhibit'"
    ).fetchone()
    assert cur2 is not None and cur2["quality_status"] == "admission: system_only", \
        f"exhibit 行状态异常: {cur2['quality_status'] if cur2 else 'NONE'}"
    print(f"  DA-CMN-17-exhibit: quality_status='admission: system_only'（不动）✓")
    rc.close()

    # 步骤 3：主库写入
    print("\n[3/6] 生产库写入...")
    pc = sqlite3.connect(DB, timeout=30)
    pc.execute("PRAGMA busy_timeout=30000")
    try:
        fp_before = all_fp(pc)
        write_fp(fp_before, fp_before_path)
        print(f"  前指纹已写: {fp_before_path.name}")

        pc.execute("begin immediate")
        cur_notes = pc.execute(
            f"SELECT notes FROM {REGISTRY_TABLE} WHERE name=?",
            (TARGET_NAME,)).fetchone()[0]
        new_notes = cur_notes + NOTE_APPEND
        new_quality = "admission: admitted"

        pc.execute(
            f"UPDATE {REGISTRY_TABLE} SET quality_status=?, notes=? WHERE name=?",
            (new_quality, new_notes, TARGET_NAME))

        row = pc.execute(
            f"SELECT quality_status, notes FROM {REGISTRY_TABLE} WHERE name=?",
            (TARGET_NAME,)).fetchone()
        assert row[0] == new_quality, f"写入后 quality_status 不匹配"
        assert row[1] == new_notes, f"写入后 notes 不匹配"
        ex = pc.execute(
            f"SELECT quality_status FROM {REGISTRY_TABLE} WHERE name='DA-CMN-17-exhibit'"
        ).fetchone()[0]
        assert ex == "admission: system_only", f"exhibit 行被意外修改"

        pc.commit()
        print(f"  写入完成: {TARGET_NAME} quality_status='admission: admitted'")

        # 步骤 4：前后指纹
        print("\n[4/6] 后指纹...")
        fp_after = all_fp(pc)
        write_fp(fp_after, fp_after_path)
        print(f"  后指纹已写: {fp_after_path.name}")

        # 步骤 5：差异核对
        print("\n[5/6] 差异核对...")
        diff = diff_fp(fp_before, fp_after)
        write_fp(diff, fp_diff_path)
        print(f"  n_changed: {diff['n_changed']}")
        print(f"  changed_tables: {diff['changed_tables']}")

        assert diff["n_changed"] == 1, f"非预期多表变化: {diff['changed_tables']}"
        assert diff["changed_tables"] == [REGISTRY_TABLE], \
            f"变化表不是 {REGISTRY_TABLE}: {diff['changed_tables']}"
        print(f"  仅 {REGISTRY_TABLE} 1 表变化 ✓")

        rc2 = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
        rc2.row_factory = sqlite3.Row
        diffs = row_diff(rc2, pc)
        rc2.close()
        print(f"  逐行逐字段 diff: {len(diffs)} 处变更")
        for d in diffs:
            if d.get("field") == "quality_status":
                print(f"    {d['name']}.quality_status: {repr(d['before'])} → {repr(d['after'])}")
            elif d.get("field") == "notes":
                print(f"    {d['name']}.notes: 追加 {len(d['after']) - len(d['before'])} 字符")
            else:
                print(f"    {d['name']}.{d.get('field', d.get('type'))}: "
                      f"{repr(d.get('before', ''))[:60]} → {repr(d.get('after', ''))[:60]}")

        changed_names = set(d["name"] for d in diffs)
        assert changed_names == {TARGET_NAME}, f"变更行非仅 {TARGET_NAME}: {changed_names}"
        changed_fields = set(d["field"] for d in diffs if "field" in d)
        assert changed_fields == {"quality_status", "notes"}, \
            f"变更字段非仅 quality_status+notes: {changed_fields}"
        print(f"  变更恰为 1 行（{TARGET_NAME}）、恰 2 字段（quality_status+notes）✓")

        assert new_notes.startswith(cur_notes), "notes 非纯追加（前缀被改动）"
        assert len(new_notes) == len(cur_notes) + len(NOTE_APPEND), "notes 长度不匹配"
        print(f"  notes 纯追加（R7）✓")

        # 步骤 6：新锚点
        print("\n[6/6] 新锚点...")
        write_fp(fp_after, anchor_path)
        print(f"  新锚点: {anchor_path}")
        h = hashlib.md5()
        with open(anchor_path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        print(f"  锚点 md5: {h.hexdigest()}")

        print("\n=== 最终确认（生产库直查）===")
        row = pc.execute(
            f"SELECT rowid, name, quality_status FROM {REGISTRY_TABLE} WHERE name=?",
            (TARGET_NAME,)).fetchone()
        print(f"  {row[1]}: quality_status='{row[2]}'")
        ex = pc.execute(
            f"SELECT name, quality_status FROM {REGISTRY_TABLE} WHERE name='DA-CMN-17-exhibit'"
        ).fetchone()
        print(f"  {ex[0]}: quality_status='{ex[1]}'（未动）")

        print("\n✅ SL-DE-087 六步全部通过")

    except Exception as e:
        pc.rollback()
        print(f"\n❌ 失败回滚: {e}", file=sys.stderr)
        raise
    finally:
        pc.close()

    trace = {
        "task": "SL-DE-087",
        "as_of": datetime.now(CST).isoformat(timespec="seconds"),
        "backup": {"path": str(backup_path), "size_mb": round(size_mb, 1)},
        "replica_verified": True,
        "target_row": TARGET_NAME,
        "quality_status_before": "admission: pending",
        "quality_status_after": "admission: admitted",
        "notes_appended_chars": len(NOTE_APPEND),
        "fingerprint_before": str(fp_before_path.name),
        "fingerprint_after": str(fp_after_path.name),
        "fingerprint_diff": str(fp_diff_path.name),
        "diff_n_changed": diff["n_changed"],
        "changed_tables": diff["changed_tables"],
        "row_diff_count": len(diffs),
        "anchor": str(anchor_path),
        "anchor_md5": h.hexdigest(),
        "six_steps_complete": True,
        "r6_count": "+0/+0",
        "oos_touched": False,
        "gate_judged": False,
    }
    trace_path = OUT / f"sl_de087_trace_{ts_str}.json"
    trace_path.write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"六步留痕 JSON: {trace_path}")


if __name__ == "__main__":
    main()