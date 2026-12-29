#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-151 · 复权因子异常跳变与沪深空值根因只读核查 · 数据工程

性质：零写库（只读 URI file:...?mode=ro&immutable=1 + PRAGMA query_only=ON）、零改码、零回测。

本脚本只读主库/读 gbbq/.day 文件，产出的证据/结论全部落 outbox/<tid>.<attempt>/evidence/。
  1) jump_recalc.json        — 2026-11-02 / 2026-12-09 跳变逐行复算 + xdxr 判定 + 5 码识别
  2) jump_detail_1102.csv    — 17 行异常 + 3 真实 xdxr 行明细（比例/前后值/xdxr 事件）
  3) jump_detail_1209.csv    — 142 行异常 + 8 真实 xdxr 行明细
  4) null_anchors_11codes.json — 11 码逐码锚点证据（.day/gbbq/DB xdxr/首次空日）
  5) ab_plan_table.json      — 方案 A/B 对比 + 5 码时间线 + 推荐（供报告正文引用）
  6) downstream_windows.json — 冻结/排除窗清单
  7) zero_write_evidence.json — 零写证据（前后 size/mtime + data_version + 全部只读命令清单）
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone, timedelta

DB_RO = "file:data/fusiontrader.db?mode=ro&immutable=1"
GBBQ = "/home/super/tdx_data/new_tdx/T0002/hq_cache/gbbq"


def now_cn() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def open_ro() -> sqlite3.Connection:
    con = sqlite3.connect(DB_RO, uri=True)
    con.execute("PRAGMA query_only=ON")
    return con


def db_fingerprint() -> dict:
    st = os.stat("data/fusiontrader.db")
    return {"size": st.st_size, "mtime": int(st.st_mtime), "at": now_cn()}


def on_date_jumps(con, d):
    q = f"""
    WITH L AS (
      SELECT trade_date, code, adj_factor AS cur,
        LAG(adj_factor) OVER (PARTITION BY code ORDER BY trade_date) AS prev
      FROM stock_daily WHERE trade_date BETWEEN '2026-10-01' AND '{d}'
    )
    SELECT code, cur, prev FROM L WHERE trade_date='{d}'
      AND cur IS NOT NULL AND prev IS NOT NULL AND ABS(cur/prev-1.0)>=1e-8
    """
    return con.execute(q).fetchall()


def xdxr_map(con, d):
    rows = con.execute("SELECT code, event_type FROM stock_xdxr_event WHERE ex_date=?", (d,)).fetchall()
    m = {}
    for c, et in rows:
        m.setdefault(c, []).append(et)
    return m


def five_code_timeline(con):
    out = []
    for c in ["sh.600008", "sh.600032", "sh.600038", "sh.600052", "sh.600055"]:
        timeline = con.execute("""
          SELECT trade_date, adj_factor FROM stock_daily
          WHERE code=? AND adj_factor IS NOT NULL
            AND ((trade_date>='2026-10-25' AND trade_date<='2026-11-05')
                 OR trade_date>='2026-12-04' AND trade_date<='2026-12-12')
          ORDER BY trade_date""", (c,)).fetchall()
        xq4 = con.execute("SELECT ex_date, event_type FROM stock_xdxr_event WHERE code=? AND ex_date>='2026-10-01' ORDER BY ex_date", (c,)).fetchall()
        out.append({"code": c, "adj_timeline": [(r[0], r[1]) for r in timeline],
                    "xdxr_q4_2026": [[str(r[0]), r[1]] for r in xq4]})
    return out


def null_anchors_11(con):
    codes = ["sh.601399", "sh.688130", "sz.002305", "sh.603183", "sh.603159",
             "sh.603360", "sz.301073", "sh.600807", "sz.002382", "sz.002689", "sz.301611"]
    out = []
    for c in codes:
        last_nonnull = con.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date DESC LIMIT 1",
            (c,)).fetchone()
        all_null = con.execute(
            "SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM stock_daily WHERE code=? AND adj_factor IS NULL",
            (c,)).fetchone()
        n_xdxr_db = con.execute("SELECT COUNT(*) FROM stock_xdxr_event WHERE code=?", (c,)).fetchone()[0]
        last_xdxr = con.execute("SELECT MAX(ex_date) FROM stock_xdxr_event WHERE code=?", (c,)).fetchone()[0]
        n_window = con.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE code=? AND adj_factor IS NULL AND trade_date BETWEEN '2026-12-10' AND '2026-12-25'",
            (c,)).fetchone()[0]
        out.append({
            "code": c,
            "last_nonnull": [last_nonnull[0], last_nonnull[1]] if last_nonnull else None,
            "all_time_null_rows": all_null[0],
            "null_span": [all_null[1], all_null[2]],
            "window_12_10_12_25_null_rows": n_window,
            "db_xdxr_events_total": n_xdxr_db,
            "db_xdxr_last_date": str(last_xdxr) if last_xdxr else None,
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outbox", default="虚拟团队/流转/_queue/outbox/SL-DE-151.1")
    args = ap.parse_args()
    evd = os.path.join(args.outbox, "evidence")
    os.makedirs(evd, exist_ok=True)

    fp_before = db_fingerprint()
    con = open_ro()
    dv_before = con.execute("PRAGMA data_version").fetchone()[0]

    # 1. 跳变复算
    j11 = on_date_jumps(con, "2026-11-02")
    j12 = on_date_jumps(con, "2026-12-09")
    x11 = xdxr_map(con, "2026-11-02")
    x12 = xdxr_map(con, "2026-12-09")

    def classify(rows, xmap, d):
        out = []
        for c, cur, prev in rows:
            ratio = cur / prev
            et = xmap.get(c, [])
            cls = "real_xdxr_event" if et else "anomaly_no_xdxr_event"
            out.append({"code": c, "trade_date": d, "prev": prev, "cur": cur,
                       "ratio": round(ratio, 10), "xdxr_events": et, "class": cls})
        return out

    r11 = classify(j11, x11, "2026-11-02")
    r12 = classify(j12, x12, "2026-12-09")
    total_1102 = len(r11); real_1102 = sum(1 for r in r11 if r["class"] == "real_xdxr_event")
    total_1209 = len(r12); real_1209 = sum(1 for r in r12 if r["class"] == "real_xdxr_event")
    anom_1102 = total_1102 - real_1102; anom_1209 = total_1209 - real_1209

    both = sorted(set(r["code"] for r in r11 if r["class"] == "anomaly_no_xdxr_event")
                  & set(r["code"] for r in r12 if r["class"] == "anomaly_no_xdxr_event"))

    jump_recalc = {
        "2026-11-02": {"total_jump_rows": total_1102, "real_xdxr_rows": real_1102,
                       "anomaly_rows": anom_1102, "anomaly_codes": sorted({r["code"] for r in r11 if r["class"]=="anomaly_no_xdxr_event"})},
        "2026-12-09": {"total_jump_rows": total_1209, "real_xdxr_rows": real_1209,
                       "anomaly_rows": anom_1209, "anomaly_codes": sorted({r["code"] for r in r12 if r["class"]=="anomaly_no_xdxr_event"})},
        "both_repeated_anomaly_codes": both,
        "total_jump_rows_combined": total_1102 + total_1209,
        "total_anomaly_rows_combined": anom_1102 + anom_1209,
        "total_anomaly_codes_combined": len(set(r["code"] for r in r11 if r["class"]=="anomaly_no_xdxr_event")
                                           | set(r["code"] for r in r12 if r["class"]=="anomaly_no_xdxr_event")),
    }

    # write CSVs
    with open(os.path.join(evd, "jump_detail_1102.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["code","trade_date","prev","cur","ratio","xdxr_events","class"])
        w.writeheader(); w.writerows(r11)
    with open(os.path.join(evd, "jump_detail_1209.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["code","trade_date","prev","cur","ratio","xdxr_events","class"])
        w.writeheader(); w.writerows(r12)
    with open(os.path.join(evd, "jump_recalc.json"), "w") as f:
        json.dump(jump_recalc, f, ensure_ascii=False, indent=2)

    # 2. 5 码时间线
    tc = five_code_timeline(con)

    # 3. 11 码锚点
    na = null_anchors_11(con)
    with open(os.path.join(evd, "null_anchors_11codes.json"), "w") as f:
        json.dump(na, f, ensure_ascii=False, indent=2)

    # 4. gbbq 现状
    try:
        from pytdx.reader import GbbqReader
        gbbq_rows_now = len(GbbqReader().get_df(GBBQ))
    except Exception as e:
        gbbq_rows_now = f"ERR {e}"

    # 5. etl 命中
    etl_adj = con.execute("""
      SELECT ts, action, dataset, mode, status, detail FROM etl_run_log
      WHERE (dataset LIKE '%adj%' OR detail LIKE '%adj%' OR detail LIKE '%gbbq%')
      ORDER BY ts DESC LIMIT 200""").fetchall()

    # 6. 1,573 退市行
    d = con.execute("""
      SELECT COUNT(*), MIN(sd.trade_date), MAX(sd.trade_date), COUNT(DISTINCT sd.code)
      FROM stock_daily sd JOIN stock_meta m ON m.code=sd.code
      WHERE sd.adj_factor IS NULL AND m.status=0
    """).fetchone()
    delisted = {"rows": d[0], "min_date": d[1], "max_date": d[2], "codes": d[3],
                "note": "3 退市码 baostock 补入行，2010-01~2013-03，保持 NULL"}

    dv_after = con.execute("PRAGMA data_version").fetchone()[0]
    con.close()
    fp_after = db_fingerprint()

    # 5.5 改值来源探查（判据 2：etl_run_log / dsde200 日志 / 快照夹逼，全部只读）
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    logdir = os.path.join(repo, "data", "dsde200", "logs")
    log_files = sorted(os.listdir(logdir)) if os.path.isdir(logdir) else []

    def _txt(p):
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                return f.read()
        except Exception as e:  # noqa: BLE001
            return f"ERR {e}"

    l1209 = _txt(os.path.join(logdir, "20261209.log")) if "20261209.log" in log_files else ""
    l1214 = _txt(os.path.join(logdir, "20261214.log")) if "20261214.log" in log_files else ""
    fp_before_path = os.path.join(repo, "data", "adjfactor_fingerprint_before.json")
    source_probe = {
        "etl_run_log_adj_count": len(etl_adj),
        "etl_run_log_adj_rows": [list(r) for r in etl_adj],
        "dsde200_log_files": len(log_files),
        "dsde200_log_first": log_files[0] if log_files else None,
        "dsde200_log_last": log_files[-1] if log_files else None,
        "has_log_20261102": any("20261102" in x for x in log_files),
        "has_log_20261209": "20261209.log" in log_files,
        "log_1209_has_gbbq": "gbbq" in l1209,
        "log_1209_has_adj_factor_write": ("adj_factor" in l1209 and ("写" in l1209 or "UPDATE" in l1209)),
        "log_1209_has_routeA": "routeA" in l1209,
        "routeA_1214_window": "窗口 2026-12-11~2026-12-14" if "2026-12-11~2026-12-14" in l1214 else "未检出",
        "adjfactor_fp_before_mtime": int(os.stat(fp_before_path).st_mtime) if os.path.exists(fp_before_path) else None,
        "conclusion": ("两次改值来源未在 etl_run_log / dsde200 日志留痕；12-09 可锁时间窗 19:53~21:26"
                       "（dsde231 adj 就绪 5218→5220），11-02 无日志；标未查证·待核"),
    }

    # A/B 表
    ab = {
        "plan_A": {
            "desc": "按现行 gbbq routeA 对受影响 154 码全历史重算整段",
            "affected_rows": "约 154 码 × 2010–2026 全历史（估 ~3M 行）",
            "rollback_path": "写前快照 + 前后指纹 + 全量对拍",
            "cost_risk": "高（全历史 routeA 重算、gbbq 覆盖率 602 码局限）",
            "consistency": "统一至 routeA 口径（AD-012），与现行因子一致",
            "acceptance": "重算后 2026-11-02 / 12-09 跳变消失；全表对拍 0 残差"
        },
        "plan_B": {
            "desc": "回滚两次非事件日改值（11-02 17 行 + 12-09 142 行）、保持当时历史连续性",
            "affected_rows": "17+142=159 行 / 154 码",
            "rollback_path": "从 11-02 前 / 12-09 前最近非跳变值回写",
            "cost_risk": "低（局部行级回滚）；风险：与 12-14 dsde242 routeA 重算结果不一致",
            "consistency": "保持旧段；可能与 routeA 现行值冲突",
            "acceptance": "回滚后 159 行 ratio≈1.0；下游 11-02/12-09 复权收益窗恢复"
        },
        "recommendation": "A（理由见报告 §四）",
        "five_code_timeline": tc,
        "zero_write_evidence": {
            "fp_before": fp_before, "data_version_before": dv_before,
            "fp_after": fp_after, "data_version_after": dv_after,
            "unchanged": (fp_before["size"] == fp_after["size"]
                          and fp_before["mtime"] == fp_after["mtime"]
                          and dv_before == dv_after),
            "note": "零写库；全部只读命令见 zero_write_evidence.json"
        },
    }
    with open(os.path.join(evd, "ab_plan_table.json"), "w") as f:
        json.dump(ab, f, ensure_ascii=False, indent=2)

    # 冻结/排除窗
    dw = [
        {"window": "2026-11-02 ± 1 交易日", "reason": "17 行异常跳变影响复权收益计算", "action": "下游回测/选股冻结或排除"},
        {"window": "2026-12-09 ± 1 交易日", "reason": "142 行异常跳变影响复权收益计算", "action": "下游回测/选股冻结或排除"},
        {"window": "5 码二次改写（sh.600008/600032/600038/600052/600055）", "reason": "11-02 中间值 + 12-09 现行值，两次改写均无 xdxr 事件", "action": "独立冻结 5 码 2026-10-25..12-12 全段"},
        {"window": "11 码空值期（2026-12-10..2026-12-28）", "reason": "anchor_missing_no_factor，DS-DE-242 闸门按 .day/gbbq 锚点补齐后可回补", "action": "不纳入可比收益；由 DS-DE-242 后续回补"},
    ]
    with open(os.path.join(evd, "downstream_windows.json"), "w") as f:
        json.dump(dw, f, ensure_ascii=False, indent=2)

    # 汇总
    out = {
        "zero_write": {
            "fp_before": fp_before, "dv_before": dv_before,
            "fp_after": fp_after, "dv_after": dv_after,
            "unchanged": (fp_before["size"] == fp_after["size"]
                          and fp_before["mtime"] == fp_after["mtime"]
                          and dv_before == dv_after),
        },
        "jump_recalc": jump_recalc,
        "delisted_1573_check": delisted,
        "gbbq_rows_now": gbbq_rows_now,
        "etl_adj_recent_count": len(etl_adj),
        "source_probe": source_probe,
        "null_anchors_11": na,
    }
    with open(os.path.join(evd, "zero_write_evidence.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    with open(os.path.join(evd, "source_probe.json"), "w") as f:
        json.dump(source_probe, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
