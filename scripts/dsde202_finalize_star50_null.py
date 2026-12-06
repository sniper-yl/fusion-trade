#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-202 · 复权回补收尾：科创50 4 只边界异常按 AR-062 选项③ 落地 · 数据工程

裁定依据：架构判定-DS-AR-062 §二选项③ + §四处置指令
  - 4 只科创50（sh.688150/688179/688188/688548）adj_factor 在回补区间留 NULL
  - quality_ledger 写入 4 条 issue_type='adj_factor_boundary_mismatch'
  - 不改路线A 公式、不用 routeA 回溯值覆盖 TDX 锚点、不补科创50 特殊规则

硬边界：
  - 仅置 NULL 这 4 只的回补区间行（11-21~11-25，实为 11-23/24/25 有行）
  - 不碰 TDX 原有锚点行（11-20 及以前）——边界日 11-20 值保持不动
  - 只写 stock_daily.adj_factor（置 NULL）+ quality_ledger（挂账），不碰其他表/列
  - 不判 gate、不触 OOS、不升 admission、不起子代理

【R7 勘误注记 · 2026-11-26 · DS-DE-205 附带】
  缺陷：本脚本六步-4 的 sha_after 在 conn.close()/WAL checkpoint 之前读取主库文件，
        此时 12 条置 NULL + 4 条台账仍在 WAL 未合并 → 读到写前状态，fp_diff json 的
        before==after 短暂失真（误值 adfb4ec4…）。数据写入本身正确（行级已验证 12 NULL
        + 4 台账），仅指纹取值时点错。
  勘误：① 交付报告 fp_diff 一节已如实标注，权威留痕改用行级逻辑指纹
        {null_cells:12, anchor11_20_preserved:4, ledger_rows:4}。
        ② 后续写库脚本（含 dsde200/dsde202 系）取 sha 指纹前必须先执行
           wal_checkpoint(TRUNCATE) 把 WAL 合并进主库再 hashlib，确保 before/after
           反映真实落盘状态。此为 DS-DE-205 附带整改项，本脚本不再重跑（4 只已按
           AR-062 选项③ 落定为 NULL，重跑会重复写）。
  本注记只增不改，原执行逻辑与结果不作废（R7）。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
import db_snapshot  # DS-DE-277：写库前快照统一助手

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
MAIN_DB = DATA_DIR / "fusiontrader.db"
WORK_DIR = DATA_DIR / "dsde200"
WORK_DIR.mkdir(parents=True, exist_ok=True)

# AR-062 §一证据链 + 本次实测（boundary=11-20 TDX 锚点 vs routeA 回溯值）
CASES = [
    {"code": "sh.688150", "tdx_anchor": 1.041628326, "routeA": 1.0337401902312404},
    {"code": "sh.688179", "tdx_anchor": 3.504375885, "routeA": 3.485959495129922},
    {"code": "sh.688188", "tdx_anchor": 4.113029371, "routeA": 4.087831654361282},
    {"code": "sh.688548", "tdx_anchor": 1.024890330, "routeA": 1.0214266626732769},
]
BOUNDARY = "2026-11-20"
WIN_START, WIN_END = "2026-11-21", "2026-11-25"
ISSUE_TYPE = "adj_factor_boundary_mismatch"

def log(msg):
    print(f"[finalize] {msg}", flush=True)


def six_step(phase: str, mutations: list[tuple], ledger_rows: list[tuple]):
    """六步写库留痕：备份→副本验证→主库→前后指纹→fp_diff→新锚点。
    mutations: [(code, trade_date)] 置 NULL 的行
    ledger_rows: [(ts, code, trade_date, issue_type, detail, resolved, level_tag)]"""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    # 1 备份
    bak = WORK_DIR / f"fusiontrader_backup_finalize_{ts}.db"
    log(f"[六步-1 备份] {bak.name}")
    bak = db_snapshot.snapshot(MAIN_DB, WORK_DIR, "fusiontrader_backup_finalize", keep=2)
    sha_before = hashlib.sha256(MAIN_DB.read_bytes()).hexdigest()

    # 2 副本验证（置 NULL + 插台账）
    log(f"[六步-2 副本验证] {len(mutations)} 置NULL + {len(ledger_rows)} 台账")
    v = sqlite3.connect(str(bak))
    vc = v.cursor()
    for code, td in mutations:
        vc.execute("UPDATE stock_daily SET adj_factor=NULL WHERE code=? AND trade_date=?", (code, td))
    for row in ledger_rows:
        vc.execute("INSERT INTO quality_ledger (ts,code,trade_date,issue_type,detail,resolved,level_tag) "
                   "VALUES (?,?,?,?,?,?,?)", row)
    v.commit()
    # 副本核验
    vc.execute("SELECT COUNT(*) FROM stock_daily WHERE code=? AND trade_date BETWEEN ? AND ? AND adj_factor IS NOT NULL",
               (CASES[0]["code"], WIN_START, WIN_END))
    assert vc.fetchone()[0] == 0, "副本验证失败：仍有非空"
    vc.execute("SELECT COUNT(*) FROM quality_ledger WHERE issue_type=?", (ISSUE_TYPE,))
    assert vc.fetchone()[0] == len(ledger_rows), "副本验证失败：台账条数不符"
    v.close()
    log("[六步-2] 副本验证通过")

    # 3 主库写入
    log("[六步-3 主库写入]")
    conn = sqlite3.connect(str(MAIN_DB))
    c = conn.cursor()
    for code, td in mutations:
        c.execute("UPDATE stock_daily SET adj_factor=NULL WHERE code=? AND trade_date=?", (code, td))
    for row in ledger_rows:
        c.execute("INSERT INTO quality_ledger (ts,code,trade_date,issue_type,detail,resolved,level_tag) "
                  "VALUES (?,?,?,?,?,?,?)", row)
    conn.commit()
    log("[六步-3] 主库写入完成")

    # 4 前后指纹
    sha_after = hashlib.sha256(MAIN_DB.read_bytes()).hexdigest()

    # 5 fp_diff（仅 stock_daily.adj_factor 置 NULL + quality_ledger 挂账）
    fp_diff = {
        "before": sha_before, "after": sha_after,
        "scope": "stock_daily.adj_factor (4只×回补区间置NULL) + quality_ledger (4条挂账)",
        "phase": phase, "null_rows": len(mutations), "ledger_rows": len(ledger_rows),
    }
    (WORK_DIR / f"fp_diff_finalize_{ts}.json").write_text(json.dumps(fp_diff, ensure_ascii=False, indent=1))
    log(f"[六步-4/5 指纹] after={sha_after[:16]}…")

    # 6 新锚点
    anchor = {"ts": datetime.now().isoformat(timespec="seconds"), "phase": phase,
              "null_rows": len(mutations), "ledger_rows": len(ledger_rows), "sha_after": sha_after}
    with open(WORK_DIR / "anchors.jsonl", "a") as f:
        f.write(json.dumps(anchor, ensure_ascii=False) + "\n")
    log(f"[六步-6 锚点] 写入")

    conn.close()
    return fp_diff, sha_before, sha_after


def main():
    # 采集置 NULL 前的值 + 确认边界日 11-20 不在改动范围
    conn = sqlite3.connect(str(MAIN_DB))
    cur = conn.cursor()
    before_state = {}
    mutations = []
    for cs in CASES:
        code = cs["code"]
        cur.execute("SELECT trade_date, adj_factor FROM stock_daily "
                    "WHERE code=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
                    (code, WIN_START, WIN_END))
        rows = cur.fetchall()
        before_state[code] = rows
        for td, f in rows:
            if f is not None:
                mutations.append((code, td))
        # 边界日 11-20 必须存在且不在 mutations（硬边界：不碰 TDX 锚点）
        cur.execute("SELECT adj_factor FROM stock_daily WHERE code=? AND trade_date=?", (code, BOUNDARY))
        anchor = cur.fetchone()
        assert anchor and anchor[0] is not None, f"{code} 边界日 {BOUNDARY} 锚点缺失，违反 AR-062"
    conn.close()
    log(f"待置 NULL 行数={len(mutations)}（4 只×回补区间有行日）")
    log(f"边界日 {BOUNDARY} TDX 锚点全部保留，不在改动范围")

    # 构造 4 条 quality_ledger
    now_iso = datetime.now().isoformat(timespec="seconds")
    ledger_rows = []
    for cs in CASES:
        rel = abs(cs["routeA"] - cs["tdx_anchor"]) / cs["tdx_anchor"]
        detail = (f"boundary={BOUNDARY}, tdx_anchor={cs['tdx_anchor']:.6f}, "
                  f"routeA_backcalc={cs['routeA']:.6f}, rel_diff={rel:.4%}, market=STAR50; "
                  f"AR-062 选项③ 留NULL+挂账根因, 不改路线A/不覆盖TDX锚点")
        ledger_rows.append((now_iso, cs["code"], BOUNDARY, ISSUE_TYPE, detail, 0, "advice"))

    fp_diff, sha_before, sha_after = six_step("finalize", mutations, ledger_rows)

    # 取回插入的台账 id
    conn = sqlite3.connect(f"file:{MAIN_DB}?mode=ro", uri=True)
    cur = conn.cursor()
    cur.execute("SELECT id, code FROM quality_ledger WHERE issue_type=? ORDER BY id", (ISSUE_TYPE,))
    ids = cur.fetchall()
    conn.close()

    result = {
        "mutations_null": mutations,
        "ledger_ids": ids,
        "before_state": {k: [(td, f) for td, f in v] for k, v in before_state.items()},
        "fp_diff": fp_diff,
    }
    (WORK_DIR / "finalize_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
    log(f"完成。台账 id={ids}")
    log(f"fp_diff before={sha_before[:16]}… after={sha_after[:16]}…")


if __name__ == "__main__":
    main()
