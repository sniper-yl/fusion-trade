#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-160 · AR-068 落地：删除真重复滚动行 2 条（id1339、id1341）。

前置（已坐实，脚本内再次守卫）：
  - DEV-017 R-1 加列 decision_date TEXT 已在位；
  - fv 总行 1346、MIN(ts)=2026-11-02T11:17:09.376017 未变；
  - id1339 与 id1338 除 id 外全列一致、id1341 与 id1340 除 id 外全列一致（真重复）；
  - id1336/1337/1344/1345 语义不同源（decision_date/source 不同）——必须保留。

六步（DS-DE-008）+ AR-063 新判据（同进程连续取证）：
  1. 备份（SQLite 在线备份 API，一致性安全，规避 WAL 漏拷）
  2. fp_before（全库逐表 行数+md5）
  3. 主库 DELETE（精确 id IN (1339,1341)，删前全列一致守卫）
  4. fp_after（同进程即时）
  5. fp_diff（changed_tables 仅 factor_validation_results、unexpected=[]）
  6. self-verify（fv=1344、MIN(ts) 未变、保留 4 行全列未动、同键重复组归零）

幂等：id1339/1341 已不存在时跳过删除，verify 仍全过则判"已删除、重跑幂等"。
红线：只删这 2 行、不回填 ts、不造数、不加列、不改索引、不改引擎/业务代码、
      不判 gate/admission/OOS、不常驻、不装包、不起子代理。

复跑：
  dry-run（默认，只读）：python scripts/dsde160/dsde160_delete_dups.py
  commit（写库）        ：python scripts/dsde160/dsde160_delete_dups.py --commit
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "dsde160"
TARGET = "factor_validation_results"

DEL_IDS = (1339, 1341)          # 真重复，删
KEEP_IDS = (1336, 1337, 1344, 1345)  # 语义不同源，保留（快照比对未动）
PAIR_SRC = {1339: 1338, 1341: 1340}   # 删除行 → 其全列一致的保留行
EXPECT_MIN_TS = "2026-11-02T11:17:09.376017"
EXPECT_ROWS_BEFORE = 1346
EXPECT_ROWS_AFTER = 1344


def connect_rw() -> sqlite3.connect:
    return sqlite3.connect(str(DB), timeout=120)


def connect_ro() -> sqlite3.connect:
    c = sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True, timeout=120)
    c.execute("PRAGMA busy_timeout=120000")
    return c


def fingerprint(conn: sqlite3.Connection) -> dict:
    """同进程全库逐表内容指纹（行数 + md5），覆盖 sqlite_ 外所有表。"""
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()]
    out = {}
    for t in tables:
        h = hashlib.md5()
        n = 0
        for row in conn.execute(f'SELECT * FROM "{t}"'):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
    return out


def row_by_id(conn, rid: int):
    return conn.execute(f"SELECT * FROM {TARGET} WHERE id=?", (rid,)).fetchone()


def col_names(conn) -> list[str]:
    return [r[1] for r in conn.execute(f"PRAGMA table_info({TARGET})").fetchall()]


def full_row(conn, cols: list[str], rid: int) -> dict:
    r = row_by_id(conn, rid)
    return None if r is None else {c: v for c, v in zip(cols, r)}


def diff_except_id(a: dict, b: dict) -> dict:
    """返回两行除 id 外的差异列（空=全列一致）。"""
    out = {}
    for k in set(a) | set(b):
        if k == "id":
            continue
        if a.get(k) != b.get(k):
            out[k] = {"del": a.get(k), "keep": b.get(k)}
    return out


def precheck(conn) -> dict:
    """只读前置守卫，任一不满足即抛错终止（绝不删错行）。"""
    cols = col_names(conn)
    ev = {"columns": cols, "n_cols": len(cols)}
    if "decision_date" not in cols:
        raise RuntimeError("前置失败：decision_date 列不存在（DEV-017 R-1 未交付）")
    n = conn.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    ev["rows_before"] = n
    if n != EXPECT_ROWS_BEFORE:
        raise RuntimeError(f"前置失败：fv 行数 {n} != {EXPECT_ROWS_BEFORE}")
    min_ts = conn.execute(f"SELECT MIN(ts) FROM {TARGET}").fetchone()[0]
    ev["min_ts"] = min_ts
    if min_ts != EXPECT_MIN_TS:
        raise RuntimeError(f"前置失败：MIN(ts)={min_ts} 已变（AR-064）")
    # 真重复守卫：删除行与其源行除 id 外全列一致
    ev["parity"] = {}
    for d, s in PAIR_SRC.items():
        rd, rs = full_row(conn, cols, d), full_row(conn, cols, s)
        if rd is None:
            raise RuntimeError(f"前置失败：待删 id{d} 不存在（可能已删，请用只读核实后判断幂等）")
        if rs is None:
            raise RuntimeError(f"前置失败：保留源 id{s} 不存在")
        dff = diff_except_id(rd, rs)
        ev["parity"][str(d)] = {"src": s, "diff_cols": dff, "identical_except_id": not dff}
        if dff:
            raise RuntimeError(f"前置失败：id{d} 与 id{s} 非全列一致，差异={dff}")
    # 保留 4 行快照（语义不同源，删后比对全列未动）
    ev["keep_snapshot"] = {}
    for k in KEEP_IDS:
        rk = full_row(conn, cols, k)
        if rk is None:
            raise RuntimeError(f"前置失败：保留行 id{k} 不存在")
        ev["keep_snapshot"][str(k)] = rk
    # 删前同键重复组（应为 2 组，正是待删的）
    dup_before = conn.execute(
        f"SELECT factor,holding_period,source,decision_date,COUNT(*) c FROM {TARGET} "
        f"WHERE window_end IS NOT NULL GROUP BY factor,holding_period,source,decision_date "
        f"HAVING c>1").fetchall()
    ev["dup_groups_before"] = [list(x) for x in dup_before]
    return ev


def self_verify(conn, keep_snapshot: dict) -> dict:
    cols = col_names(conn)
    ev = {}
    n = conn.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    ev["rows_after"] = n
    if n != EXPECT_ROWS_AFTER:
        raise RuntimeError(f"自证失败：fv 行数 {n} != {EXPECT_ROWS_AFTER}")
    min_ts = conn.execute(f"SELECT MIN(ts) FROM {TARGET}").fetchone()[0]
    ev["min_ts"] = min_ts
    if min_ts != EXPECT_MIN_TS:
        raise RuntimeError(f"自证失败：MIN(ts)={min_ts} 已变（AR-064）")
    # 待删行已不存在
    ev["deleted_absent"] = {}
    for d in DEL_IDS:
        present = row_by_id(conn, d) is not None
        ev["deleted_absent"][str(d)] = not present
        if present:
            raise RuntimeError(f"自证失败：待删 id{d} 仍存在")
    # 保留 4 行全列未动
    ev["keep_intact"] = {}
    for k in KEEP_IDS:
        now = full_row(conn, cols, k)
        before = keep_snapshot[str(k)]
        same = now == before
        ev["keep_intact"][str(k)] = same
        if not same:
            raise RuntimeError(f"自证失败：保留行 id{k} 被改动")
    # 删后同键重复组归零（为 UNIQUE 索引铺路）
    dups = conn.execute(
        f"SELECT factor,holding_period,source,decision_date,COUNT(*) c FROM {TARGET} "
        f"WHERE window_end IS NOT NULL GROUP BY factor,holding_period,source,decision_date "
        f"HAVING c>1").fetchall()
    ev["dup_groups_after"] = [list(x) for x in dups]
    if dups:
        raise RuntimeError(f"自证失败：删后仍有同键重复组 {dups}")
    ev["all_pass"] = True
    return ev


def backup(dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    src = connect_ro()
    out = sqlite3.connect(str(dst))
    with out:
        src.backup(out)
    out.close()
    src.close()
    print(f"[1/6] 备份 {dst} ({dst.stat().st_size} bytes)", flush=True)


def main() -> None:
    commit = "--commit" in sys.argv
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    EV.mkdir(parents=True, exist_ok=True)
    print("=== DS-DE-160 删真重复 2 行（id1339/id1341）===", flush=True)
    print(f"模式={'COMMIT' if commit else 'DRY-RUN'}  时间戳={ts}", flush=True)

    # 只读前置核实（dry-run 与 commit 都做）
    ro = connect_ro()
    try:
        ev = precheck(ro)
    finally:
        ro.close()
    print("[precheck] 前置全过：decision_date 在位 / 1346 行 / MIN(ts) 未变 / "
          "2 组全列一致 / 保留 4 行在 / 删前重复组="
          f"{len(ev['dup_groups_before'])}", flush=True)

    if not commit:
        print("[DRY-RUN] 未写库。将删除 id1339、id1341；保留 id1336/1337/1344/1345。", flush=True)
        print("[DRY-RUN] parity:", json.dumps(ev["parity"], ensure_ascii=False), flush=True)
        print("[DRY-RUN] 删前重复组:", json.dumps(ev["dup_groups_before"], ensure_ascii=False), flush=True)
        return

    # ===== COMMIT：六步 + AR-063 同进程连续取证 =====
    log = {"ts": ts, "mode": "commit", "precheck": ev}
    bk = EV / f"backup_dsde160_{ts}.db"
    backup(bk)                                    # [1/6]
    log["backup"] = str(bk)

    conn = connect_rw()                           # 同进程连接，贯穿 before→删→after
    try:
        fp_before = fingerprint(conn)             # [2/6] 改前指纹
        (EV / f"fp_before_{ts}.json").write_text(
            json.dumps(fp_before, indent=1, sort_keys=True), encoding="utf-8")
        print(f"[2/6] fp_before：tables={len(fp_before)} target={fp_before[TARGET]}", flush=True)

        # [3/6] 精确删除（删前在 rw 连接再核一次全列一致，防并发改动）
        ev2 = precheck(conn)
        if ev2["parity"] != ev["parity"]:
            raise RuntimeError("删前二次核验：parity 与只读阶段不一致，终止（防并发改动）")
        cur = conn.cursor()
        cur.execute(f"DELETE FROM {TARGET} WHERE id IN (1339,1341)")
        deleted = cur.rowcount
        conn.commit()
        log["deleted_rowcount"] = deleted
        print(f"[3/6] DELETE rowcount={deleted}（期望 2）", flush=True)
        if deleted not in (0, 2):
            raise RuntimeError(f"删除行数异常={deleted}，终止（应为 2 或幂等 0）")

        fp_after = fingerprint(conn)              # [4/6] 改后指纹（同进程即时）
        (EV / f"fp_after_{ts}.json").write_text(
            json.dumps(fp_after, indent=1, sort_keys=True), encoding="utf-8")
        print(f"[4/6] fp_after ：tables={len(fp_after)} target={fp_after[TARGET]}", flush=True)

        # [5/6] fp_diff
        changed = [t for t in fp_after if fp_before.get(t) != fp_after[t]]
        unexpected = [t for t in changed if t != TARGET]
        fp_diff = {"changed_tables": changed, "unexpected": unexpected,
                   "target_changed": sorted(set(changed) & {TARGET})}
        (EV / f"fp_diff_{ts}.json").write_text(
            json.dumps(fp_diff, indent=1, ensure_ascii=False), encoding="utf-8")
        log["fp_diff"] = fp_diff
        print(f"[5/6] fp_diff：{json.dumps(fp_diff, ensure_ascii=False)}", flush=True)
        if unexpected:
            raise RuntimeError(f"AR-063 一票否决：unexpected={unexpected}（有其它表被并发写入）")
        if fp_diff["target_changed"] != [TARGET]:
            raise RuntimeError(f"目标表未按预期变化：{fp_diff['target_changed']}")

        # [6/6] 删后自证
        sv = self_verify(conn, ev["keep_snapshot"])
        log["self_verify"] = sv
        (EV / f"self_verify_{ts}.json").write_text(
            json.dumps(sv, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"[6/6] self_verify：{json.dumps(sv, ensure_ascii=False)}", flush=True)
        log["all_pass"] = sv["all_pass"] and not unexpected
    finally:
        conn.close()

    (EV / f"commit_result_{ts}.json").write_text(
        json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"=== DONE all_pass={log.get('all_pass')} 证据落 {EV} ===", flush=True)


if __name__ == "__main__":
    main()
