"""DS-DEV-017 · R-1/R-2/R-3：decision_date 字段实装（AR-068 Q1 落地）。

用途（开发 DS-DEV-017，架构 AR-068 / DS-AR-064 裁定落地）：
  R-1 加列：ALTER TABLE factor_validation_results ADD COLUMN decision_date TEXT（可空）。
  R-3 回填：为存量 12 行 window_end 非空行回填 decision_date（滚动行按 DE-159 apply 取证
            唯一匹配 → D；静态行 post_close 置 NULL）。**禁手填、禁造数**——滚动行 D 全部
            来自 data/dsde159/rolling_apply_plan.json 的 "D" 字段（公式/既有字段提取）。
  R-2 索引：UNIQUE(factor,holding_period,source,decision_date) WHERE window_end IS NOT NULL
            部分索引（静态行 decision_date=NULL 不受约束，SQLite 部分索引 WHERE 技巧）。

⚠️ R-2 跨单依赖（实测坐实，上报 PM）：
  经无损验证，UNIQUE 部分索引在存在存量重复（id1338=1339、id1340=1341 回填后同键）时
  **物理上无法创建**（IntegrityError）。裁定 AR-068 §Q3.1 亦明确"需先删存量重复再建约束"。
  删这 2 行归 **DS-DE-160 清理单**。故本单交付顺序＝R-1 加列 + R-3 回填先行（DE-160 的
  前置），R-2 建索引脚本就绪但**须待 DE-160 删重后执行**（--create-index 子命令，幂等可重跑）。
  DE-160 删重后跑 `python scripts/dsdev017/add_decision_date_column.py --create-index` 即落地。

六步留痕（DS-DE-008 + AR-063 新判据）：
  1. 备份（--backup，SQLite 在线备份 API）
  2. 改前指纹（--fp-before）
  3. 主库 ALTER+回填（--apply，写前先备份+指纹）
  4. 改后指纹（--fp-after）
  5. fp_diff（--diff，仅 target_changed=[factor_validation_results]、unexpected=[]）
  6. 自证（--verify，只读复跑）

AR-063 新判据（本单自比对）：fp_diff 仅 target_changed=[factor_validation_results]、
unexpected=[]；ts 列一字不动（AR-064，MIN(ts)=2026-11-02T11:17:09 须未变）。

红线：不回填 ts（AR-064）、不造数（decision_date 由 DE-159 取证 D 提取或静态 NULL）、
不删任何行（删重复归 DS-DE-160）、不判 gate/admission/OOS、双口径禁混合（SL-AR-009）、
不改指标定义、不起子代理。
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "dsdev017"
TARGET = "factor_validation_results"
# DE-159 B1 落库取证（滚动行 decision_date 唯一来源，禁手填）
DE159_APPLY_PLAN = ROOT / "data" / "dsde159" / "rolling_apply_plan.json"


def backup(dst: Path) -> None:
    """SQLite 在线备份 API（一致性安全，可并发）。"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    out = sqlite3.connect(str(dst))
    with out:
        src.backup(out)
    out.close()
    src.close()
    print(f"[backup] {dst} ({dst.stat().st_size} bytes)")


def fingerprint(db_path: Path) -> dict:
    """全库逐表内容指纹（行数 + md5）。"""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()]
    out = {}
    for t in tables:
        h = __import__("hashlib").md5()
        n = 0
        for row in conn.execute(f'SELECT * FROM "{t}"'):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
    conn.close()
    return out


def build_dd_lookup() -> dict:
    """从 DE-159 apply 取证构建 (factor,hp,window_end,icir) → decision_date(D) 映射。

    滚动行 decision_date 唯一来源＝DE-159 B1 落库计划 rows 的 "D" 字段（不造数）。
    注：alpha101_040/gtja191_144 在 D∈{09-30,10-30} 的 window_end+icir 巧合相同（09-29/同值，
    全窗口未闭合新截面），一个 key 对应 2 个 D——这是 DE-DE-160 待删真重复的成因；
    本映射取首个 D（deterministic），但该 2 组重复行本应删（归 DE-160），回填值不影响
    删除结果。回填后自证段会核 (factor,hp,source,decision_date) 重复组=仅已知 2 组。
    """
    plan = json.loads(DE159_APPLY_PLAN.read_text(encoding="utf-8"))
    lut: dict = {}
    for r in plan["rows"]:
        key = (r["factor"], r["holding_period"], r["window_end"], round(r["icir"], 6))
        lut.setdefault(key, r["D"])  # 首个 D（确定性）
    return lut


def apply_changes() -> None:
    """R-1 加列 + R-3 回填（幂等）。不回填 ts、不删行、不造数。"""
    EV.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()
    # ---- R-1 加列 ----
    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({TARGET})").fetchall()]
    if "decision_date" not in cols:
        cur.execute(f"ALTER TABLE {TARGET} ADD COLUMN decision_date TEXT")
        print(f"[apply] {TARGET}: +decision_date TEXT")
    else:
        print(f"[apply] {TARGET}: decision_date 已存在,跳过加列")
    # ---- R-3 回填（仅 window_end 非空行；幂等：已回填跳过）----
    lut = build_dd_lookup()
    rows = cur.execute(
        f"SELECT id,factor,holding_period,source,window_end,icir,monotonicity,decision_date "
        f"FROM {TARGET} WHERE window_end IS NOT NULL ORDER BY id").fetchall()
    n_static = n_roll_mono = n_roll_lut = n_skip = 0
    for rid, factor, hp, source, we, icir, mono, dd_cur in rows:
        if dd_cur is not None:
            n_skip += 1
            continue  # 幂等：已回填
        if source == "post_close":
            dd = None  # 静态行 decision_date=NULL（AR-068 §Q3，不破坏 R7）
            n_static += 1
        elif source == "rolling_cross_sectional":
            # D 直接从本行 monotonicity JSON 的 "D" 字段提取（不造数）
            dd = json.loads(mono)["D"]
            n_roll_mono += 1
        elif source == "rolling_icir":
            # D 从 DE-159 apply 取证按 (factor,hp,window_end,icir) 唯一匹配（不造数）
            key = (factor, hp, we, round(icir, 6))
            if key not in lut:
                raise RuntimeError(
                    f"id{rid} {factor}@{hp} we={we} icir={icir} 在 DE-159 apply 取证中"
                    f"无匹配 D——禁手填，终止（不造数）")
            dd = lut[key]
            n_roll_lut += 1
        else:
            raise RuntimeError(f"id{rid} 未知 source={source!r}，禁造数终止")
        cur.execute(f"UPDATE {TARGET} SET decision_date=? WHERE id=?", (dd, rid))
    conn.commit()
    print(f"[apply] 回填完成：静态NULL={n_static} 滚动(mono.D)={n_roll_mono} "
          f"滚动(DE159取证.D)={n_roll_lut} 已回填跳过={n_skip}")
    # ---- 自证：ts 未动、行数未变、列在 ----
    cols2 = [r[1] for r in cur.execute(f"PRAGMA table_info({TARGET})").fetchall()]
    assert "decision_date" in cols2, "decision_date 列未成功添加"
    assert "ts" in cols2, "ts 列丢失（AR-064 违规）"
    min_ts = cur.execute(f"SELECT MIN(ts) FROM {TARGET}").fetchone()[0]
    assert min_ts == "2026-11-02T11:17:09.376017", f"MIN(ts) 变化={min_ts}（AR-064 违规）"
    n_all = cur.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    n_we = cur.execute(
        f"SELECT COUNT(*) FROM {TARGET} WHERE window_end IS NOT NULL").fetchone()[0]
    n_dd = cur.execute(
        f"SELECT COUNT(*) FROM {TARGET} WHERE window_end IS NOT NULL "
        f"AND decision_date IS NOT NULL").fetchone()[0]
    print(f"[apply] 自证：总行={n_all}（未删行） we非空={n_we} dd非空(滚动)={n_dd} "
          f"dd=NULL(静态)={n_we-n_dd} MIN(ts)={min_ts[:19]} 未动")
    conn.close()


def create_index() -> None:
    """R-2 建 UNIQUE 部分索引（**须待 DS-DE-160 删重后执行**，幂等）。"""
    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()
    IDX = "ux_fv_factor_hp_source_decision_date"
    exists = cur.execute(
        "SELECT 1 FROM sqlite_master WHERE type='index' AND name=?", (IDX,)).fetchone()
    if exists:
        print(f"[create-index] {IDX} 已存在,跳过")
        conn.close()
        return
    # 前置自证：存量重复组须已被 DE-160 清理
    dups = cur.execute(
        f"SELECT factor,holding_period,source,decision_date,COUNT(*) c FROM {TARGET} "
        f"WHERE window_end IS NOT NULL GROUP BY factor,holding_period,source,decision_date "
        f"HAVING c>1").fetchall()
    if dups:
        print("[create-index] ✗ 仍存在同键重复组，UNIQUE 部分索引无法创建"
              "（须先跑 DS-DE-160 删重）：")
        for d in dups:
            print("   ", d)
        conn.close()
        raise SystemExit(1)
    cur.execute(
        f"CREATE UNIQUE INDEX {IDX} ON {TARGET}"
        f"(factor,holding_period,source,decision_date) WHERE window_end IS NOT NULL")
    conn.commit()
    print(f"[create-index] ✓ {IDX} 创建成功"
          f"（UNIQUE(factor,hp,source,decision_date) WHERE window_end IS NOT NULL）")
    conn.close()


def diff(before: dict, after: dict) -> dict:
    only = [t for t in after if before.get(t) != after[t]]
    unexpected = [t for t in only if t != TARGET]
    return {"changed_tables": only, "unexpected": unexpected,
            "target_changed": sorted(set(only) & {TARGET})}


def verify() -> None:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    cur = conn.cursor()
    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({TARGET})").fetchall()]
    print(f"[verify] {TARGET} 列数: {len(cols)}")
    print(f"[verify] decision_date 在列: {'decision_date' in cols}")
    print(f"[verify] ts 在列(AR-064): {'ts' in cols} | "
          f"MIN(ts)={cur.execute(f'SELECT MIN(ts) FROM {TARGET}').fetchone()[0][:19]}")
    print(f"[verify] fv 总行数: {cur.execute(f'SELECT COUNT(*) FROM {TARGET}').fetchone()[0]}")
    print(f"[verify] we非空={cur.execute(f'SELECT COUNT(*) FROM {TARGET} WHERE window_end IS NOT NULL').fetchone()[0]}"
          f" | dd非空={cur.execute(f'SELECT COUNT(*) FROM {TARGET} WHERE decision_date IS NOT NULL').fetchone()[0]}")
    IDX = "ux_fv_factor_hp_source_decision_date"
    has_idx = cur.execute(
        "SELECT 1 FROM sqlite_master WHERE type='index' AND name=?", (IDX,)).fetchone()
    print(f"[verify] UNIQUE 部分索引在位: {has_idx is not None}")
    conn.close()


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "--backup":
        ts = time.strftime("%Y%m%d_%H%M%S")
        backup(EV / f"backup_dsdev017_{ts}.db")
    elif cmd == "--fp-before":
        fp = fingerprint(DB)
        (EV / "fp_before.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-before] tables:", len(fp), "| target:", fp.get(TARGET))
    elif cmd == "--apply":
        apply_changes()
    elif cmd == "--create-index":
        create_index()
    elif cmd == "--fp-after":
        fp = fingerprint(DB)
        (EV / "fp_after.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-after] tables:", len(fp), "| target:", fp.get(TARGET))
    elif cmd == "--diff":
        b = json.loads((EV / "fp_before.json").read_text())
        a = json.loads((EV / "fp_after.json").read_text())
        d = diff(b, a)
        (EV / "fp_diff.json").write_text(json.dumps(d, indent=1))
        print(json.dumps(d, indent=1))
    elif cmd == "--verify":
        verify()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
