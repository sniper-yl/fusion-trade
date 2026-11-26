#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-210 · C 阶段前置核查与基线核验（纯只读，不写库）。

结论用途：验证派单 §零「管道可复用」前提是否成立，并固定 D 候选清单与
window_end 公式核验。**不执行截断重算、不写 factor_validation_results。**

输入：
  * 管道显式依赖：data/sl-dev029/factor_cube.dat / fwd5_cache.npz / data/sldev034/fwd20_cache.npz
  * 参考值（非本次重算）：data/dsde159/rolling_plan.json（2026-11-24 同管道 --plan 产物）
  * 基线：factor_validation_results（post_close / rolling_icir / rolling_cross_sectional）

产物：data/dsde210/precheck_and_baseline.json
"""
from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "fusiontrader.db"
PLAN = ROOT / "data" / "dsde159" / "rolling_plan.json"
META = ROOT / "data" / "sl-dev029" / "factor_cube_meta.json"
OUT = ROOT / "data" / "dsde210" / "precheck_and_baseline.json"

CUBE = ROOT / "data" / "sl-dev029" / "factor_cube.dat"
FWD5 = ROOT / "data" / "sl-dev029" / "fwd5_cache.npz"
FWD20 = ROOT / "data" / "sldev034" / "fwd20_cache.npz"

FACTORS = [("alpha101_040", "h20"), ("gtja191_144", "h20"), ("gtja191_171", "h5")]
H = {"h5": 5, "h20": 20}
D_CANDIDATES = ["2026-07-31", "2026-08-31", "2026-09-30", "2026-10-30"]


def check_inputs():
    inputs = {}
    for name, path, shape in (
        ("factor_cube.dat", CUBE, [454, 200, 4603]),
        ("fwd5_cache.npz", FWD5, [200, 4603]),
        ("fwd20_cache.npz", FWD20, [200, 4603]),
    ):
        inputs[name] = {
            "path": str(path.relative_to(ROOT)),
            "exists": path.exists(),
            "expected_shape": shape,
            "related_meta_exists": META.exists() if name == "factor_cube.dat" else None,
        }
    # 全盘复查（只读 find，排除虚拟文件系统）
    try:
        out = subprocess.run(
            ["find", "/home/kelvin", "/tmp", "-xdev", "(", "-name", "factor_cube.dat",
             "-o", "-name", "fwd5_cache.npz", "-o", "-name", "fwd20_cache.npz", ")", "-print"],
            capture_output=True, text=True, timeout=120).stdout.strip()
    except Exception as e:
        out = f"<find failed: {e}>"
    inputs["full_search_hits"] = [ln for ln in out.splitlines() if ln.strip()]
    return inputs


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)
    cal = [r[0] for r in con.execute(
        "SELECT trade_date FROM trade_calendar WHERE is_open=1 ORDER BY trade_date")]
    idx = {d: i for i, d in enumerate(cal)}

    baselines = {}
    for row in con.execute(
            """SELECT factor,holding_period,source,decision_date,window_end,icir,
                      n_samples,cross_section_periods
               FROM factor_validation_results
               WHERE factor IN ('alpha101_040','gtja191_144','gtja191_171')
                 AND source IN ('post_close','rolling_icir','rolling_cross_sectional')
               ORDER BY factor,holding_period,source,decision_date"""):
        baselines.setdefault((row[0], row[1]), []).append({
            "source": row[2], "decision_date": row[3], "window_end": row[4],
            "icir": row[5], "n_samples": row[6], "cross_section_periods": row[7],
        })
    con.close()

    plan = json.loads(PLAN.read_text(encoding="utf-8")) if PLAN.exists() else {"rows": []}
    rows = []
    for D in D_CANDIDATES:
        for factor, hp in FACTORS:
            hit = [r for r in plan["rows"] if r["D"] == D and r["factor"] == factor
                   and r["holding_period"] == hp]
            if not hit:
                rows.append({"D": D, "factor": factor, "holding_period": hp,
                             "plan_row_found": False})
                continue
            r = hit[0]
            tl = r["T_last_closed"]
            h = H[hp]
            we_formula = cal[idx[tl] + h] if tl in idx and idx[tl] + h < len(cal) else None
            bl = baselines.get((factor, hp), [])
            matched = [b for b in bl if b["decision_date"] == D]
            deltas = [{"source": b["source"], "decision_date": b["decision_date"],
                       "baseline_icir": b["icir"],
                       "delta": r["icir"] - b["icir"] if b["icir"] is not None else None}
                      for b in matched]
            static = [b for b in bl if b["source"] == "post_close"]
            rows.append({
                "D": D, "factor": factor, "holding_period": hp, "H": h,
                "plan_row_found": True,
                "T_last_closed": tl, "window_end": r["window_end"],
                "window_end_formula": we_formula,
                "window_end_formula_ok": we_formula == r["window_end"],
                "n_closed_periods": r["n_closed_periods"],
                "icir_reference_from_plan": r["icir"],
                "baseline_rows_for_same_D": matched,
                "delta_vs_same_D_baseline": deltas,
                "static_post_close": static,
                "delta_vs_static": (r["icir"] - static[0]["icir"]) if static else None,
            })

    ev = {
        "task": "DS-DE-210 C 阶段前置核查（只读）",
        "checked_at": datetime.now().isoformat(timespec="seconds"),
        "db_writes": 0,
        "recompute_executed": False,
        "blocker": "pipeline inputs missing: factor_cube.dat / fwd5_cache.npz / fwd20_cache.npz",
        "inputs": check_inputs(),
        "pipeline": "scripts/dsde159/rolling_icir_pipeline.py",
        "pipeline_requires": {
            "cube": "data/sl-dev029/factor_cube.dat",
            "fwd5": "data/sl-dev029/fwd5_cache.npz",
            "fwd20": "data/sldev034/fwd20_cache.npz",
        },
        "builder_script_in_git": False,
        "builder_evidence": "git log --all: 仅 c731ef1/f0ca6e1 提交读 cube 的管道；无构建脚本",
        "reference_plan": {
            "path": str(PLAN.relative_to(ROOT)), "exists": PLAN.exists(),
            "generated_rows": len(plan.get("rows", [])),
            "plan_D_tail": sorted({r["D"] for r in plan.get("rows", [])})[-5:] if plan.get("rows") else [],
            "caveat": "参考值来自 2026-11-24 同管道 --plan 产物，非本次重算；不得据此落库。",
        },
        "D_candidates": D_CANDIDATES,
        "D_candidate_notes": {
            "2026-07-31": "滚动截断可验证（h20 T_last=06-30, we=07-28）",
            "2026-08-31": "滚动截断可验证（h20 T_last=07-31, we=08-28）",
            "2026-09-30": "有 B1 rolling_icir 同 D 基线（3 因子逐位可比）",
            "2026-10-30": "h5 全窗口闭合（n=200）可复现静态 gate1；h20 与 09-30 同窗口",
            "2026-11-13": "不可用：管道 fwd 缓存闭合边界无新增截面，rolling_plan 0 产出",
            "2026-11-20": "不可用：同上；现有 rolling_cross_sectional 3 行为全窗口退化值，非 B3 重算产物",
        },
        "rows": rows,
        "all_formula_ok": all(r.get("window_end_formula_ok") for r in rows if r.get("plan_row_found")),
        "same_D_baseline_all_exact": all(
            all(abs(d["delta"]) < 1e-15 for d in r["delta_vs_same_D_baseline"])
            for r in rows if r.get("plan_row_found") and r["delta_vs_same_D_baseline"]),
        "next_step": "待 PM 另派重建 factor_cube/fwd 缓存（需补 builder，开发/数据构建单）后重跑 C",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] {OUT}")
    print("inputs_missing=", [k for k, v in ev["inputs"].items()
                              if isinstance(v, dict) and not v["exists"]])
    print("formula_all_ok=", ev["all_formula_ok"],
          "same_D_baseline_exact=", ev["same_D_baseline_all_exact"])
    for r in rows:
        if r.get("plan_row_found"):
            ds = [f"{d['source']}:{d['delta']:.2e}" for d in r["delta_vs_same_D_baseline"]] or ["none"]
            print(f"  D={r['D']} {r['factor']}@{r['holding_period']} we={r['window_end']} "
                  f"formula={'OK' if r['window_end_formula_ok'] else 'XX'} "
                  f"icir_ref={r['icir_reference_from_plan']:.10f} delta={ds}")


if __name__ == "__main__":
    main()
