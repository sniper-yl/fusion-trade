# -*- coding: utf-8 -*-
"""SL-DE-131 · C 项：刷新后 gbbq ↔ 库内 stock_xdxr_event 交叉校验（只读，零写库）

口径（派单 §一.C / §三；dsde125_backfill.py 同源口径）：
  - gbbq 只提供「除权发生标记」（category=1，每 10 股参数量纲，AD-013），
    逐股比率数值归 stock_xdxr_event（东财登记源）。两源独立，交叉为一致性校验。
  - gbbq 白名单口径：category=1 且 market∈{0,1}（0=深/1=沪）；market=2（北交所 920xxx）
    已裁定不纳入白名单（#92），bj. 事件只记录不判定。
  - 命中窗口：±3 日（与 dsde125 crosscheck_gbbq 同参）。

P0 机械判定（任一异常 → exit 3，R1 停手报守门人，不补数不造数）：
  P0-1  manifest.date_max ≥ 20261127（产物新鲜度）
  P0-2  增量窗口 2026-11-21~11-27（旧产物覆盖不到的区间）内 sh./sz. 实施分配事件全命中
  P0-3  回归窗口 2026-11-09~11-20（dsde125 块A 76 事件区间）内 sh./sz. 实施分配事件全命中

用法：
  .venv/bin/python scripts/slde131_xdxr_crosscheck.py            # 跑校验，证据落 data/slde131/
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GBBQ_CSV = ROOT / "data" / "tdx_parsed" / "A4_gbbq" / "gbbq.csv"
MANIFEST = ROOT / "data" / "tdx_parsed" / "A4_gbbq" / "manifest.json"
DB = ROOT / "data" / "fusiontrader.db"
OUT_DIR = ROOT / "data" / "slde131"

EXPECTED_SRC_MD5 = "ed40a7453efcf60b82bb6d34548dc607"   # 同步核验值（TDX同步脚本v2-使用说明 §五）
WINDOWS = {
    "P0_2_increment_1121_1127": ("2026-11-21", "2026-11-27"),
    "P0_3_regression_1109_1120": ("2026-11-09", "2026-11-20"),
}


def load_gbbq_cat1() -> pd.DataFrame:
    # dtype=str：code 列含前导零（000957），默认 int64 推断会丢零导致全量假 miss（首轮实测教训）
    df = pd.read_csv(GBBQ_CSV, usecols=["market", "code", "datetime", "category"],
                     dtype={"code": str})
    df = df[df["category"] == 1].copy()
    df["code_s"] = df["code"].astype(str)
    df["dt_i"] = df["datetime"].astype(int)
    return df


def load_events(cur, start: str, end: str) -> list[dict]:
    rows = cur.execute(
        "SELECT code, ex_date, event_type, plan_status FROM stock_xdxr_event "
        "WHERE ex_date>=? AND ex_date<=? AND ex_date IS NOT NULL "
        "AND plan_status='实施分配' AND event_type IN ('分红','送股','转增')",
        (start, end)).fetchall()
    return [{"code": r[0], "ex_date": r[1], "event_type": r[2], "plan_status": r[3]} for r in rows]


def match(ev: dict, g: pd.DataFrame) -> dict:
    """单事件 gbbq cat1 ±3 日命中判定；market=2（北交所）白名单外，只记录。"""
    plain = ev["code"].split(".")[1]
    ymd = int(ev["ex_date"].replace("-", ""))
    mkt = {"sz": 0, "sh": 1}.get(ev["code"].split(".")[0])
    hit = g[(g["code_s"] == plain) & (g["dt_i"] >= ymd - 3) & (g["dt_i"] <= ymd + 3)]
    hit_wh = hit[hit["market"].isin([0, 1])] if mkt is not None else hit.iloc[0:0]
    return {
        "code": ev["code"], "ex_date": ev["ex_date"], "event_type": ev["event_type"],
        "exchange": ev["code"].split(".")[0],
        "in_whitelist": mkt is not None,
        "hit_any_market": int(len(hit)),
        "hit_whitelist": int(len(hit_wh)),
    }


def window_check(name: str, start: str, end: str, g: pd.DataFrame, cur) -> dict:
    events = load_events(cur, start, end)
    results = [match(ev, g) for ev in events]
    wh = [r for r in results if r["in_whitelist"]]
    misses = [r for r in wh if r["hit_whitelist"] == 0]
    bj = [r for r in results if not r["in_whitelist"]]
    return {
        "window": [start, end],
        "n_events_total": len(results),
        "n_events_whitelist": len(wh),
        "n_hit_whitelist": len(wh) - len(misses),
        "n_miss_whitelist": len(misses),
        "miss_detail": misses,
        "n_bj_recorded_only": len(bj),
        "bj_detail": bj,
    }


def main() -> int:
    t0 = datetime.now()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    g = load_gbbq_cat1()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    cur.execute("PRAGMA query_only=1")

    src_md5_ok = manifest["gbbq"]["md5"] == EXPECTED_SRC_MD5
    p01_ok = manifest["gbbq"]["date_max"] >= 20261127
    checks = {
        "P0_1_freshness": {
            "date_max": manifest["gbbq"]["date_max"], "threshold": 20261127, "ok": p01_ok,
            "src_md5": manifest["gbbq"]["md5"], "src_md5_expected": EXPECTED_SRC_MD5,
            "src_md5_ok": src_md5_ok, "ok_combined": p01_ok and src_md5_ok,
        }
    }
    for name, (s, e) in WINDOWS.items():
        checks[name] = window_check(name, s, e, g, cur)

    # INFO：gbbq cat1 近窗反向（gbbq 有标记、库内无对应事件——仅记录，两源覆盖面差异属预期）
    g_recent = g[(g["dt_i"] >= 20261101) & (g["dt_i"] <= 20261127) & (g["market"].isin([0, 1]))]
    ev_codes_days = {
        (r[0].split(".")[1], int(r[1].replace("-", "")))
        for r in cur.execute(
            "SELECT code, ex_date FROM stock_xdxr_event WHERE ex_date>='2026-11-01' "
            "AND ex_date<='2026-11-27' AND ex_date IS NOT NULL")
    }
    reverse_unmatched = [
        {"code": r.code_s, "date": int(r.dt_i), "market": int(r.market)}
        for r in g_recent.itertuples()
        if (r.code_s, int(r.dt_i)) not in ev_codes_days
    ]

    anomalies = []
    if not checks["P0_1_freshness"]["ok_combined"]:
        anomalies.append("P0_1_freshness")
    for name in WINDOWS:
        if checks[name]["n_miss_whitelist"] > 0:
            anomalies.append(name)

    result = {
        "task": "SL-DE-131 C 项 gbbq↔stock_xdxr_event 交叉校验",
        "run_at": t0.isoformat(timespec="seconds"),
        "db": str(DB), "db_mode": "ro+query_only",
        "xdxr_total_rows": cur.execute("SELECT COUNT(*) FROM stock_xdxr_event").fetchone()[0],
        "xdxr_max_ex_date": cur.execute(
            "SELECT MAX(ex_date) FROM stock_xdxr_event WHERE ex_date IS NOT NULL").fetchone()[0],
        "gbbq_rows_total": int(pd.read_csv(GBBQ_CSV, usecols=["category"]).shape[0]),
        "gbbq_cat1_rows": int(len(g)),
        "gbbq_cat1_whitelist_rows": int(g["market"].isin([0, 1]).sum()),
        "checks": checks,
        "info_reverse_unmatched_nov": {
            "note": "gbbq cat1(白名单市场) 11-01~11-27 有记录而 stock_xdxr_event 同日无任何事件的条数——"
                    "两源覆盖面/登记时点差异属预期，仅记录不判定",
            "count": len(reverse_unmatched),
            "sample": reverse_unmatched[:15],
        },
        "anomalies": anomalies,
        "verdict": "ANOMALY_STOP" if anomalies else "PASS",
        "r1_note": "异常时停手不补数不造数不回填，报守门人等待裁定（派单 §一.C / §三-B）",
        "elapsed_sec": (datetime.now() - t0).total_seconds(),
    }
    con.close()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "crosscheck.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "info_reverse_unmatched_nov"},
                     ensure_ascii=False, indent=1))
    print(f"-> {out}")
    if anomalies:
        print(f"[STOP] P0 异常：{anomalies}（R1 停手，报守门人）")
        return 3
    print("[PASS] P0-1/2/3 全过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
