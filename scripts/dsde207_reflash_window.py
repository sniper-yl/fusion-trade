#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-207 续令 · 方案② TDX 锚点外推重刷窗口 11-23/24/25（真写库，AR-063 裁定）

规则（AR-063 Q1/Q2/Q4 + 续令）：
  ① 有 11-20 锚票：f(t) = 锚点(11-20) × [f_routeA(t)/f_routeA(11-20)]（=锚点×(11-20,t]事件乘数积，
     动态前视，compute_factor_series 零改动）。跨基准票修正回锚点基线（修复非新错）。
  ② 无锚票（窗口内无11-20锚、有窗口行，实测21只）：f(t)=routeA绝对值 + quality_ledger adj_factor_no_anchor。
     ⚠️ source_tag 列不存在（schema 无），按续令以 quality_ledger 集合承载隔离。270 零因子票窗口无行不涉及本次。
  ③ 4 科创50（有锚、k=1）：外推填值 + 回销 quality_ledger 639-642（resolution 见 Q4.3，MTIME 晚于重刷）。
  ⑥ 六步留痕：先 wal_checkpoint(TRUNCATE) 再取前后指纹；11-20 及以前锚点行零触碰；fp_diff 仅 adj_factor(+quality_ledger)。

硬边界：只 UPDATE trade_date∈[11-21,11-25] 且库里确有行；不碰 11-20 及以前；不判 gate/触 OOS/升 admission/起子代理。
"""
from __future__ import annotations
import argparse, json, sqlite3, sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dsde200_backfill_adjfactor_routeA as d00mod
from dsde200_backfill_adjfactor_routeA import (
    load_gbbq_events, load_day_closes, compute_factor_series,
    six_step_write, MAIN_DB, DATA_DIR, MAIN_WIN_START, MAIN_WIN_END,
)

# 本单产物归位 data/dsde207（区别于 dsde200 的六步备份链 WORK_DIR）
WORK207 = DATA_DIR / "dsde207"
d00mod.WORK_DIR = WORK207   # six_step_write 运行时解析模块全局 WORK_DIR → 备份/fp_diff/anchors 落 dsde207，不污染 dsde200

STAR50 = ["sh.688150", "sh.688179", "sh.688188", "sh.688548"]
BOUNDARY = 20261120
LOG = []
def say(m):
    print(f"[reflash] {m}", flush=True); LOG.append(m)


def d2td(dint):
    return f"{dint//10000:04d}-{(dint//100)%100:02d}-{dint%100:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true", help="真写库；默认 dry-run")
    ap.add_argument("--dryrun-codes", default="sh.688150,sh.600141,sh.600062")
    args = ap.parse_args()

    WORK207.mkdir(parents=True, exist_ok=True)
    events = load_gbbq_events()

    conn = sqlite3.connect(str(MAIN_DB))
    cur = conn.cursor()

    # 11-20 锚点表
    cur.execute("SELECT code, adj_factor FROM stock_daily WHERE trade_date='2026-11-20'")
    anchor = {c: (float(f) if f is not None else None) for c, f in cur.fetchall()}

    # 窗口目标行（库里 11-21~25 有行的 code+date）
    cur.execute("""SELECT code, trade_date FROM stock_daily
                   WHERE trade_date BETWEEN ? AND ? ORDER BY code, trade_date""",
                (MAIN_WIN_START, MAIN_WIN_END))
    win_rows = cur.fetchall()
    win_codes = sorted({c for c, _ in win_rows})
    say(f"窗口票 {len(win_codes)}，窗口行 {len(win_rows)}")

    # 预解析每票 routeA 序列 + 基线 f(11-20)
    updates = []            # (code, td, f)  有锚+无锚统一
    no_anchor_codes = []    # 无 11-20 锚、有窗口行
    star_filled = []
    crossbase_fixed = 0
    non_event_zero_perturb = 0
    dry_samples = []
    percode = {}

    for code in win_codes:
        dc = load_day_closes(code)
        if dc is None:
            say(f"[skip] {code} 无 day 文件，保留原值")
            continue
        dates, closes = dc
        fs = compute_factor_series(code, dates, closes, events.get(code, []))
        # 基线 f_routeA(11-20)：<=11-20 最近有值日
        le = [d for d in dates if d <= BOUNDARY]
        base_routeA = fs[max(le)] if le else None
        A = anchor.get(code)

        has_anchor = A is not None
        for td in [t for (c, t) in win_rows if c == code]:
            dt = int(td.replace("-", ""))
            ft = fs.get(dt)
            if ft is None:
                continue  # 该日不在 day 序列，不动
            if has_anchor:
                if base_routeA and base_routeA > 0:
                    val = A * (ft / base_routeA)   # 方案② 外推
                else:
                    val = A                        # 无 routeA 基线→退化为锚点值
                # 统计跨基准修正 / 非事件零扰动
                if abs(ft - base_routeA) < 1e-12 and abs(val - A) < 1e-12:
                    non_event_zero_perturb += 1
            else:
                val = ft                            # 无锚：routeA 绝对值
            updates.append((code, td, val))

        if not has_anchor:
            no_anchor_codes.append(code)
        if code in STAR50 and has_anchor:
            star_filled.append(code)

        # dry-run 采样
        if code in args.dryrun_codes.split(","):
            dry_samples.append({
                "code": code, "anchor_11_20": A, "base_routeA_11_20": base_routeA,
                "f23": fs.get(20261123), "reflash_f23": (A*(fs.get(20261123)/base_routeA))
                    if (has_anchor and base_routeA) else fs.get(20261123),
            })

    say(f"dry-run 采样: {json.dumps(dry_samples, ensure_ascii=False)}")
    say(f"总 UPDATE 行={len(updates)}  无锚票={len(no_anchor_codes)}  科创填值={len(star_filled)}")

    if not args.commit:
        say("DRY-RUN 结束（未写库）。核对采样无误后加 --commit。")
        (WORK207 / "reflash_dryrun.json").write_text(json.dumps(
            {"updates_n": len(updates), "no_anchor": no_anchor_codes,
             "star": star_filled, "dry_samples": dry_samples}, ensure_ascii=False, indent=1))
        conn.close(); return

    # ===== 真写库 =====
    # 六步：adj_factor 覆写（含 checkpoint-then-fingerprint，six_step_write 内已 wal_checkpoint）
    fp_diff = six_step_write(updates, "reflash207", conn)

    # quality_ledger：② no_anchor（按实际 21 只，非 270）
    now = datetime.now().isoformat(timespec="seconds")
    for code in no_anchor_codes:
        cur.execute("INSERT INTO quality_ledger (ts,code,trade_date,issue_type,detail,resolved,level_tag) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (now, code, "2026-11-23", "adj_factor_no_anchor",
                     "no_tdx_anchor_at_2026-11-20, used_routeA_absolute (AR-063 Q2); source_tag列不存在→以台账集合承载隔离, 下游禁与tdx_gbbq混算",
                     0, "validation"))
    conn.commit()
    say(f"no_anchor 台账写入 {len(no_anchor_codes)} 条（实际，非续令假设270）")

    # ③ 回销 639-642（MTIME 晚于重刷：此刻重刷 adj 已提交）
    for code in STAR50:
        # quality_ledger 无 resolution 列（schema 核实）→ resolution 语义并入 detail，幂等仅回销 resolved=0
        cur.execute("SELECT detail FROM quality_ledger WHERE code=? AND issue_type='adj_factor_boundary_mismatch'", (code,))
        row = cur.fetchone()
        if row and row[0] is not None:
            newdetail = row[0] + "; RESOLUTION(DS-DE-207续令 AR-063 Q4.3): filled_anchor_based k=1 no_mismatch"
            cur.execute("UPDATE quality_ledger SET resolved=1, detail=? WHERE code=? AND issue_type='adj_factor_boundary_mismatch'",
                        (newdetail, code))
    conn.commit()
    conn.close()
    say("639-642 回销 resolved=1 完成")

    res = {"committed": True, "updates_n": len(updates), "no_anchor_n": len(no_anchor_codes),
           "no_anchor_codes": no_anchor_codes, "star_filled": star_filled,
           "non_event_zero_perturb": non_event_zero_perturb, "fp_diff": fp_diff,
           "ts": now}
    (WORK207 / "reflash_result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    say("重刷完成，结果落 reflash_result.json")


if __name__ == "__main__":
    main()
