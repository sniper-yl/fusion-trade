"""DS-DE-160 接续收尾 · R-2 建 UNIQUE 部分索引（PM-551 裁定归本会话接续）。

做一件事：真实执行用户指定命令
    <pythoncore-3.14> scripts/dsdev017/add_decision_date_column.py --create-index
建 ux_fv_factor_hp_source_decision_date = UNIQUE(factor,holding_period,source,decision_date)
    WHERE window_end IS NOT NULL（AR-068 §Q1 唯一约束落点）。

建索引属 schema 变更，须走六步 + AR-063 新判据。脚本 --create-index 本身只做 DDL、
取证目录硬编码 data/dsdev017，故本编排脚本负责：
  1 备份（SQLite 在线 API，落 data/dsde160）
  2 改前指纹（import DEV-017 脚本 fingerprint，同口径，落 dsde160）
  3 主库执行 = subprocess 真实跑用户指定 --create-index 命令
  4 改后指纹（同进程紧邻调用 fingerprint）
  5 fp_diff（dev017.diff；unexpected 非空即拒绝放行）
  6 自证（mode=ro）：索引数 0→1 / 定义 / UNIQUE 防重(内存库) / 静态 NULL 不受约束 /
     MIN(ts) 未变 / 总行 1344
  + schema_diff：索引对象 before/after（纯 DDL 不改行数据，fp_diff 预期空变化）

硬边界：只建索引；不加列/不删行/不回填 ts/不造数/不改引擎/不判 gate；生产库改动走六步留痕；
        不装包不常驻不起子代理。UNIQUE 实测用内存库复刻 schema + 真实键值，零写生产库。
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "dsde160"
DEV017 = ROOT / "scripts" / "dsdev017" / "add_decision_date_column.py"
PY = r"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"
TARGET = "factor_validation_results"
IDX = "ux_fv_factor_hp_source_decision_date"
EXP_MIN_TS = "2026-11-02T11:17:09.376017"
EXP_ROWS_BEFORE = 1344

# 载入 DEV-017 脚本模块，复用其 fingerprint/diff（取证口径与前面各写库单一致）
spec = importlib.util.spec_from_file_location("dev017", DEV017)
dev017 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dev017)


def ro() -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    c.execute("PRAGMA query_only=ON")
    return c


def dump(name: str, obj) -> Path:
    EV.mkdir(parents=True, exist_ok=True)
    p = EV / name
    p.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return p


def dup_groups(c: sqlite3.Connection):
    return c.execute(
        f"SELECT factor,holding_period,source,decision_date,COUNT(*) c FROM {TARGET} "
        f"WHERE window_end IS NOT NULL GROUP BY factor,holding_period,source,decision_date "
        f"HAVING c>1").fetchall()


def index_snapshot(c: sqlite3.Connection):
    rows = c.execute(
        "SELECT name,sql FROM sqlite_master WHERE type='index' AND tbl_name=? ORDER BY name",
        (TARGET,)).fetchall()
    return [{"name": r[0], "sql": r[1]} for r in rows]


def unique_test_in_memory() -> dict:
    """内存库复刻 fv 表结构+唯一索引+真实键值，实测防重与 NULL 非约束。零写生产库。"""
    src = ro()
    ddl = src.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (TARGET,)).fetchone()[0]
    idx_ddl = src.execute("SELECT sql FROM sqlite_master WHERE type='index' AND name=?", (IDX,)).fetchone()[0]
    cols = [r[1] for r in src.execute(f"PRAGMA table_info({TARGET})")]
    # 取一条真实滚动行（decision_date 非空）作为同键冲突样本；取一条静态行(NULL)验证不受约束
    roll = src.execute(
        f"SELECT {','.join(cols)} FROM {TARGET} WHERE window_end IS NOT NULL "
        f"AND decision_date IS NOT NULL ORDER BY id LIMIT 1").fetchone()
    static = src.execute(
        f"SELECT {','.join(cols)} FROM {TARGET} WHERE source='post_close' "
        f"AND window_end IS NOT NULL AND decision_date IS NULL ORDER BY id LIMIT 1").fetchone()
    src.close()

    m = sqlite3.connect(":memory:")
    m.execute(ddl)
    m.execute(idx_ddl)
    ph = ",".join("?" * len(cols))
    m.executemany(f"INSERT INTO {TARGET} ({','.join(cols)}) VALUES ({ph})", [roll, static])

    # A. 同键重复 INSERT（复制滚动行的业务四键，仅改 id/ts）→ 期望被 UNIQUE 拒绝
    dup = list(roll)
    dup[cols.index("id")] = 10**9
    dup[cols.index("ts")] = "2099-01-01T00:00:00"
    dup_rejected, dup_err = False, None
    try:
        m.execute(f"INSERT INTO {TARGET} ({','.join(cols)}) VALUES ({ph})", dup)
    except sqlite3.IntegrityError as e:
        dup_rejected, dup_err = True, str(e)

    # B. 静态行 decision_date=NULL 再插一条同 (factor,hp,source) 且 window_end 非空 → 期望允许
    sdup = list(static)
    sdup[cols.index("id")] = 10**9 + 1
    sdup[cols.index("ts")] = "2099-01-01T00:00:01"
    null_allowed, null_err = False, None
    try:
        m.execute(f"INSERT INTO {TARGET} ({','.join(cols)}) VALUES ({ph})", sdup)
        null_allowed = True
    except sqlite3.IntegrityError as e:
        null_err = str(e)
    m.close()
    return {
        "method": "内存库 :memory: 复刻生产 fv 建表SQL+索引SQL+真实行(1滚动/1静态)，零写生产库",
        "sample_roll_key": {k: roll[cols.index(k)] for k in
                            ("factor", "holding_period", "source", "decision_date")},
        "A_same_key_insert_rejected": dup_rejected,
        "A_error": dup_err,
        "B_static_null_insert_allowed": null_allowed,
        "B_error": null_err,
        "pass": dup_rejected and null_allowed,
    }


def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    EV.mkdir(parents=True, exist_ok=True)
    log_lines = []

    def log(s: str):
        print(s)
        log_lines.append(s)

    # ---- 前置只读核实 ----
    c = ro()
    cols = [r[1] for r in c.execute(f"PRAGMA table_info({TARGET})")]
    pre = {
        "n_cols": len(cols),
        "decision_date_in_cols": "decision_date" in cols,
        "rows": c.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0],
        "min_ts": c.execute(f"SELECT MIN(ts) FROM {TARGET}").fetchone()[0],
        "dup_groups": [list(x) for x in dup_groups(c)],
        "indexes_before": index_snapshot(c),
    }
    pre["target_idx_exists"] = any(x["name"] == IDX for x in pre["indexes_before"])
    c.close()
    dump(f"precheck_createindex_{ts}.json", pre)
    log("[precheck] " + json.dumps({
        "n_cols": pre["n_cols"], "rows": pre["rows"], "min_ts": pre["min_ts"],
        "dup_groups": len(pre["dup_groups"]), "target_idx_exists": pre["target_idx_exists"]},
        ensure_ascii=False))

    assert pre["decision_date_in_cols"], "decision_date 列缺失"
    assert pre["rows"] == EXP_ROWS_BEFORE, f"fv 行数 {pre['rows']} != {EXP_ROWS_BEFORE}"
    assert pre["min_ts"] == EXP_MIN_TS, f"MIN(ts) {pre['min_ts']} != {EXP_MIN_TS}"
    assert pre["dup_groups"] == [], f"同键重复组未归零：{pre['dup_groups']}"
    if pre["target_idx_exists"]:
        log("[precheck] 目标索引已存在——幂等：跳过建索引，仅补取证与自证")

    # ---- 六步 1：备份（在线 API）----
    backup_path = EV / f"backup_dsde160_createindex_{ts}.db"
    dev017.backup(backup_path)
    log(f"[1-backup] {backup_path} ({backup_path.stat().st_size} bytes)")

    # ---- 六步 2：改前指纹（同进程）----
    fp_before = dev017.fingerprint(DB)
    dump(f"fp_before_createindex_{ts}.json", fp_before)
    log(f"[2-fp-before] tables={len(fp_before)} fv={fp_before.get(TARGET)}")

    # ---- 六步 3：主库执行 = 真实跑用户指定 --create-index 命令 ----
    if not pre["target_idx_exists"]:
        cmd = [PY, str(DEV017), "--create-index"]
        log("[3-apply] CMD: " + " ".join(cmd))
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        log("[3-apply] rc=" + str(r.returncode))
        log("[3-apply] stdout: " + (r.stdout or "").strip())
        if r.stderr and r.stderr.strip():
            log("[3-apply] stderr: " + r.stderr.strip())
        assert r.returncode == 0, "用户指定 --create-index 命令执行失败"
    else:
        log("[3-apply] 幂等跳过（索引已存在），未重复执行 DDL")

    # ---- 六步 4：改后指纹（同进程紧邻）----
    fp_after = dev017.fingerprint(DB)
    dump(f"fp_after_createindex_{ts}.json", fp_after)
    log(f"[4-fp-after] tables={len(fp_after)} fv={fp_after.get(TARGET)}")

    # ---- 六步 5：fp_diff（AR-063）+ schema_diff（本次真实变更对象）----
    d = dev017.diff(fp_before, fp_after)
    dump(f"fp_diff_createindex_{ts}.json", d)
    log("[5-fp_diff] " + json.dumps(d, ensure_ascii=False))
    assert d["unexpected"] == [], f"AR-063 硬门失败：unexpected={d['unexpected']}"

    c = ro()
    idx_after_snapshot = index_snapshot(c)
    c.close()
    schema_diff = {
        "indexes_before": pre["indexes_before"],
        "indexes_after": idx_after_snapshot,
        "added_indexes": [i for i in idx_after_snapshot
                          if i["name"] not in {x["name"] for x in pre["indexes_before"]}],
        "removed_indexes": [i for i in pre["indexes_before"]
                            if i["name"] not in {x["name"] for x in idx_after_snapshot}],
        "note": "纯 DDL：新增 1 个索引对象；表行数据零变化（fp_diff changed_tables 预期为空）",
    }
    dump(f"schema_diff_createindex_{ts}.json", schema_diff)
    log("[5-schema_diff] added=" + json.dumps([i["name"] for i in schema_diff["added_indexes"]]))

    # ---- 六步 6：自证（mode=ro）----
    c = ro()
    idx_def = c.execute(
        "SELECT name,sql FROM sqlite_master WHERE type='index' AND name=?", (IDX,)).fetchone()
    idx_cols = [r[2] for r in c.execute(f"PRAGMA index_info({IDX})")]
    n_idx = c.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name=?", (IDX,)).fetchone()[0]
    rows_after = c.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    min_ts_after = c.execute(f"SELECT MIN(ts) FROM {TARGET}").fetchone()[0]
    static_null = c.execute(
        f"SELECT COUNT(*) FROM {TARGET} WHERE source='post_close' AND window_end IS NOT NULL "
        f"AND decision_date IS NULL").fetchone()[0]
    c.close()

    uq = unique_test_in_memory()
    verify = {
        "V1_index_count_0_to_1": {
            "before": 0 if not pre["target_idx_exists"] else 1,
            "after": n_idx, "pass": n_idx == 1},
        "V2_index_name": {"actual": idx_def[0] if idx_def else None,
                          "expected": IDX, "pass": idx_def is not None and idx_def[0] == IDX},
        "V3_index_sql": idx_def[1] if idx_def else None,
        "V4_index_columns": {"actual": idx_cols,
                             "expected": ["factor", "holding_period", "source", "decision_date"],
                             "pass": idx_cols == ["factor", "holding_period", "source", "decision_date"]},
        "V5_unique_enforced": uq,
        "V6_static_null_not_constrained": {"post_close_null_rows": static_null,
                                           "in_memory_insert_allowed": uq["B_static_null_insert_allowed"],
                                           "pass": static_null >= 1 and uq["B_static_null_insert_allowed"]},
        "V7_min_ts_unchanged": {"actual": min_ts_after, "expected": EXP_MIN_TS,
                                "pass": min_ts_after == EXP_MIN_TS},
        "V8_rows_unchanged": {"actual": rows_after, "expected": EXP_ROWS_BEFORE,
                              "pass": rows_after == EXP_ROWS_BEFORE},
        "V9_ar063_unexpected_empty": {"unexpected": d["unexpected"], "pass": d["unexpected"] == []},
    }
    checks = {
        "V1": verify["V1_index_count_0_to_1"]["pass"],
        "V2": verify["V2_index_name"]["pass"],
        "V4": verify["V4_index_columns"]["pass"],
        "V5": verify["V5_unique_enforced"]["pass"],
        "V6": verify["V6_static_null_not_constrained"]["pass"],
        "V7": verify["V7_min_ts_unchanged"]["pass"],
        "V8": verify["V8_rows_unchanged"]["pass"],
        "V9": verify["V9_ar063_unexpected_empty"]["pass"],
    }
    verify["all_pass"] = all(checks.values())
    dump(f"self_verify_createindex_{ts}.json", verify)
    log("[6-verify] checks=" + json.dumps(checks, ensure_ascii=False))
    log(f"[6-verify] ALL_PASS={verify['all_pass']}")

    # 命令输出留痕
    (EV / f"createindex_cmd_{ts}.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    print("FINAL_TS=" + ts)
    if not verify["all_pass"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
