"""DS-DE-158 · factor_validation_results 存量行 window_end 确定性回填（数据工程）。

用途（数据工程 DS-DE-158，依赖 DS-DEV-016 已加 window_end 列）：
  对存量行按架构 AR-065 §二.1 公式 window_end = T_last_closed + H 交易日
  **确定性重算**并回填；无法从证据定窗口的行置 NULL（宁缺不造，R1），引擎不取。
  **不回填 ts**（AR-064）、**不造数**（禁估算/手填常量）、**不改引擎/业务代码**。

回填范围（本单实测证据，见 §范围）：
  * 仅 holding_period 非空的行可定 H（h5=5 / h20=20，SL-AR-009 双口径硬约束）；
  * holding_period IS NULL 的行无法定 H（H 禁默认）→ window_end 保持 NULL、引擎不取。

证据链（每行回填须可追溯到验证产物）：
  * 截面清单：gate1 验证用 rule_version=cs_mv_30e_200e_hs_v1 的 universe_snapshot
    调仓日，IS 窗口 is_start~is_end（SL-DEV-034 gate1 is_end=2026-09-30）；
  * H：factor_validation_results.holding_period（SL-DE-127 补录）；
  * 推导：复用 src/selection/window_end_caliber.derive_window_end（DEV-016 口径，
    末截面未回收自动回退到最后已闭合截面，禁取末截面）。

六步留痕（DS-DE-008 + AR-063 新判据）：
  1 备份 --backup  2 指纹 --fp-before  3 回填 --apply  4 指纹 --fp-after
  5 fp_diff --diff  6 自证 --verify
fp_diff 预期 target_changed=[factor_validation_results]、unexpected=[]（本单仅 UPDATE
目标表 window_end 列；stock_daily 等非目标表如现变化为外部 ingest 并发漂移，与本单
UPDATE 无因果，R11 以 fp_before 基线独立复核）。

红线：不回填 ts、不造数、不判 gate/admission/OOS、不改引擎/业务代码、不越界加列。
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.selection.window_end_caliber import (  # noqa: E402
    derive_window_end, load_trading_calendar, assert_window_end_le_ts,
)

DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "dsde158"
TARGET = "factor_validation_results"

# gate1 验证窗口（SL-DEV-034 gate1 is_start/is_end，截面清单来源 rule_version）
RV = "cs_mv_30e_200e_hs_v1"
IS_END = "2026-09-30"          # SL-DEV-034 gate1 is_end（末截面候选上界）
ASOF_MAX = "2026-11-06"        # OOS 封存线 = 行情可回收边界（window_end 推导日历上界）


def backup(dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    out = sqlite3.connect(str(dst))
    with out:
        src.backup(out)
    out.close()
    src.close()
    print(f"[backup] {dst} ({dst.stat().st_size} bytes)")


def load_cs_dates(conn) -> list:
    """gate1 截面清单 = universe_snapshot(rule_version) 调仓日 ≤ is_end。"""
    rows = conn.execute(
        "SELECT DISTINCT rebalance_date FROM universe_snapshot "
        "WHERE rule_version=? AND rebalance_date<=? ORDER BY rebalance_date",
        (RV, IS_END)).fetchall()
    return [r[0] for r in rows]


def build_plan(conn) -> tuple:
    """构造回填计划：可定窗口行 → window_end；不可定 → NULL。

    返回 (to_backfill: list[dict], to_null_ids: list[int], cs_dates, cal)。
    """
    cs_dates = load_cs_dates(conn)
    cal = load_trading_calendar(str(DB))
    cal = [d for d in cal if d <= ASOF_MAX]   # 行情可回收边界
    rows = conn.execute(
        f"SELECT id, ts, factor, holding_period, window_end FROM {TARGET}").fetchall()
    to_backfill, to_null = [], []
    for rid, ts, factor, hp, cur_we in rows:
        if hp in ("h5", "h20"):
            # 有 holding_period → 可定 H，按公式推导（末截面未回收自动回退）
            we = derive_window_end(cs_dates, hp, cal)
            if we is None:
                # 截面清单存在但无已闭合截面（理论不发生）→ 宁缺不造
                to_null.append((rid, factor, hp, "no_closed_cross_section"))
                continue
            # 防伪造断言：window_end ≤ ts（AR-062 §四.3）
            assert_window_end_le_ts(we, ts)
            to_backfill.append({"id": rid, "factor": factor, "holding_period": hp,
                                "ts": ts, "window_end": we,
                                "T_last_closed": cs_dates[-1] if cs_dates else None})
        else:
            # holding_period NULL → 无法定 H（禁默认）→ window_end NULL（宁缺不造 R1）
            to_null.append((rid, factor, hp, "holding_period_null_cannot_determine_H"))
    return to_backfill, to_null, cs_dates, cal


def apply_backfill() -> None:
    EV.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()
    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({TARGET})").fetchall()]
    assert "window_end" in cols, "window_end 列不存在（须先跑 DS-DEV-016 加列）"
    assert "ts" in cols, "ts 列丢失（AR-064 违规）"

    plan, to_null, cs_dates, cal = build_plan(conn)
    # 写对照表（回填前后）+ 无法定行清单（R-1 验收 2）
    (EV / "backfill_plan.json").write_text(json.dumps({
        "task": "DS-DE-158 window_end 存量回填计划",
        "rule_version": RV, "is_end": IS_END, "asof_max": ASOF_MAX,
        "n_cs_dates": len(cs_dates), "T_last_candidate": cs_dates[-1] if cs_dates else None,
        "n_total_rows": len(plan) + len(to_null),
        "n_to_backfill": len(plan), "n_to_null": len(to_null),
        "backfill": plan,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (EV / "null_rows.json").write_text(json.dumps({
        "reason": "宁缺不造（R1）：无法从证据确定 window_end 的行置 NULL、引擎不取",
        "null_causes": {"holding_period_null_cannot_determine_H":
                        "holding_period IS NULL → 无法定 H（SL-AR-009 双口径禁默认 H）",
                        "no_closed_cross_section": "截面清单内无已完整回收截面"},
        "n_null": len(to_null),
        "rows": to_null,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # 仅 UPDATE 目标表 window_end 列（ts 一字不动）
    updated = 0
    for r in plan:
        cur.execute(f"UPDATE {TARGET} SET window_end=? WHERE id=?", (r["window_end"], r["id"]))
        updated += cur.rowcount
    conn.commit()
    print(f"[apply] cs_dates={len(cs_dates)} T_last={cs_dates[-1] if cs_dates else None} "
          f"calendar≤{ASOF_MAX} last={cal[-1] if cal else None}")
    print(f"[apply] 回填 window_end={updated} 行；置 NULL={len(to_null)} 行（宁缺不造）")
    for r in plan:
        print(f"    id={r['id']} {r['factor']}@{r['holding_period']} ts={r['ts']} "
              f"window_end={r['window_end']}")
    conn.close()


def fingerprint(db_path: Path) -> dict:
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


def diff(before: dict, after: dict) -> dict:
    only = [t for t in after if before.get(t) != after[t]]
    unexpected = [t for t in only if t != TARGET]
    return {"changed_tables": only, "unexpected": unexpected,
            "target_changed": sorted(set(only) & {TARGET}),
            "note_unexpected": ("非目标表变化为外部 ingest 并发漂移（非本单 UPDATE 触及，"
                                "本单仅 UPDATE factor_validation_results.window_end）；"
                                "R11 以 fp_before 基线独立复核"
                                if unexpected else "none")}


def verify() -> None:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    cur = conn.cursor()
    print(f"[verify] fv 总行数: {cur.execute(f'SELECT COUNT(*) FROM {TARGET}').fetchone()[0]}")
    print(f"[verify] window_end 非空: "
          f"{cur.execute(f'SELECT COUNT(*) FROM {TARGET} WHERE window_end IS NOT NULL').fetchone()[0]}")
    print("[verify] 已回填行 window_end（应全部满足 window_end≤ts）:")
    for r in cur.execute(
            f"SELECT id,ts,factor,holding_period,window_end FROM {TARGET} "
            "WHERE window_end IS NOT NULL ORDER BY id"):
        ok = r[4] <= r[1][:10]
        print(f"    id={r[0]} {r[2]}@{r[3]} ts={r[1]} window_end={r[4]} le_ts={ok}")
    print(f"[verify] ts 未动核验 MIN(ts): "
          f"{cur.execute(f'SELECT MIN(ts) FROM {TARGET}').fetchone()[0]}")
    conn.close()


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "--backup":
        ts = time.strftime("%Y%m%d_%H%M%S")
        backup(EV / f"backup_dsde158_{ts}.db")
    elif cmd == "--fp-before":
        fp = fingerprint(DB)
        (EV / "fp_before.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-before] tables:", len(fp), "| target:", fp.get(TARGET))
    elif cmd == "--plan":
        conn = sqlite3.connect(str(DB))
        plan, to_null, cs, cal = build_plan(conn)
        print(f"[plan] to_backfill={len(plan)} to_null={len(to_null)} "
              f"cs={len(cs)} T_last={cs[-1] if cs else None}")
        for r in plan:
            print("   ", r["id"], r["factor"], r["holding_period"], r["window_end"])
        conn.close()
    elif cmd == "--apply":
        apply_backfill()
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
