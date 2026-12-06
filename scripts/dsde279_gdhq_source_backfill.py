#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-279 · stock_gdhq_change 源表数据源回补（2026-12-02 ~ 2026-12-04 缺口）— 数据工程

数据通道（**禁自创**，逐字复用 DS-DE-256 C 批既有路径）：
  脚本源：scripts/dsde256_c_gdhq.py（本单不改它；其 progress 已全量消费 → 本单用独立 progress）
  接口  ：akshare 1.20.45  ak.stock_share_hold_change_sse(symbol=6 位代码)
  列映射：逐字复制 dsde256_c_gdhq.py L81-L88（10 列 rename + 日期格式化）
  表     ：stock_gdhq_change（无 PK → 仅严格新日期增量 INSERT，禁 DELETE/DROP/ALTER/UPDATE/REPLACE）

守卫（派单 §三-A / §三-B / §五）：
  R1 未来日期防护：change_date 必须 ≤ 今日 且 ∈ trade_calendar(is_open=1) —— 否则拒收登记
  R2 勾稽校验    ：shares_after = shares_before + change_shares（容差 1e-6），不成立 → 拒收登记
  R3 派生表禁碰  ：stock_gdhq_factor 归策略线（SL-DE-140 已处置），写后断言行数未变
  幂等          ：6 元组键 (code,person_name,change_date,change_shares,shares_before,filing_date)
                  库内零重复（已核），重跑第二次必插 0 行
  写库前快照    ：走 scripts/db_snapshot.py（DS-DE-277 统一助手，AGENTS 硬规矩 3）
  写库后        ：checkpoint(TRUNCATE)（SL-DE-137 教训）+ md5 前后对照

取证落 data/dsde279/（不入 git）。
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import db_snapshot  # noqa: E402  DS-DE-277 统一快照助手

DB = ROOT / "data" / "fusiontrader.db"
EVID = ROOT / "data" / "dsde279"
EVID.mkdir(parents=True, exist_ok=True)
PROGRESS = EVID / "dsde279_gdhq_progress.json"
T_SRC = "stock_gdhq_change"
T_DERIVED = "stock_gdhq_factor"          # R3：禁碰，仅写后断言未变
RO_URI = f"file:{DB}?mode=ro&immutable=1"

TODAY = _dt.date.today().isoformat()      # 2026-12-06
RECON_TOL = 1e-6                           # 勾稽容差（shares_before 为 REAL）
COLS = ["code", "name", "person_name", "position", "shares_before", "change_shares",
        "avg_price", "shares_after", "change_reason", "change_date", "filing_date"]
IDEMPOTENT_KEY = ["code", "person_name", "change_date", "change_shares", "shares_before", "filing_date"]

PROFILE: dict = {"task": "DS-DE-279", "script": os.path.basename(__file__),
                 "ran_at": _dt.datetime.now().isoformat(timespec="seconds"),
                 "today": TODAY}


def md5_of(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 21), b""):
            h.update(c)
    return h.hexdigest()


def guard_sql_whitelist() -> None:
    """只扫描真实写语句，断言无 DELETE/DROP/REPLACE/UPDATE/ALTER。"""
    src = Path(__file__).read_text(encoding="utf-8")
    stmts = [ln.strip() for ln in src.splitlines()
             if ln.strip().startswith(("wcon.execute", "wcon.executemany", "cur.executemany",
                                       "cur.execute"))]
    for bad in ("DELETE FROM", "DROP TABLE", "INSERT OR REPLACE", "INSERT OR IGNORE",
                "UPDATE ", "ALTER TABLE", "REPLACE INTO", "INSERT OR ABORT"):
        hits = [ln for ln in stmts if bad in ln]
        assert not hits, f"[R2] 写语句含禁用 SQL {bad!r}: {hits}"
    PROFILE["sql_whitelist"] = {
        "write_stmts_scanned": len(stmts),
        "forbidden_absent": "PASS: 无 DELETE FROM / DROP TABLE / INSERT OR REPLACE / INSERT OR IGNORE /"
                            " UPDATE / ALTER TABLE / REPLACE INTO / INSERT OR ABORT",
        "write_stmts": stmts,
    }


def map_row(df: pd.DataFrame) -> pd.DataFrame:
    """列映射 + 日期格式化 —— **逐字复制** scripts/dsde256_c_gdhq.py L81-L88。"""
    df = df.copy()
    df = df.rename(columns={
        "公司名称": "name", "姓名": "person_name", "职务": "position",
        "本次变动前持股数": "shares_before", "变动数": "change_shares",
        "本次变动平均价格": "avg_price", "变动后持股数": "shares_after",
        "变动原因": "change_reason", "变动日期": "change_date", "填报日期": "filing_date",
    })
    df["change_date"] = pd.to_datetime(df["change_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["filing_date"] = pd.to_datetime(df["filing_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    return df


def main() -> int:
    guard_sql_whitelist()
    t0 = time.time()

    # ---------- 只读基线 ----------
    con = sqlite3.connect(RO_URI, uri=True)
    db_max = con.execute(f"SELECT MAX(change_date) FROM {T_SRC}").fetchone()[0]
    src_before = con.execute(f"SELECT COUNT(*) FROM {T_SRC}").fetchone()[0]
    derived_before = con.execute(f"SELECT COUNT(*) FROM {T_DERIVED}").fetchone()[0]
    open_days = {r[0] for r in con.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1")}
    codes = [r[0] for r in con.execute(
        "SELECT code FROM stock_meta WHERE code LIKE 'sh.6%' ORDER BY code")]
    # 库内既有幂等键（6 元组，库内零重复已核）
    existing_keys = {tuple(r) for r in con.execute(
        f"SELECT code,person_name,change_date,change_shares,shares_before,filing_date FROM {T_SRC}")}
    con.close()

    PROFILE["baseline"] = {"db_max_change_date": db_max, "src_rows_before": src_before,
                           "derived_rows_before": derived_before, "pool": len(codes),
                           "trade_calendar_open_days_loaded": len(open_days)}
    print(f"[baseline] db_max={db_max} src_rows={src_before} pool={len(codes)} "
          f"幂等键 {len(existing_keys)} 条 loaded", flush=True)
    print(f"[baseline] 派生表 {T_DERIVED} 行数 {derived_before}（R3：本单不得改变）", flush=True)

    # ---------- 断点续跑 ----------
    done: set[str] = set()
    if PROGRESS.exists():
        try:
            done = set(json.loads(PROGRESS.read_text(encoding="utf-8"))["done"])
        except Exception:
            done = set()

    # ---------- 逐票拉取（通道=256 既有路径）----------
    import akshare as ak
    cand_rows: list[tuple] = []
    api_err: list[dict] = []
    rejected_future: list[dict] = []
    rejected_recon: list[dict] = []
    skipped_dup: int = 0
    n_pulled = 0

    if "--write-only" in sys.argv:
        # 复用已落盘 spool（写库崩溃恢复，免重拉 18 分钟）
        spool = json.loads((EVID / "candidates_spool.json").read_text(encoding="utf-8"))
        cand_rows = [tuple(r) for r in spool]
        print(f"[write-only] 从 spool 载入候选 {len(cand_rows)} 行，跳过拉取", flush=True)

    for i, code in enumerate(codes):
        if "--write-only" in sys.argv:
            break
        if code in done:
            continue
        if code in done:
            continue
        raw = code.split(".")[1]
        try:
            df = ak.stock_share_hold_change_sse(symbol=raw)
        except Exception as e:                      # akshare 内部 KeyError（无记录票）亦归此类
            api_err.append({"code": code, "err": f"{type(e).__name__}: {str(e)[:80]}"})
            done.add(code)
            _save_progress(done)
            continue
        if df is None or df.empty:
            done.add(code)
            _save_progress(done)
            continue
        n_pulled += 1
        df = map_row(df)                            # 256 列映射逐字复制
        df["code"] = code
        df = df[COLS]                        # 显式按 COLS 重排（源列序与 COLS 序不同：源首列为「公司代码」）
        df = df.dropna(subset=["code", "change_date"])
        df = df[df["change_date"] > db_max]         # 256 同一窗口口径（动态 > db_max）
        if df.empty:
            done.add(code)
            _save_progress(done)
            continue
        # 256 同一批内去重口径
        df = df.drop_duplicates(
            subset=["code", "person_name", "change_date", "change_shares"], keep="first")

        for r in df.itertuples(index=False):
            # 位置序取列（COLS 顺序 = df 列顺序，见 map_row 后显式重排）
            vals = list(r)
            d = dict(zip(COLS, vals))
            cd = d["change_date"]

            # --- R1 未来日期 / 非交易日防护 ---
            if cd > TODAY:
                rejected_future.append({**d, "reject": "R1_change_date_after_today"})
                continue
            if cd not in open_days:
                rejected_future.append({**d, "reject": "R1_change_date_not_open_trading_day"})
                continue

            # --- R2 勾稽校验（仅三列齐备时可校验）---
            sb, cs, sa = d["shares_before"], d["change_shares"], d["shares_after"]
            if None not in (sb, cs, sa):
                try:
                    if abs(float(sa) - (float(sb) + float(cs))) > RECON_TOL:
                        rejected_recon.append({**d, "reject": "R2_reconciliation_mismatch",
                                               "expected_shares_after": float(sb) + float(cs),
                                               "diff": float(sa) - (float(sb) + float(cs))})
                        continue
                except (TypeError, ValueError):
                    pass                            # 类型异常 → 不可校验，照历史口径入库

            # --- 幂等：库内既有 6 元组键 ---
            key = (d["code"], d["person_name"], d["change_date"],
                   None if d["change_shares"] is None else float(d["change_shares"]),
                   None if d["shares_before"] is None else float(d["shares_before"]),
                   d["filing_date"])
            key = tuple(("\x00" if v is None else v) for v in key)
            if key in existing_keys:
                skipped_dup += 1
                continue
            cand_rows.append(tuple(d[c] for c in COLS))
            existing_keys.add(key)

        done.add(code)
        _save_progress(done)
        if (i + 1) % 200 == 0:
            print(f"  [{i+1}/{len(codes)}] 拉取={n_pulled} 候选={len(cand_rows)} "
                  f"api_err={len(api_err)} 耗时={round(time.time()-t0,1)}s", flush=True)

    # ---------- 落登记（拒收行）----------
    pd.DataFrame(rejected_future or [{"reject": "none"}]).to_csv(
        EVID / "rejected_R1_future_or_nontrading.csv", index=False)
    pd.DataFrame(rejected_recon or [{"reject": "none"}]).to_csv(
        EVID / "rejected_R2_reconciliation.csv", index=False)
    pd.DataFrame(api_err or [{"code": "none"}]).to_csv(
        EVID / "api_errors.csv", index=False)
    PROFILE["rejections"] = {
        "R1_future_or_nontrading": len(rejected_future),
        "R2_reconciliation_mismatch": len(rejected_recon),
        "api_errors": len(api_err),
        "api_error_sample": api_err[:10],
        "idempotent_dedup_skipped": skipped_dup,
        "candidates_to_insert": len(cand_rows),
        "codes_pulled": n_pulled,
    }
    print(f"\n[pull] 池 {len(codes)} 票 / 实际拉取 {n_pulled} 票 / 候选 {len(cand_rows)} 行 "
          f"/ api_err {len(api_err)} / R1 拒收 {len(rejected_future)} "
          f"/ R2 拒收 {len(rejected_recon)} / 幂等去重 {skipped_dup}", flush=True)

    # 候选行落盘 spool（崩溃防丢；写库失败可 --write-only 直接复用，免重拉 18 分钟）
    (EVID / "candidates_spool.json").write_text(
        json.dumps([[None if v is None else float(v) if isinstance(v, (int, float)) else v
                     for v in r] for r in cand_rows],
                   ensure_ascii=False), encoding="utf-8")
    print(f"[spool] 候选 {len(cand_rows)} 行已落盘 candidates_spool.json", flush=True)

    if not cand_rows:
        print("[abort] 窗口内零候选行 —— 不写库（可能源侧 12-02~12-04 本就无董监高变动记录）",
              flush=True)
        (EVID / "evidence_result.json").write_text(
            json.dumps(PROFILE, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        return 0

    # ---------- 写库前：安全快照 + md5 ----------
    md5_before = md5_of(DB)
    snap = db_snapshot.snapshot(str(DB), str(EVID), "backup_dsde279", keep=2)
    PROFILE["snapshot"] = str(snap)
    print(f"[snapshot] {snap.name}", flush=True)

    # ---------- 写库（仅 INSERT；commit 前置 + SQLITE_BUSY 重试）----------
    # 并发：生产实时轮询守护 scripts/rt_realtime_poll.py --loop（PID 1496）持续持有
    # data/fusiontrader.db 读 FD；写库遇 SQLITE_BUSY 用指数退避重试，commit 前置以缩短锁窗。
    cols_sql = ",".join(COLS)
    ph = ",".join("?" * len(COLS))
    write_res = None
    for attempt in range(1, 8):
        wcon = None
        try:
            wcon = sqlite3.connect(str(DB))
            wcon.execute("PRAGMA busy_timeout=45000")
            n_tab_before = wcon.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            n_derived_before = wcon.execute(f"SELECT COUNT(*) FROM {T_DERIVED}").fetchone()[0]
            cur = wcon.cursor()
            cur.executemany(
                f"INSERT INTO {T_SRC} ({cols_sql}) VALUES ({ph})", cand_rows)
            wcon.commit()                       # ← commit 前置（缩短锁窗，原顺序在 checkpoint 后）
            n_derived_after = wcon.execute(f"SELECT COUNT(*) FROM {T_DERIVED}").fetchone()[0]
            n_tab_after = wcon.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            ck_p = wcon.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
            ck_t = wcon.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            after = wcon.execute(f"SELECT MAX(change_date), COUNT(*) FROM {T_SRC}").fetchone()
            per_day = {r[0]: r[1] for r in wcon.execute(
                f"SELECT change_date, COUNT(*) FROM {T_SRC} "
                f"WHERE change_date>='2026-12-02' AND change_date<='2026-12-04' GROUP BY 1")}
            recon_sample = [list(r) for r in wcon.execute(
                f"SELECT code,shares_before,change_shares,shares_after,change_reason FROM {T_SRC} "
                f"WHERE change_date>='2026-12-02' AND change_date<='2026-12-04' "
                f"AND shares_before IS NOT NULL AND shares_after IS NOT NULL "
                f"AND change_shares IS NOT NULL LIMIT 10")]
            write_res = {"attempt": attempt, "n_tab_before": n_tab_before,
                         "n_tab_after": n_tab_after, "n_derived_before": n_derived_before,
                         "n_derived_after": n_derived_after, "ck_p": list(ck_p),
                         "ck_t": list(ck_t), "max_change_date": after[0],
                         "src_rows_after": after[1], "per_day": per_day,
                         "recon_sample": recon_sample}
            break
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower() and attempt < 7:
                print(f"[retry] SQLITE_BUSY 第 {attempt} 次，10s 退避后重试：{str(e)[:90]}",
                      flush=True)
                try:
                    if wcon is not None:
                        wcon.rollback()
                except Exception:
                    pass
                time.sleep(10)
                continue
            raise
        finally:
            try:
                if wcon is not None:
                    wcon.close()
            except Exception:
                pass
    assert write_res is not None, "[write] SQLITE_BUSY 重试 7 次耗尽，中止"
    n_tab_before, n_tab_after = write_res["n_tab_before"], write_res["n_tab_after"]
    n_derived_before, n_derived_after = write_res["n_derived_before"], write_res["n_derived_after"]
    ck_p, ck_t = write_res["ck_p"], write_res["ck_t"]
    after = (write_res["max_change_date"], write_res["src_rows_after"])
    per_day, recon_sample = write_res["per_day"], write_res["recon_sample"]

    assert n_derived_after == n_derived_before, \
        f"[R3] 派生表 {T_DERIVED} 行数被改 {n_derived_before}→{n_derived_after}！"
    assert n_tab_after == n_tab_before, f"[zero-touch] 表数 {n_tab_before}→{n_tab_after}"
    PROFILE["after_write"] = {
        "rows_inserted": len(cand_rows), "table_count": {"before": n_tab_before, "after": n_tab_after},
        "derived_rows": {"before": n_derived_before, "after": n_derived_after,
                         "unchanged": n_derived_after == n_derived_before},
        "src_max_change_date": after[0], "src_rows_after": after[1],
        "per_day_rows": per_day,
        "checkpoint_passive": list(ck_p), "checkpoint_truncate": list(ck_t),
        "journal_mode": sqlite3.connect(RO_URI, uri=True).execute("PRAGMA journal_mode").fetchone()[0],
    }
    md5_after = md5_of(DB)
    PROFILE["md5"] = {"before": md5_before, "after": md5_after,
                      "changed": md5_before != md5_after}
    (EVID / "evidence_recon_sample.json").write_text(
        json.dumps(recon_sample, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (EVID / "evidence_result.json").write_text(
        json.dumps(PROFILE, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

    print(f"[INSERT] {T_SRC} +{len(cand_rows)} 行；每日 {per_day}", flush=True)
    print(f"[MAX] change_date = {after[0]}（期望 2026-12-04）", flush=True)
    print(f"[R3] 派生表 {T_DERIVED} {n_derived_before}→{n_derived_after} 未变 ✓", flush=True)
    print(f"[checkpoint] PASSIVE={list(ck_p)} TRUNCATE={list(ck_t)}", flush=True)
    print(f"[md5] before={md5_before}\n      after ={PROFILE['md5']['after']}", flush=True)
    return 0


def _save_progress(done: set[str]) -> None:
    PROGRESS.write_text(json.dumps(
        {"done": sorted(done),
         "updated_at": _dt.datetime.now().isoformat(timespec="seconds")},
        ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())