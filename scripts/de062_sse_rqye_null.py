#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-062 · SSE 补数段 rqye 整段 0→NULL（system line 两融库）

任务：
  将 store_sys_margin.db · sys_margin_stock_daily_hist 中
  SSE（market='SH'/'SSE'）市场 rqye=0 的记录全部改为 NULL。
  原因：SSE 官网接口不返回融券余量金额（东财主源该字段也为空），
  de060 补数时硬编码 rqye=0.0 会与「无数据」语义混淆，应统一置 NULL。

DS-DE-008 六步：
  ① 备份 主库 → backup_de062/
  ② 副本验证：在备份副本上先建 DDL/灌数/校验（不碰主库）
  ③ 主库写入：副本通过后才写入主库
  ④ 前后逐表指纹（rows+md5）
  ⑤ 差异核对：仅允许 sys_margin_stock_daily_hist 变化，其余表零变化
  ⑥ 新锚点：fingerprint_after_de062.json

红线：
  - 只碰 store_sys_margin.db，生产库 fusiontrader.db 零接触
  - 仅改 SSE 市场 rqye=0 → NULL，不改 SZSE，不改其他字段
  - source_tag/level_tag/validation 不动
  - level_tag='advice', validation='blocked_pending_resume' 保持不变
"""

import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone, timedelta

import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = r"D:/文档/WorkBuddy/FusionTrader"
TGT_DB = os.path.join(ROOT, "data", "store_sys_margin.db")
BACKUP_DIR = os.path.join(ROOT, "data", "backup_de062")
EVID = os.path.join(ROOT, "data", "de062")
TARGET_TABLE = "sys_margin_stock_daily_hist"
EXISTING_PROTECTED = ["sys_margin_account_daily", "sys_margin_market_daily",
                       "sys_margin_stock_daily", "sys_margin_stock_pool_daily"]

CST = timezone(timedelta(hours=8))
now_ts = lambda: datetime.now(CST).isoformat(timespec="seconds")

os.makedirs(EVID, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)


def md5_file(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def md5_db(db_path):
    """流式逐表行数+md5（大表不 fetchall）。"""
    conn = sqlite3.connect("file:%s?mode=ro" % db_path.replace("\\", "/"), uri=True)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    out = {}
    for t in tables:
        h = hashlib.md5()
        n = 0
        for row in conn.execute('SELECT * FROM "%s"' % t):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
    conn.close()
    return out


def save_json(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)


# ==================== 六步 ①：备份 ====================
def step1_backup():
    dst = os.path.join(BACKUP_DIR, "store_sys_margin_backup_de062.db")
    if os.path.exists(dst):
        os.remove(dst)
    db_snapshot.snapshot(TGT_DB, BACKUP_DIR, "store_sys_margin_backup_de062", keep=2, dest=dst)
    m_src, m_dst = md5_file(TGT_DB), md5_file(dst)
    manifest = {
        "as_of": now_ts(), "src": TGT_DB, "dst": dst,
        "src_size": os.path.getsize(TGT_DB), "dst_size": os.path.getsize(dst),
        "src_md5": m_src, "dst_md5": m_dst, "identical": m_src == m_dst,
    }
    save_json(os.path.join(BACKUP_DIR, "backup_manifest_de062.json"), manifest)
    assert m_src == m_dst, "备份 md5 不一致，终止"
    print(f"[1/6] 备份 OK  md5={m_dst}")
    return dst


# ==================== 六步 ②：副本验证 ====================
def step2_replica_verify(backup_path):
    rep = os.path.join(BACKUP_DIR, "replica_verify_de062.db")
    if os.path.exists(rep):
        os.remove(rep)
    db_snapshot.replica(backup_path, rep)

    # 先算副本改前指纹
    before = md5_db(rep)

    # 在副本上执行 UPDATE（SSE rqye=0 → NULL）
    conn = sqlite3.connect(rep.replace("\\", "/"))
    cur = conn.cursor()
    cur.execute("PRAGMA busy_timeout = 30000;")
    cur.execute(
        f"UPDATE {TARGET_TABLE} SET rqye = NULL "
        f"WHERE market IN ('SH','SSE') AND rqye = 0"
    )
    changed = cur.rowcount
    conn.commit()

    # 校验
    n_total = conn.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE}").fetchone()[0]
    n_sse_null = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE market IN ('SH','SSE') AND rqye IS NULL"
    ).fetchone()[0]
    n_sse_zero = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE market IN ('SH','SSE') AND rqye = 0"
    ).fetchone()[0]
    n_szse_zero = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE market IN ('SZ','SZSE') AND rqye = 0"
    ).fetchone()[0]
    n_szse_null = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE market IN ('SZ','SZSE') AND rqye IS NULL"
    ).fetchone()[0]
    conn.close()

    # 算改后指纹
    after = md5_db(rep)

    # 差异：仅允许 TARGET_TABLE 变化
    diff = {"changed": {}, "new": {}, "removed": [], "unchanged_count": 0}
    for t, a in after.items():
        if t not in before:
            diff["new"][t] = a
        elif a != before[t]:
            diff["changed"][t] = {"before": before[t], "after": a}
        else:
            diff["unchanged_count"] += 1
    for t in before:
        if t not in after:
            diff["removed"].append(t)

    # 保护表必须零变化
    for t in EXISTING_PROTECTED:
        if t in diff["changed"]:
            raise SystemExit(f"保护表 {t} 发生非预期变化，终止")

    rep_val = {
        "as_of": now_ts(), "db": rep,
        "sse_rqye_zero_to_null": changed,
        "sse_rqye_null_after": n_sse_null,
        "sse_rqye_zero_after": n_sse_zero,
        "szse_rqye_zero_after": n_szse_zero,
        "szse_rqye_null_after": n_szse_null,
        "total_rows": n_total,
        "diff": diff,
        "all_pass": (changed > 0 and n_sse_zero == 0 and
                     not diff["changed"].keys() - {TARGET_TABLE} and
                     not diff["new"] and not diff["removed"]),
    }
    save_json(os.path.join(EVID, "replica_validation_de062.json"), rep_val)
    os.remove(rep)
    print(f"[2/6] 副本验证 PASS  SSE rqye 0→NULL {changed} 行, "
          f"SSE null={n_sse_null}, zero={n_sse_zero}, "
          f"SZSE zero={n_szse_zero}, null={n_szse_null}")
    return rep_val


# ==================== 六步 ③：主库写入 ====================
def step3_main_write():
    rep_val = os.path.join(EVID, "replica_validation_de062.json")
    assert os.path.exists(rep_val), "必须先通过副本验证"
    rv = json.load(open(rep_val, encoding="utf-8"))
    assert rv["all_pass"], "副本验证未通过，禁止主库写入"

    conn = sqlite3.connect(TGT_DB.replace("\\", "/"))
    conn.execute("PRAGMA busy_timeout = 30000;")
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {TARGET_TABLE} SET rqye = NULL "
        f"WHERE market IN ('SH','SSE') AND rqye = 0"
    )
    changed = cur.rowcount
    conn.commit()

    # 主库校验
    n_sse_null = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE market IN ('SH','SSE') AND rqye IS NULL"
    ).fetchone()[0]
    n_sse_zero = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE market IN ('SH','SSE') AND rqye = 0"
    ).fetchone()[0]
    n_szse_zero = conn.execute(
        f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE market IN ('SZ','SZSE') AND rqye = 0"
    ).fetchone()[0]
    n_total = conn.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE}").fetchone()[0]
    conn.close()

    main_val = {
        "as_of": now_ts(), "db": TGT_DB,
        "sse_rqye_zero_to_null": changed,
        "sse_rqye_null_after": n_sse_null,
        "sse_rqye_zero_after": n_sse_zero,
        "szse_rqye_zero_after": n_szse_zero,
        "total_rows": n_total,
    }
    save_json(os.path.join(EVID, "main_validation_de062.json"), main_val)
    print(f"[3/6] 主库写入 OK  SSE rqye 0→NULL {changed} 行, "
          f"SSE null={n_sse_null}, zero={n_sse_zero}, SZSE zero={n_szse_zero}")
    return main_val


# ==================== 六步 ④⑤：前后指纹 + 差异核对 ====================
def step4_5_fingerprint_diff():
    before = json.load(open(os.path.join(EVID, "fingerprint_before_de062.json"), encoding="utf-8"))["tables"]
    after = md5_db(TGT_DB)

    diff = {"changed": {}, "new": {}, "removed": [], "unchanged_count": 0}
    for t, a in after.items():
        if t not in before:
            diff["new"][t] = a
        elif a != before[t]:
            diff["changed"][t] = {"before": before[t], "after": a}
        else:
            diff["unchanged_count"] += 1
    for t in before:
        if t not in after:
            diff["removed"].append(t)

    # 仅允许 TARGET_TABLE 变化
    assert set(diff["new"]) == set() and not diff["removed"], "出现新增/删除表"
    assert set(diff["changed"].keys()) == {TARGET_TABLE}, f"非预期表变化: {set(diff['changed'].keys())}"

    diff["verdict"] = f"仅 {TARGET_TABLE} 发生变化(SSE rqye 0→NULL), 其余 {diff['unchanged_count']} 表零变化"
    save_json(os.path.join(EVID, "fingerprint_diff_de062.json"),
              {"as_of": now_ts(), "diff": diff})
    print(f"[4/5] 指纹差异核对 PASS  {diff['verdict']}")
    return after, diff


# ==================== 六步 ⑥：新锚点 ====================
def step6_anchor(after, diff):
    anchor = {
        "anchor": "data/fingerprint_after_de062.json",
        "created_by": "DS-DE-062 SSE 补数段 rqye 整段 0→NULL (数据工程)",
        "as_of": now_ts(),
        "db": "data/store_sys_margin.db",
        "db_md5": md5_file(TGT_DB),
        "db_size": os.path.getsize(TGT_DB),
        "target_table": TARGET_TABLE,
        "change": "SSE market rqye=0 → NULL (无数据语义修正)",
        "source_tag_note": "单源事实型(东财/交易所官网), 禁写双源交叉验证通过(PM-088)",
        "level_tag": "advice",
        "validation": "blocked_pending_resume",
        "tables_full": after,
        "diff": diff,
    }
    save_json(os.path.join(ROOT, "data", "fingerprint_after_de062.json"), anchor)
    print(f"[6/6] 新锚点已写入 data/fingerprint_after_de062.json  db_md5={anchor['db_md5']}")


# ==================== 主流程 ====================
def main():
    # 六步 ① 备份
    backup_path = step1_backup()

    # 六步 ④ 前置指纹（备份后、主库写入前）
    before_fp = md5_db(TGT_DB)
    save_json(os.path.join(EVID, "fingerprint_before_de062.json"),
              {"as_of": now_ts(), "db": TGT_DB,
               "size": os.path.getsize(TGT_DB),
               "md5": md5_file(TGT_DB), "tables": before_fp})
    print("[4/5 前置] 已记录主库改前指纹")

    # 六步 ② 副本验证
    step2_replica_verify(backup_path)

    # 六步 ③ 主库写入
    step3_main_write()

    # 六步 ④⑤ 后指纹 + 差异核对
    after, diff = step4_5_fingerprint_diff()

    # 六步 ⑥ 新锚点
    step6_anchor(after, diff)

    print("\n=== DS-DE-062 六步全部完成 ===")


if __name__ == "__main__":
    main()
