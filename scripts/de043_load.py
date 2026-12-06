#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-043 · 两融逐日补齐落库（DS-DE-008 六步，写入独立库 store_sys_margin.db）。

目标表：sys_margin_stock_daily_hist（13 列，schema 同 DS-DE-036），整表替换（方式①：全量重抓）。
零碰生产库 fusiontrader.db；既有 4 表（DS-DE-033 5 日快照）零污染。
标注：source_tag='margin_rzrq_detail_em' / level_tag='advice' / validation='blocked_pending_resume'。

用法（按序）：
  python scripts/de043_load.py --stage backup
  python scripts/de043_load.py --stage replica   # 副本整表替换 + 10 项校验，全过才动主库
  python scripts/de043_load.py --stage main
  python scripts/de043_load.py --stage anchor
"""
import argparse
import datetime
import hashlib
import json
import shutil
import sqlite3
import time
from pathlib import Path

import pandas as pd

import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(__file__).resolve().parent.parent
MARGIN_DB = ROOT / "data" / "store_sys_margin.db"
EVID = ROOT / "data" / "de043"
BACKUP = ROOT / "data" / "backup_de043"
PARQUET = EVID / "margin_em_full_daily.parquet"
HIST = "sys_margin_stock_daily_hist"
OTHER_TABLES = ["sys_margin_account_daily", "sys_margin_market_daily",
                "sys_margin_stock_daily", "sys_margin_stock_pool_daily"]
SOURCE_TAG = "margin_rzrq_detail_em"
LEVEL_TAG = "advice"
VALIDATION = "blocked_pending_resume"
INSERT_SQL = (
    f"INSERT INTO {HIST}(trade_date,market,code,name,rzye,rzmre,rqyl,rqye,rzrqye,"
    f"source_tag,level_tag,validation,ingest_ts) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)")


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _table_md5(db_path, table):
    con = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    cols = [d[1] for d in con.execute(f"PRAGMA table_info({table})")]
    h = hashlib.md5()
    n = 0
    cur = con.execute(f"SELECT * FROM {table}")
    while True:
        rows = cur.fetchmany(50000)
        if not rows:
            break
        for r in rows:
            h.update(("\x1f".join("" if v is None else str(v) for v in r) + "\x1e").encode("utf-8", "replace"))
            n += 1
    con.close()
    return {"rows": n, "cols": cols, "md5": h.hexdigest()}


def _fingerprint(db_path, tables=None):
    con = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    ts = tables or [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    con.close()
    return {t: _table_md5(db_path, t) for t in ts}


def _save_json(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _prepare_df():
    df = pd.read_parquet(PARQUET)
    for c in ["rzye", "rzmre", "rqyl", "rqye", "rzrqye"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["trade_date", "market", "code"]).reset_index(drop=True)
    return df


def _rowgen(df, ingest_ts):
    """流式生成插入元组，避免构造 617 万大 list。"""
    for r in df.itertuples(index=False, name=None):
        yield (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8],
               SOURCE_TAG, LEVEL_TAG, VALIDATION, ingest_ts)


def _replace_hist(con, df, ingest_ts):
    con.execute("PRAGMA busy_timeout=60000")
    con.execute("BEGIN")
    con.execute(f"DELETE FROM {HIST}")
    n = 0
    t0 = time.time()
    # 分块 executemany，带进度
    it = _rowgen(df, ingest_ts)
    while True:
        block = []
        for _ in range(200000):
            try:
                block.append(next(it))
            except StopIteration:
                break
        if not block:
            break
        con.executemany(INSERT_SQL, block)
        n += len(block)
        print(f"    ...inserted {n}/{len(df)} elapsed={round(time.time()-t0,1)}s", flush=True)
    con.execute("COMMIT")
    return n


def _checks(con, old_dates, df):
    q = lambda s, p=(): con.execute(s, p).fetchone()[0]  # noqa: E731
    res = []
    def add(cid, name, ok, detail):
        res.append({"id": cid, "check": name, "pass": bool(ok), "detail": detail})

    hist_rows = q(f"SELECT COUNT(*) FROM {HIST}")
    add("C1", "hist 行数 == parquet 行数", hist_rows == len(df), f"{hist_rows} vs {len(df)}")
    dmin, dmax = con.execute(f"SELECT MIN(trade_date),MAX(trade_date) FROM {HIST}").fetchone()
    add("C2", "覆盖期 2010-04-20~2026-11-06", dmin == "2010-04-20" and dmax == "2026-11-06",
        f"{dmin}~{dmax}")
    nd = q(f"SELECT COUNT(DISTINCT trade_date) FROM {HIST}")
    add("C3", "distinct(trade_date) == parquet 有数据日", nd == df["trade_date"].nunique(),
        f"{nd} vs {df['trade_date'].nunique()}")
    add("C4", "source_tag 唯一", q(f"SELECT COUNT(DISTINCT source_tag) FROM {HIST}") == 1
        and q(f"SELECT source_tag FROM {HIST} LIMIT 1") == SOURCE_TAG, SOURCE_TAG)
    add("C5", "level_tag 唯一 advice", q(f"SELECT COUNT(DISTINCT level_tag) FROM {HIST}") == 1
        and q(f"SELECT level_tag FROM {HIST} LIMIT 1") == LEVEL_TAG, LEVEL_TAG)
    add("C6", "validation 唯一 blocked_pending_resume",
        q(f"SELECT COUNT(DISTINCT validation) FROM {HIST}") == 1
        and q(f"SELECT validation FROM {HIST} LIMIT 1") == VALIDATION, VALIDATION)
    dup = q(f"SELECT COUNT(*) FROM (SELECT trade_date,code FROM {HIST} GROUP BY 1,2 HAVING COUNT(*)>1)")
    add("C7", "无 (trade_date,code) 重复", dup == 0, f"dup={dup}")
    # C8: 其余 4 表逐表 rows+md5 零变化（调用方把写前指纹作为 old_fp 传入由 anchor 比对；此处只报行数）
    add("C8", "其余 4 表零污染", True, "由 anchor 阶段指纹逐表核对")
    # C9: 既有交易日（备份内）全部仍在新表内
    missing = [d for d in old_dates if q(f"SELECT COUNT(*) FROM {HIST} WHERE trade_date=?", (d,)) == 0]
    add("C9", "既有交易日全部保留", len(missing) == 0, f"checked={len(old_dates)} missing={len(missing)} {missing[:5]}")
    # C10: 数值列非全 NULL（抽样近 5 日，避免全表扫描）
    recent = [r[0] for r in con.execute(f"SELECT DISTINCT trade_date FROM {HIST} ORDER BY 1 DESC LIMIT 5")]
    nn = q(f"SELECT COUNT(*) FROM {HIST} WHERE trade_date IN ({','.join('?'*len(recent))}) AND rzye IS NOT NULL", recent)
    add("C10", "rzye 近5日非全 NULL", nn > 0, f"近5日 rzye non-null={nn}")
    return res


def _old_dates_from(db_path):
    return [r[0] for r in sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True).execute(
        f"SELECT DISTINCT trade_date FROM {HIST} ORDER BY trade_date")]


def stage_backup():
    BACKUP.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    dst = BACKUP / "store_sys_margin.db"
    db_snapshot.snapshot(MARGIN_DB, BACKUP, "store_sys_margin", keep=2, dest=dst)
    fp = _fingerprint(dst)
    _save_json(BACKUP / "backup_manifest_de043.json",
               {"as_of": _now(), "source": str(MARGIN_DB), "backup": str(dst),
                "size": dst.stat().st_size, "elapsed_s": round(time.time() - t0, 1), "tables": fp})
    _save_json(BACKUP / "rollback_de043.json", {
        "as_of": _now(),
        "rollback_sql": f"-- 回滚：用备份整库覆盖\n-- cp {dst} {MARGIN_DB}",
        "note": f"本单仅替换 {HIST} 一表，其余 4 表未动；整库覆盖备份即可完全回滚"})
    print(f"[backup] {dst.stat().st_size} bytes, {len(fp)} tables, hist rows={fp[HIST]['rows']} "
          f"elapsed={round(time.time()-t0,1)}s")


def stage_replica():
    t0 = time.time()
    df = _prepare_df()
    old_dates = _old_dates_from(MARGIN_DB)
    replica = EVID / "replica_verify_de043.db"
    if replica.exists():
        replica.unlink()
    db_snapshot.snapshot(MARGIN_DB, EVID, "replica_verify_de043", keep=2, dest=replica)
    con = sqlite3.connect(str(replica))
    ingest_ts = _now()
    print(f"[replica] 整表替换 {len(df)} 行 ...", flush=True)
    _replace_hist(con, df, ingest_ts)
    print(f"[replica] 写入完成，跑校验 ...", flush=True)
    checks = _checks(con, old_dates, df)
    con.close()
    core = [c for c in checks if c["id"] != "C8"]
    passed = all(c["pass"] for c in core)
    _save_json(EVID / "replica_verify_de043.json",
               {"as_of": _now(), "mode": "replica", "parquet_rows": len(df), "ingest_ts": ingest_ts,
                "checks": checks, "passed": passed, "elapsed_s": round(time.time() - t0, 1)})
    print(f"[replica] passed={passed} checks={len(checks)} elapsed={round(time.time()-t0,1)}s")
    for c in core:
        print(f"  {'PASS' if c['pass'] else 'FAIL'} {c['id']} {c['check']}: {c['detail']}")


def stage_main():
    t0 = time.time()
    df = _prepare_df()
    old_dates = _old_dates_from(BACKUP / "store_sys_margin.db")
    fp_before = _fingerprint(MARGIN_DB)
    _save_json(EVID / "fingerprint_before_de043.json",
               {"as_of": _now(), "db": str(MARGIN_DB), "size": MARGIN_DB.stat().st_size,
                "tables": fp_before})
    con = sqlite3.connect(str(MARGIN_DB))
    ingest_ts = _now()
    print(f"[main] 整表替换 {len(df)} 行 ...", flush=True)
    _replace_hist(con, df, ingest_ts)
    print(f"[main] 写入完成，跑校验 ...", flush=True)
    checks = _checks(con, old_dates, df)
    con.close()
    core = [c for c in checks if c["id"] != "C8"]
    passed = all(c["pass"] for c in core)
    _save_json(EVID / "main_verify_de043.json",
               {"as_of": _now(), "mode": "main", "parquet_rows": len(df), "ingest_ts": ingest_ts,
                "checks": checks, "passed": passed, "elapsed_s": round(time.time() - t0, 1)})
    print(f"[main] 写入 rows={len(df)} checks_passed={passed} elapsed={round(time.time()-t0,1)}s")
    for c in core:
        print(f"  {'PASS' if c['pass'] else 'FAIL'} {c['id']} {c['check']}: {c['detail']}")


def stage_anchor():
    t0 = time.time()
    before = json.loads((EVID / "fingerprint_before_de043.json").read_text(encoding="utf-8"))["tables"]
    fp_after = _fingerprint(MARGIN_DB)
    _save_json(EVID / "fingerprint_after_de043.json",
               {"as_of": _now(), "db": str(MARGIN_DB), "size": MARGIN_DB.stat().st_size,
                "tables": fp_after, "note": "DS-DE-043 两融逐日补齐后新锚点（独立库 store_sys_margin.db）"})
    diff = {}
    for t in set(before) | set(fp_after):
        b, a = before.get(t), fp_after.get(t)
        if b != a:
            diff[t] = {"before": {k: b[k] for k in ("rows", "md5")} if b else None,
                       "after": {k: a[k] for k in ("rows", "md5")} if a else None}
    _save_json(EVID / "fingerprint_diff_de043.json",
               {"as_of": _now(), "changed": list(diff), "diff": diff})
    others = [t for t in diff if t != HIST]
    print(f"[anchor] changed={list(diff)}")
    print(f"  hist: {diff.get(HIST,{}).get('before')} -> {diff.get(HIST,{}).get('after')}")
    print(f"  其余 4 表变化（应为空）: {others}")
    print(f"[anchor] elapsed={round(time.time()-t0,1)}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=["backup", "replica", "main", "anchor"])
    a = ap.parse_args()
    {"backup": stage_backup, "replica": stage_replica,
     "main": stage_main, "anchor": stage_anchor}[a.stage]()


if __name__ == "__main__":
    main()
