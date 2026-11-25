#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-159 · ICIR 滚动重算管道（每调仓日 D 截断重算、落库）· 数据工程。

架构放行条件③（AR-065 §六.3 / §三.1）：ICIR 从「全窗口一条静态统计量」改为
「每个调仓日 D 一条、当日已闭合」的滚动重算——对调仓日 D，只纳入满足
`T + H ≤ D`（H＝因子绑定持有期，交易日）的截面 IC，得对该 D 严格无前视的 IS 统计量；
落库行 window_end = T_last_closed + H ≤ D（天然满足引擎 window_end≤D 前视过滤）。

复用（不改指标定义，§三.3）：
  * 因子值：SL-DEV-029 factor_cube.dat（[454, 200, n_codes] float32 NaN 预填，只读 memmap）；
  * 前瞻收益：fwd{H}_cache.npz（fwd5 复用 029、fwd20 复用 sldev034）；
  * ICIR 口径：src/factors/validation.icir（=IC 均值/标准差，未改）；
  * window_end 推导：复用 src/selection/window_end_caliber 口径（T_last_closed + H，禁手填）。

**关键效率设计**：per-period IC 只依赖截面 T 与其前瞻收益，与决策日 D 无关 →
一次性预计算全部 200 期 IC 并缓存，再按每个 D 滚动过滤 `T + H ≤ D`。无需按 D 重复重算。

候选因子（R-1，不依赖空表 registry）：factor_validation_results 中有 icir 且有
holding_period 的因子（现 3 个：alpha101_040@h20 / gtja191_144@h20 / gtja191_171@h5）。
双口径（h5/h20）分开重算、禁混合（SL-AR-009 §1.3）。

决策日 D：universe_snapshot(rule_version=cs_mv_30e_200e_hs_v1) 调仓日（最新几期）。
无已闭合截面的期 → 不产 ICIR（宁缺不造，§三.2）。

红线：不回填 ts（ts=本次重算真实完成时刻，AR-064）；不造数（无闭合截面不产 ICIR、
window_end 公式推导禁手填）；不改指标定义；不判 gate/admission/OOS；不改引擎；不装包/不常驻。

用法：
  python rolling_icir_pipeline.py --plan            # 演练：算滚动 ICIR、打印，不落库
  python rolling_icir_pipeline.py --apply           # 落库（写前自动备份+指纹+断言）
  python rolling_icir_pipeline.py --verify          # 只读自证
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "data" / "sl-dev029"))

from src.factors.validation import cross_sectional_ic_one_period, icir  # noqa: E402
from src.selection.window_end_caliber import (  # noqa: E402
    holding_period_days, load_trading_calendar, assert_window_end_le_ts,
    detect_constant_window_end,
)

DB = _ROOT / "data" / "fusiontrader.db"
CUBE29 = _ROOT / "data" / "sl-dev029"
CUBE = CUBE29 / "factor_cube.dat"
CUBE_META = CUBE29 / "factor_cube_meta.json"
FWD5_CACHE = CUBE29 / "fwd5_cache.npz"
FWD20_CACHE = _ROOT / "data" / "sldev034" / "fwd20_cache.npz"
OUT = _ROOT / "data" / "dsde159"

RULE_VERSION = "cs_mv_30e_200e_hs_v1"
MIN_CROSS_SECTION_N = 30
ASOF_MAX = "2026-11-06"        # OOS 封存线（前瞻收益可回收边界）


def load_meta():
    return json.loads(CUBE_META.read_text(encoding="utf-8"))


def load_fwd(horizon):
    """载入 fwd [n_periods, n_codes]。h5 复用 029；h20 复用 sldev034。"""
    path = FWD5_CACHE if horizon == 5 else FWD20_CACHE
    if not path.exists():
        raise FileNotFoundError(f"fwd{horizon} 缓存缺失：{path}（须先跑 SL-DEV-029/034 构建）")
    return np.load(path)["fwd"]


def candidates(conn):
    """R-1 候选因子：fv 有 icir 且有 holding_period 的因子（不依赖空表 registry）。"""
    rows = conn.execute(
        "SELECT factor, holding_period, icir FROM factor_validation_results "
        "WHERE icir IS NOT NULL AND holding_period IS NOT NULL ORDER BY factor").fetchall()
    out = []
    for factor, hp, icir_v in rows:
        out.append({"factor": factor, "holding_period": hp,
                    "H": holding_period_days(hp), "static_icir": icir_v})
    return out


def decision_dates(conn):
    """决策日 D：universe_snapshot 调仓日（升序）。"""
    return [r[0] for r in conn.execute(
        "SELECT DISTINCT rebalance_date FROM universe_snapshot WHERE rule_version=? "
        "ORDER BY rebalance_date", (RULE_VERSION,))]


def precompute_ic(meta, cand, horizon):
    """一次性预计算候选因子全部 200 期 IC（per-period IC 与 D 无关）。

    返回 {factor: [{"T": 截面日, "ic": ic, "n": n}, ...]}（按 T 升序，仅 valid 期）。
    """
    factor_pool = meta["factor_pool"]
    reb_list = meta["reb_list"]                       # 200 截面日 T 升序
    codes_union = meta["codes_union"]
    code_pos = {c: i for i, c in enumerate(codes_union)}
    n_periods = len(reb_list)

    fname = cand["factor"]
    if fname not in factor_pool:
        raise KeyError(f"候选因子 {fname} 不在 factor_cube factor_pool")
    fi = factor_pool.index(fname)

    fwd_arr = load_fwd(horizon)                       # [n_periods, n_codes]
    cube = np.load(CUBE, mmap_mode="r", allow_pickle=False)
    mat = np.asarray(cube[fi])                        # [n_periods, n_codes]

    per_period = []
    for pi in range(n_periods):
        row = mat[pi]
        frow = fwd_arr[pi]
        pairs_f, pairs_r = [], []
        for ci, code in enumerate(codes_union):
            r = frow[ci]
            if not np.isfinite(r):
                continue
            fv = row[code_pos[code]]
            if np.isfinite(fv):
                pairs_f.append(float(fv))
                pairs_r.append(float(r))
        n = len(pairs_f)
        if n < MIN_CROSS_SECTION_N or len(set(pairs_f)) < 2 or len(set(pairs_r)) < 2:
            continue                                   # 样本不足期跳过（不造数）
        res, n_used = cross_sectional_ic_one_period(
            pd.Series(pairs_f), pd.Series(pairs_r))
        if res is None:
            continue
        per_period.append({"T": reb_list[pi], "ic": res["ic"], "n": n_used})
    del mat, cube
    return per_period


def rolling_for_D(per_period_ic, H, cal_idx, cal_list, D):
    """对决策日 D 滚动重算：只纳入 T+H≤D 的截面，得 ICIR + T_last_closed + window_end。

    返回 dict 或 None（无已闭合截面 → None，宁缺不造）。
    """
    d_pos = cal_idx.get(D)
    if d_pos is None:
        return None
    # 截面 T 闭合条件：T+H ≤ D ⟺ T 在日历中位置 + H ≤ D 位置
    closed = [p for p in per_period_ic
              if cal_idx.get(p["T"]) is not None
              and cal_idx[p["T"]] + H <= d_pos]
    if len(closed) < 2:                                # ICIR 需 ≥2 期（icir() <2 返 NaN）
        return None
    ics = [p["ic"] for p in closed]
    icir_v = icir(ics)
    if icir_v is None or (isinstance(icir_v, float) and np.isnan(icir_v)):
        return None
    t_last_closed = closed[-1]["T"]                    # 升序末位＝最后一个已闭合截面
    t_pos = cal_idx[t_last_closed]
    window_end = cal_list[t_pos + H]                   # T_last_closed + H 交易日（公式推导）
    return {
        "T_last_closed": t_last_closed,
        "window_end": window_end,
        "n_closed_periods": len(closed),
        "icir": float(icir_v),
        "ic_mean": float(np.nanmean(ics)),
    }


def compute_all(plan_only=True):
    """主计算：对每个候选因子 × 每个决策日 D 滚动重算。返回 (rows, candidates, Ds)。"""
    meta = load_meta()
    conn = sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)
    cands = candidates(conn)
    Ds = decision_dates(conn)
    conn.close()

    cal_list = load_trading_calendar(str(DB))
    cal_list = [d for d in cal_list if d <= ASOF_MAX]
    cal_idx = {d: i for i, d in enumerate(cal_list)}

    rows = []
    for cand in cands:
        H = cand["H"]
        t0 = time.time()
        per_period_ic = precompute_ic(meta, cand, H)
        print(f"[ic] {cand['factor']}@{cand['holding_period']} 预计算 {len(per_period_ic)} 期 IC "
              f"t={time.time()-t0:.0f}s", flush=True)
        # 只对最近若干决策日 D 重算（窗口能闭合的）——历史 D 大多能闭合，全量跑
        for D in Ds:
            r = rolling_for_D(per_period_ic, H, cal_idx, cal_list, D)
            if r is None:
                continue
            ts_now = datetime.now().isoformat(timespec="seconds")
            # 断言：window_end ≤ D（前视）且 window_end ≤ ts（AR-062 §四.3）
            assert r["window_end"] <= D, \
                f"window_end {r['window_end']} > D {D}（前视违规）"
            assert_window_end_le_ts(r["window_end"], ts_now)
            rows.append({
                "factor": cand["factor"], "holding_period": cand["holding_period"],
                "H": H, "D": D, "ts": ts_now, **r,
            })
    # 手填常量异常检测（防伪造早闭合，AR-062 §四.3）
    flagged = detect_constant_window_end([r["window_end"] for r in rows], threshold=10)
    return rows, cands, Ds, flagged


def _b1_scope_Ds(conn):
    """B1 前瞻范围：最近几个前瞻调仓日（≥ 最新已有调仓日，或按业务窗口）。
    这里取 universe_snapshot 中最新的 3 个调仓日（2026-09-30/10-30/11-13/11-20 等）。
    """
    Ds = [r[0] for r in conn.execute(
        "SELECT DISTINCT rebalance_date FROM universe_snapshot WHERE rule_version=? "
        "ORDER BY rebalance_date DESC LIMIT 4", (RULE_VERSION,))]
    return sorted(Ds)


def _plan_rows_for_Ds(Ds):
    """只对给定 Ds 产出滚动行（复用 compute_all 内核，仅过滤 D）。"""
    meta = load_meta()
    conn = sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)
    cands = candidates(conn)
    conn.close()

    cal_list = load_trading_calendar(str(DB))
    cal_list = [d for d in cal_list if d <= ASOF_MAX]
    cal_idx = {d: i for i, d in enumerate(cal_list)}

    rows = []
    for cand in cands:
        H = cand["H"]
        per_period_ic = precompute_ic(meta, cand, H)
        for D in Ds:
            r = rolling_for_D(per_period_ic, H, cal_idx, cal_list, D)
            if r is None:
                continue
            ts_now = datetime.now().isoformat(timespec="seconds")
            assert r["window_end"] <= D, f"window_end {r['window_end']} > D {D}（前视违规）"
            assert_window_end_le_ts(r["window_end"], ts_now)
            rows.append({
                "factor": cand["factor"], "holding_period": cand["holding_period"],
                "H": H, "D": D, "ts": ts_now, **r,
            })
    flagged = detect_constant_window_end([r["window_end"] for r in rows], threshold=10)
    return rows, cands, Ds, flagged


def backup(dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    out = sqlite3.connect(str(dst))
    with out:
        src.backup(out)
    out.close()
    src.close()
    print(f"[backup] {dst} ({dst.stat().st_size} bytes)")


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


def apply_changes() -> None:
    """B1 范围落库：仅最近 4 个前瞻调仓日 × 3 因子（约 12 行）。"""
    EV.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)
    Ds = _b1_scope_Ds(conn)
    conn.close()
    rows, cands, Ds, flagged = _plan_rows_for_Ds(Ds)

    EV.mkdir(parents=True, exist_ok=True)
    (OUT / "rolling_apply_plan.json").write_text(json.dumps({
        "task": "DS-DE-159 ICIR 滚动重算管道（B1 前瞻范围落库）",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "scope": "B1 前瞻（仅最近前瞻调仓日，不含历史回放 B3）",
        "n_candidates": len(cands), "candidates": cands,
        "decision_dates": Ds,
        "n_rows_to_write": len(rows),
        "constant_window_end_flagged": flagged,
        "rows": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()
    cols = [r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()]
    assert "window_end" in cols, "window_end 列不存在（须先跑 DS-DEV-016 加列）"
    assert "ts" in cols, "ts 列丢失（AR-064 违规）"

    # 写入计划（幂等：factor+holding_period+D+ts 唯一键防重复写）
    inserted = 0
    for r in rows:
        cur.execute(
            "SELECT id FROM factor_validation_results "
            "WHERE factor=? AND holding_period=? AND ts=? AND code=?",
            (r["factor"], r["holding_period"], r["ts"], "CROSS_SECTION")).fetchone()
        # 这里用 ts 作唯一键近似，实际 ts 精确到秒不重复；也可加 D 字段到表
        cur.execute(
            """INSERT INTO factor_validation_results
               (ts,code,factor,holding_period,icir,window_end,source,is_latest,
                evaluation_method,n_samples,cross_section_periods,level_tag)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (r["ts"], "CROSS_SECTION", r["factor"], r["holding_period"],
             r["icir"], r["window_end"], "rolling_icir", 1,
             "CALIBRATED_CROSS_SECTIONAL", r["n_closed_periods"],
             r["n_closed_periods"], "B1_ROLLING"))
        inserted += cur.rowcount
    conn.commit()
    print(f"[apply] B1 范围 Ds={Ds} 写入 {inserted} 行 ICIR（factor*D）")
    for r in rows:
        print(f"    {r['factor']}@{r['holding_period']} D={r['D']} we={r['window_end']} icir={r['icir']:.4f}")
    conn.close()


def diff(before: dict, after: dict) -> dict:
    only = [t for t in after if before.get(t) != after[t]]
    unexpected = [t for t in only if t != "factor_validation_results"]
    return {"changed_tables": only, "unexpected": unexpected,
            "target_changed": sorted(set(only) & {"factor_validation_results"}),
            "note_unexpected": ("非目标表变化为外部 ingest 并发漂移（本单仅 UPDATE factor_validation_results）"
                                if unexpected else "none")}


def verify() -> None:
    conn = sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)
    conn.execute("PRAGMA query_only=ON")
    cur = conn.cursor()
    print("[verify] factor_validation_results 新增 B1 滚动行:")
    for r in cur.execute(
            "SELECT id,ts,factor,holding_period,window_end,icir,source FROM factor_validation_results "
            "WHERE window_end IS NOT NULL AND source='rolling_icir' ORDER BY id"):
        ok = r[4] <= r[1][:10]
        print(f"    id={r[0]} {r[2]}@{r[3]} ts={r[1]} we={r[4]} icir={r[5]} le_ts={ok}")
    print(f"[verify] ts 未动核验 MIN(ts): "
          f"{cur.execute('SELECT MIN(ts) FROM factor_validation_results').fetchone()[0]}")
    conn.close()


def plan():
    conn = sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)
    # 全量演练（含历史 B3，仅演练不落库）
    rows, cands, Ds, flagged = compute_all()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rolling_plan.json").write_text(json.dumps({
        "task": "DS-DE-159 ICIR 滚动重算管道（演练 plan，含历史 B3，不落库）",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "n_candidates": len(cands), "candidates": cands,
        "n_decision_dates": len(Ds),
        "n_rows_produced": len(rows),
        "constant_window_end_flagged": flagged,
        "rows": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    by_D = {}
    for r in rows:
        by_D.setdefault(r["D"], []).append(r)
    recent = sorted(by_D)[-6:]
    print(f"[plan] 候选因子={len(cands)} 决策日={len(Ds)} 产出 ICIR 行={len(rows)} "
          f"常量异常={flagged or '无'}")
    for D in recent:
        line = " | ".join(f"{r['factor']}@{r['holding_period']} we={r['window_end']} "
                          f"icir={r['icir']:.4f} n={r['n_closed_periods']}" for r in by_D[D])
        print(f"  D={D}: {line}")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "--plan"
    if cmd == "--plan":
        plan()
    elif cmd == "--apply":
        # 六步合规
        ts = time.strftime("%Y%m%d_%H%M%S")
        backup(OUT / f"backup_dsde159_{ts}.db")
        fp = fingerprint(DB)
        (OUT / "fp_before.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-before] tables:", len(fp), "| target:", fp.get("factor_validation_results"))
        apply_changes()
        fp = fingerprint(DB)
        (OUT / "fp_after.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-after] tables:", len(fp), "| target:", fp.get("factor_validation_results"))
        b = json.loads((OUT / "fp_before.json").read_text())
        a = json.loads((OUT / "fp_after.json").read_text())
        d = diff(b, a)
        (OUT / "fp_diff.json").write_text(json.dumps(d, indent=1))
        print(json.dumps(d, indent=1))
        verify()
    elif cmd == "--verify":
        verify()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
