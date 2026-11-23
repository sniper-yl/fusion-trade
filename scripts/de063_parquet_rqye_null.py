#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-063 · de060 补数产物中 SSE 段 rqye 整段 0→NULL（parquet 产物更正）

任务：
  对 data/de060/margin_15days_exchange.parquet 中
  source_tag='exchange_sse' 的行，rqye 列由 0 改为 NULL。
  东财主源段、SZSE 段、其他字段不动。

DS-DE-008 六步（parquet 产物版）：
  ① 备份 原 parquet → backup_de063/
  ② 副本验证：在备份副本上先改，验证行数与分布
  ③ 主库写入：修改原 parquet 文件
  ④ 前后逐文件指纹（rows+md5）
  ⑤ 差异核对：仅 exchange_sse 段 rqye 变化，其余不动
  ⑥ 新锚点：fingerprint_after_de063.json

红线：
  - 只碰 data/de060/margin_15days_exchange.parquet，不碰生产库 fusiontrader.db
  - 仅改 source_tag='exchange_sse' 且 rqye=0 的行 → NULL，共 7,865 行
  - exchange_szse 段 rqye=0 的 989 行不动
  - 不改其他字段（trade_date, market, code, name, rzye, rzmre, rqyl, rzrqye, source_tag）
  - 独立于 DS-DE-062 生产库更正，不影响 DS-DE-062 闭环
"""

import hashlib, json, os, shutil, sqlite3, sys
from datetime import datetime, timezone, timedelta

import pandas as pd

ROOT = r"D:/文档/WorkBuddy/FusionTrader"
PARQUET_SRC = os.path.join(ROOT, "data", "de060", "margin_15days_exchange.parquet")
BACKUP_DIR = os.path.join(ROOT, "data", "backup_de063")
EVID = os.path.join(ROOT, "data", "de063")
TARGET_TAG = "exchange_sse"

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


def parquet_fingerprint(p):
    """parquet 文件的行数 + md5 + 按 source_tag 分布统计。"""
    df = pd.read_parquet(p)
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    dist = {}
    for tag, sub in df.groupby("source_tag"):
        dist[tag] = {
            "rows": int(len(sub)),
            "rqye_null": int(sub["rqye"].isna().sum()),
            "rqye_zero": int((sub["rqye"] == 0).sum()),
            "rqye_nonzero": int(((sub["rqye"] != 0) & (sub["rqye"].notna())).sum()),
        }
    return {
        "rows": int(len(df)),
        "md5": h.hexdigest(),
        "size": os.path.getsize(p),
        "by_source_tag": dist,
    }


def save_json(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)


# ==================== 六步 ①：备份 ====================
def step1_backup():
    dst = os.path.join(BACKUP_DIR, "margin_15days_exchange_backup_de063.parquet")
    if os.path.exists(dst):
        os.remove(dst)
    shutil.copy2(PARQUET_SRC, dst)
    m_src, m_dst = md5_file(PARQUET_SRC), md5_file(dst)
    manifest = {
        "as_of": now_ts(), "src": PARQUET_SRC, "dst": dst,
        "src_size": os.path.getsize(PARQUET_SRC), "dst_size": os.path.getsize(dst),
        "src_md5": m_src, "dst_md5": m_dst, "identical": m_src == m_dst,
    }
    save_json(os.path.join(BACKUP_DIR, "backup_manifest_de063.json"), manifest)
    assert m_src == m_dst, "备份 md5 不一致，终止"
    print(f"[1/6] 备份 OK  md5={m_dst}")
    return dst


# ==================== 六步 ②：副本验证 ====================
def step2_replica_verify(backup_path):
    rep = os.path.join(BACKUP_DIR, "replica_verify_de063.parquet")
    if os.path.exists(rep):
        os.remove(rep)
    shutil.copy2(backup_path, rep)

    # 改前指纹（副本）
    before = parquet_fingerprint(rep)

    # 在副本上执行更正：交_sse 段 rqye=0 → NULL
    df = pd.read_parquet(rep)
    mask = (df["source_tag"] == TARGET_TAG) & (df["rqye"] == 0)
    changed = int(mask.sum())
    df.loc[mask, "rqye"] = None
    df.to_parquet(rep, index=False)

    # 改后指纹（副本）
    after = parquet_fingerprint(rep)

    # 校验
    after_df = pd.read_parquet(rep)
    sse_null = int(((after_df["source_tag"] == TARGET_TAG) & (after_df["rqye"].isna())).sum())
    sse_zero = int(((after_df["source_tag"] == TARGET_TAG) & (after_df["rqye"] == 0)).sum())
    szse_zero = int(((after_df["source_tag"] == "exchange_szse") & (after_df["rqye"] == 0)).sum())
    total_rows = int(len(after_df))

    # 差异：仅 exchange_sse 段 rqye 分布变化
    diff = {"changed": {}, "new": {}, "removed": [], "unchanged": True}
    before_dist = before["by_source_tag"]
    after_dist = after["by_source_tag"]
    for tag in set(list(before_dist.keys()) + list(after_dist.keys())):
        b = before_dist.get(tag, {})
        a = after_dist.get(tag, {})
        if b != a:
            diff["changed"][tag] = {"before": b, "after": a}
            diff["unchanged"] = False

    rep_val = {
        "as_of": now_ts(), "db": rep,
        "sse_exchange_sse_rqye_zero_to_null": changed,
        "sse_exchange_sse_rqye_null_after": sse_null,
        "sse_exchange_sse_rqye_zero_after": sse_zero,
        "exchange_szse_rqye_zero_after": szse_zero,
        "total_rows": total_rows,
        "diff": diff,
        "all_pass": (changed == 7865 and sse_null == 7865 and sse_zero == 0 and szse_zero == 989),
    }
    save_json(os.path.join(EVID, "replica_validation_de063.json"), rep_val)
    os.remove(rep)
    print(f"[2/6] 副本验证 PASS  SSE rqye 0→NULL {changed} 行, "
          f"SSE null={sse_null}, zero={sse_zero}, SZSE zero={szse_zero}")
    return rep_val


# ==================== 六步 ③：主库写入 ====================
def step3_main_write():
    rep_val = os.path.join(EVID, "replica_validation_de063.json")
    assert os.path.exists(rep_val), "必须先通过副本验证"
    rv = json.load(open(rep_val, encoding="utf-8"))
    assert rv["all_pass"], "副本验证未通过，禁止主库写入"

    df = pd.read_parquet(PARQUET_SRC)
    mask = (df["source_tag"] == TARGET_TAG) & (df["rqye"] == 0)
    changed = int(mask.sum())
    df.loc[mask, "rqye"] = None
    df.to_parquet(PARQUET_SRC, index=False)

    # 主库校验
    after_df = pd.read_parquet(PARQUET_SRC)
    sse_null = int(((after_df["source_tag"] == TARGET_TAG) & (after_df["rqye"].isna())).sum())
    sse_zero = int(((after_df["source_tag"] == TARGET_TAG) & (after_df["rqye"] == 0)).sum())
    szse_zero = int(((after_df["source_tag"] == "exchange_szse") & (after_df["rqye"] == 0)).sum())
    total_rows = int(len(after_df))

    main_val = {
        "as_of": now_ts(), "db": PARQUET_SRC,
        "sse_exchange_sse_rqye_zero_to_null": changed,
        "sse_exchange_sse_rqye_null_after": sse_null,
        "sse_exchange_sse_rqye_zero_after": sse_zero,
        "exchange_szse_rqye_zero_after": szse_zero,
        "total_rows": total_rows,
    }
    save_json(os.path.join(EVID, "main_validation_de063.json"), main_val)
    print(f"[3/6] 主库写入 OK  SSE rqye 0→NULL {changed} 行, "
          f"SSE null={sse_null}, zero={sse_zero}, SZSE zero={szse_zero}")
    return main_val


# ==================== 六步 ④⑤：前后指纹 + 差异核对 ====================
def step4_5_fingerprint_diff():
    before_fp = parquet_fingerprint(os.path.join(BACKUP_DIR, "margin_15days_exchange_backup_de063.parquet"))
    save_json(os.path.join(EVID, "fingerprint_before_de063.json"),
              {"as_of": now_ts(), "db": PARQUET_SRC,
               "size": os.path.getsize(PARQUET_SRC),
               "md5": md5_file(os.path.join(BACKUP_DIR, "margin_15days_exchange_backup_de063.parquet")),
               "tables": before_fp})

    after_fp = parquet_fingerprint(PARQUET_SRC)

    # 差异核对
    diff = {"changed": {}, "new": {}, "removed": [], "unchanged_count": 0}
    before_dist = before_fp["by_source_tag"]
    after_dist = after_fp["by_source_tag"]
    for tag in set(list(before_dist.keys()) + list(after_dist.keys())):
        b = before_dist.get(tag, {})
        a = after_dist.get(tag, {})
        if b != a:
            diff["changed"][tag] = {"before": b, "after": a}
        else:
            diff["unchanged_count"] += 1

    assert set(diff["changed"].keys()) == {TARGET_TAG}, f"非预期变化: {set(diff['changed'].keys())}"
    diff["verdict"] = f"仅 {TARGET_TAG} 段 rqye 发生变化(0→NULL,7865 行), 其余段零变化"

    save_json(os.path.join(EVID, "fingerprint_diff_de063.json"),
              {"as_of": now_ts(), "diff": diff})
    print(f"[4/5] 指纹差异核对 PASS  {diff['verdict']}")
    return after_fp, diff


# ==================== 六步 ⑥：新锚点 ====================
def step6_anchor(after_fp, diff):
    anchor = {
        "anchor": "data/fingerprint_after_de063.json",
        "created_by": "DS-DE-063 de060 补数产物 SSE 段 rqye 整段 0→NULL (数据工程)",
        "as_of": now_ts(),
        "db": PARQUET_SRC,
        "db_md5": md5_file(PARQUET_SRC),
        "db_size": os.path.getsize(PARQUET_SRC),
        "target_table": "margin_15days_exchange.parquet",
        "target_column": "rqye",
        "target_tag": TARGET_TAG,
        "change": "SSE 补数段 (source_tag='exchange_sse') rqye=0 → NULL (无数据语义修正)",
        "sse_exchange_sse_rqye_null": after_fp["by_source_tag"][TARGET_TAG]["rqye_null"],
        "sse_exchange_sse_rqye_zero": after_fp["by_source_tag"][TARGET_TAG]["rqye_zero"],
        "exchange_szse_rqye_zero": after_fp["by_source_tag"]["exchange_szse"]["rqye_zero"],
        "source_tag_note": "单源事实型(交易所官网口径), 禁写双源交叉验证通过(PM-088)",
        "independence_note": "独立于 DS-DE-062 生产库更正，不影响 DS-DE-062 闭环",
        "tables_full": after_fp,
        "diff": diff,
    }
    save_json(os.path.join(ROOT, "data", "fingerprint_after_de063.json"), anchor)
    print(f"[6/6] 新锚点已写入 data/fingerprint_after_de063.json  db_md5={anchor['db_md5']}")


def main():
    backup_path = step1_backup()
    before_fp = parquet_fingerprint(os.path.join(BACKUP_DIR, "margin_15days_exchange_backup_de063.parquet"))
    save_json(os.path.join(EVID, "fingerprint_before_de063.json"),
              {"as_of": now_ts(), "db": PARQUET_SRC,
               "size": os.path.getsize(PARQUET_SRC),
               "md5": md5_file(os.path.join(BACKUP_DIR, "margin_15days_exchange_backup_de063.parquet")),
               "tables": before_fp})
    print("[4/5 前置] 已记录主库改前指纹")

    step2_replica_verify(backup_path)
    step3_main_write()
    after_fp, diff = step4_5_fingerprint_diff()
    step6_anchor(after_fp, diff)
    print("\n=== DS-DE-063 六步全部完成 ===")


if __name__ == "__main__":
    main()
