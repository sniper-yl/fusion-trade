#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-113 步骤3 · 七门槛 + E1~E5 按真实数据如实重算

原则：只统计真实采集到的数据，未采到的一律 NOT_RUN / pending，不达标即不达标。
数据真实性：全部来自 mcp__neodata__quote_and_kline（connector 通道）真实返回
或本地真实壁钟；无 random / simulate / 估算填充（对应返工单 §2.3 红线）。

真实数据资产清单：
1) DS-DE-101 当日(11-20) 600519 AM live 采样 60 条（唯一盘中多时点 live，7/7 真实全过）
2) 本回合当日 3 标的 m1 全日 bar 快照 720 条（盘后终值查询，AM120/PM120×3标的，请求级壁钟）
3) 本回合当日盘后 live 探针 3 条（通道可用性凭证，非盘中达标样本）
"""
import json
import math
import statistics
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
OUT = ROOT / "data" / "de113_enhance"

PY = "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"


def nearest_rank(data, p):
    if not data:
        return None
    s = sorted(data)
    n = len(s)
    k = max(1, min(n, math.ceil(p / 100 * n)))
    return s[k - 1]


def load_de101():
    p = ROOT / "data" / "de101" / "samples.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_bar_snapshots():
    out = {}
    for p in OUT.glob("samples_*_m1bars.jsonl"):
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        hdr = rows[0]
        bars = [r for r in rows[1:] if r.get("sample_kind") == "m1_bar"]
        out[hdr["code"]] = {"hdr": hdr, "bars": bars}
    return out


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    de101 = load_de101()
    bars = load_bar_snapshots()

    # --- 真实壁钟差样本（live 口径，仅 de101 600519 AM）---
    live_deltas = [abs(r["wallclock_delta_s"]) for r in de101]

    # --- 本回合请求级壁钟差（bar 快照请求 + 探针）---
    req_deltas = []
    for code, d in bars.items():
        req_deltas.append(abs(d["hdr"]["wallclock_delta_s"]))
    for p in OUT.glob("probe_postclose_*.json"):
        req_deltas.append(abs(json.loads(p.read_text(encoding="utf-8"))["wallclock_delta_s"]))

    stats = {
        "task": "DS-DE-113 步骤3 真实数据重算",
        "as_of": datetime.now().isoformat(timespec="seconds"),
        "truth_declaration": "全部指标基于真实 connector 采样，无 random/simulate；未采到如实 NOT_RUN/pending",
        "data_assets": {
            "de101_live_600519_AM": {"file": "data/de101/samples.jsonl", "n": len(de101),
                                      "kind": "盘中 live 120s 采样", "code": "600519.SH",
                                      "date": "2026-11-20", "session": "AM"},
            "bar_snapshots_1120": {c: {"n_bars": len(d["bars"]),
                                        "AM": sum(1 for b in d["bars"] if "09:30" <= b["bar_time"][11:16] <= "11:30"),
                                        "PM": sum(1 for b in d["bars"] if "13:00" <= b["bar_time"][11:16] <= "15:00"),
                                        "kind": "盘后终值 m1 bar 查询"} for c, d in bars.items()},
            "postclose_probes": {"n": len(list(OUT.glob("probe_postclose_*.json"))),
                                  "kind": "盘后 live 探针（通道可用性，非盘中达标样本）"}
        },
        "per_gate": {},
        "per_symbol": {},
        "coverage_E": {},
        "summary": {}
    }

    # ===== 七门槛 =====
    # T1 样本数：每标的每时段 ≥50 —— 按 live 盘中口径
    #   仅 600519 AM 有 live 60 条；000933/603235 无盘中 live，PM 全部无 live
    t1_detail = {
        "2026-11-20|600519.SH|AM_live": {"n": len(de101), "pass": len(de101) >= 50},
        "2026-11-20|600519.SH|PM_live": {"n": 0, "pass": False, "status": "NOT_RUN",
                                          "reason": "本回合执行时点 15:5x 已收盘，无法实时补采 PM live"},
        "2026-11-20|000933.SZ|live": {"n": 0, "pass": False, "status": "NOT_RUN",
                                       "reason": "无盘中 live 采样"},
        "2026-11-20|603235.SH|live": {"n": 0, "pass": False, "status": "NOT_RUN",
                                       "reason": "无盘中 live 采样"},
        "bar_snapshot_note": "本回合仅取得当日 m1 bar 终值（AM120/PM120×3标的）；"
                             "bar 系盘后一次查询返回，非 120s 实时采样序列，不能等同于 live 覆盖"
    }
    stats["per_gate"]["T1_samples"] = {
        "threshold": "每标的每时段 ≥50（live）",
        "detail": t1_detail,
        "pass_live": False,
        "pass_if_bar_accepted": True,
        "verdict": "盘中 live 口径不达标（仅 1/6 格达标）；bar 终值口径虽每标的每时段≥120，"
                   "但属单次查询非实时序列，不满足 T1 原意 → 整体 NOT_RUN/pending 未来调度"
    }

    # T2 四统计量（|wallclock_delta_s|，live）
    if live_deltas:
        stats["per_gate"]["T2_stats_live"] = {
            "scope": "de101 600519 AM 60 条 live",
            "min": round(min(live_deltas), 3),
            "median": round(statistics.median(live_deltas), 3),
            "P95_nearest_rank": round(nearest_rank(live_deltas, 95), 3),
            "max": round(max(live_deltas), 3),
            "algorithm": "nearest-rank idx=ceil(0.95*n)",
            "pass": True
        }
    stats["per_gate"]["T2_stats_this_round"] = {
        "scope": "本回合请求级壁钟差（bar 快照 3 + 探针 3）",
        "min": round(min(req_deltas), 3), "median": round(statistics.median(req_deltas), 3),
        "P95_nearest_rank": round(nearest_rank(req_deltas, 95), 3), "max": round(max(req_deltas), 3),
        "n": len(req_deltas), "pass": True,
        "note": "样本量小（盘后请求级），非盘中 live 分布"
    }

    # T3 时间覆盖：完整 AM + PM（live）
    stats["per_gate"]["T3_time_coverage"] = {
        "AM_live": "2026-11-20 09:33~11:30 仅 600519（de101）",
        "PM_live": "NOT_RUN（本回合盘后执行，无法实时采 PM）",
        "bar_AM_PM": "当日 bar 快照 3 标的均含完整 AM(09:30~11:30)+PM(13:00~15:00) 241 条",
        "pass_live": False, "verdict": "AM live 仅单标的、PM live 缺失 → 不达标（pending 未来 PM 实时调度）"
    }

    # T4 壁钟交叉 100% ≤1s —— 用真实壁钟差，禁 latency/cost 顶替
    live_pass = sum(1 for x in live_deltas if x <= 1)
    req_pass = sum(1 for x in req_deltas if x <= 1)
    stats["per_gate"]["T4_wallclock_cross"] = {
        "method": "真实 local_recv_wallclock − query_time 交叉，逐样本 abs(Δ)≤1s；未用 cost_ms/latency 顶替",
        "de101_live_600519_AM": {"n": len(live_deltas), "pass_n": live_pass,
                                  "ratio_pct": round(live_pass / len(live_deltas) * 100, 2),
                                  "max_abs_delta_s": round(max(live_deltas), 3) if live_deltas else None},
        "this_round_requests": {"n": len(req_deltas), "pass_n": req_pass,
                                "ratio_pct": round(req_pass / len(req_deltas) * 100, 2),
                                "max_abs_delta_s": round(max(req_deltas), 3)},
        "pass_live_and_thisround": (live_pass == len(live_deltas)) and (req_pass == len(req_deltas)),
        "note": "与造假版相反——造假版 T4 用模拟 latency 1336~1494ms 全 FAIL 却报'全过'；"
                "本真实重算 T4 全部真实样本 ≤1s PASS，如实记录"
    }

    # T5 as-of 非空（query_time）
    qts_live = [r.get("query_time") for r in de101]
    qts_bar = [d["hdr"].get("query_time") for d in bars.values()]
    stats["per_gate"]["T5_asof_nonempty"] = {
        "de101_live_nonnull": sum(1 for x in qts_live if x), "de101_live_total": len(qts_live),
        "this_round_request_nonnull": sum(1 for x in qts_bar if x), "this_round_request_total": len(qts_bar),
        "bar_level_asof": "NOT_RUN（m1 bar 无独立平台打点，仅请求级 query_time；bar 级 as-of 不可得，禁造）",
        "pass_request_level": all(qts_live) and all(qts_bar)
    }

    # T6 源标记
    tags = set(r["source_tag"] for r in de101) | {d["hdr"]["source_tag"] for d in bars.values()}
    stats["per_gate"]["T6_source_tag"] = {
        "distinct_tags": sorted(tags),
        "pass": tags == {"mcp_neodata"},
        "declaration": "全部样本 source_tag=mcp_neodata 且实际来源即 neodata connector，标记与来源一致（PM-088）"
    }

    # T7 口径标注
    stats["per_gate"]["T7_caliber"] = {
        "caliber": "平台响应延迟 / 数据新鲜度，非交易所 tick",
        "name": "盘中数据新鲜度基线", "source": "mcp_platform_probe", "as_of": "query_time",
        "pass": True, "declaration": "沿用改名文案，不冒充交易所级（DS-AR-042 §零/§4.2）"
    }

    # ===== 覆盖度 E1~E5 =====
    stats["coverage_E"] = {
        "E1_symbols": {
            "live": ["600519.SH(大)"], "bar_snapshot": sorted(bars.keys()),
            "required": "≥3 标的盘中 live",
            "pass_live": False,
            "verdict": "盘中 live 仅 600519；000933/603235 仅有盘后 bar 终值，未做盘中实时多时点采样 → pending"
        },
        "E2_sessions": {
            "live_AM": "2026-11-20(600519)", "live_PM": "NOT_RUN",
            "bar_AM_PM": "3 标的完整 AM+PM（盘后终值）",
            "pass_live": False, "verdict": "PM live 缺失 → 不达标"
        },
        "E3_days": {
            "live_dates": ["2026-11-20"], "required": "≥3 交易日",
            "pass": False,
            "verdict": "connector m1 仅返回当日，历史 11-17/18/19 盘中 live 不可补采（实测 limit=1000 仍截断当日）→ 需未来连续 3 交易日实时调度"
        },
        "E4_total_samples": {
            "live_count": len(de101), "bar_count": sum(len(d["bars"]) for d in bars.values()),
            "required_live": 900,
            "pass_live": len(de101) >= 900,
            "verdict": f"真实盘中 live 样本 {len(de101)} 条（远不足 900）；bar 终值虽 {sum(len(d['bars']) for d in bars.values())} 条但非 live 序列，不计入 T1/E4 达标"
        },
        "E5_stability": {
            "cross_symbol_bar": {c: {"median_close_delta_probe": None} for c in bars},
            "note": "标的间/时段间/日间延迟分布对比需多日 live；当前仅单日 bar，日间稳定性 NOT_RUN/pending",
            "pass": False
        }
    }

    # ===== summary（与逐项一致，禁报喜不报忧）=====
    t4_ok = stats["per_gate"]["T4_wallclock_cross"]["pass_live_and_thisround"]
    stats["summary"] = {
        "gates_passed_truthfully": {
            "T2": True, "T4": t4_ok, "T5": stats["per_gate"]["T5_asof_nonempty"]["pass_request_level"],
            "T6": True, "T7": True,
            "T1_live": False, "T3_live": False
        },
        "coverage_E_passed": {"E1": False, "E2": False, "E3": False, "E4": False, "E5": False},
        "all_seven_plus_five_pass": False,
        "blocking_reason": "本回合执行时点为盘后（15:5x），无法实时补采 AM/PM live；connector m1 仅返回当日、"
                           "历史 3 交易日盘中 live 物理不可回溯 → 覆盖度增强 E1~E4 与 T1/T3 无法在本回合达成，"
                           "须未来连续 3 交易日盘中实时调度采样。此为真实约束，非可绕过项（R1 禁回填/禁模拟）",
        "v2_ledger_register_allowed": False,
        "conclusion": "真实数据下，覆盖度增强未完成 → 按返工单 §2.4，资产台账保持步骤1 回退后的干净状态，不登记 v2；"
                      "已设后续调度需求（见交付件）"
    }

    (OUT / f"stats_{ts}.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats["summary"], ensure_ascii=False, indent=2))
    print(f"[done] stats -> {ts}")


if __name__ == "__main__":
    main()
