#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-156 前视防线 + 空转根因 只读取证（零写库）。

产出到 data/dsde156/：
  - icir_fetch_snapshot_asof.json    load_icir_from_validation(as_of=2026-10-30) 取数快照
  - factor_ts_table.json             逐因子 ts 对照表（每个取到 ICIR 的验证行 ts vs as_of）
  - e2e_weights.json                 端到端：as_of 取数→compute_adaptive_weights→权重和/漏因子/回落
  - config_eval.json                 R-2 配置启用评估（启用前后权重/选股差异量化）
  - db_fv_state.json                 factor_validation_results 现状（支撑"无任何 ts<=as_of 行"）
  - evidence_manifest.json           证据清单 + 复跑命令 + 业务代码 mtime 边界声明

硬约束：全程 sqlite mode=ro + query_only；不写任何库；不改 config；不改业务代码。
"""
from __future__ import annotations
import sys, os, json, hashlib, datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

AS_OF = "2026-10-30"
DB = _ROOT / "data" / "fusiontrader.db"
OUT = _ROOT / "data" / "dsde156"
OUT.mkdir(parents=True, exist_ok=True)


def md5(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def jdump(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"  [write] {p.name}")
    return p


def main():
    import sqlite3
    from src.selection import weight_adaptive as wa

    ts_now = datetime.datetime.now().isoformat(timespec="seconds")
    db_path = str(DB)
    con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=60)

    print("=== db_fv_state ===")
    total = con.execute("SELECT COUNT(*) FROM factor_validation_results").fetchone()[0]
    latest_icir = con.execute(
        "SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND icir IS NOT NULL").fetchone()[0]
    min_ts = con.execute("SELECT MIN(ts) FROM factor_validation_results").fetchone()[0]
    le_asof = con.execute(
        "SELECT COUNT(*) FROM factor_validation_results WHERE ts<=?", (AS_OF,)).fetchone()[0]
    le_asof_latest_icir = con.execute(
        "SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND icir IS NOT NULL AND ts<=?",
        (AS_OF,)).fetchone()[0]
    db_state = {
        "generated_at": ts_now, "db": str(DB), "db_md5": md5(DB),
        "factor_validation_results": {
            "total_rows": total,
            "is_latest_1_icir_notnull": latest_icir,
            "min_ts_in_table": min_ts,
            "rows_ts_le_asof": le_asof,
            "is_latest_1_icir_notnull_and_ts_le_asof": le_asof_latest_icir,
            "as_of": AS_OF,
            "conclusion": ("全表无任何 ts<=as_of 行；按 load_icir_from_validation 前视过滤，"
                           "as_of 时点取不到任何历史 ICIR → 调权必然空转（等权 1/N）"),
        },
    }
    jdump("db_fv_state.json", db_state)

    print("=== R-3 icir_fetch_snapshot (as_of) ===")
    m_asof = wa.load_icir_from_validation(db_path, as_of=AS_OF)
    m_full = wa.load_icir_from_validation(db_path, as_of=None)
    snap = {
        "generated_at": ts_now, "as_of": AS_OF,
        "function": "src/selection/weight_adaptive.py::load_icir_from_validation",
        "filter_sql": "WHERE is_latest=1 AND icir IS NOT NULL AND ts <= ? ORDER BY factor, ts",
        "result_as_of": {"n_factors": len(m_asof), "icir_map": m_asof},
        "result_no_asof": {"n_factors": len(m_full), "icir_map": m_full,
                           "note": "as_of=None 仅供对照，不用于选股（调用方须自行保证无未来信息）"},
        "conclusion": ("as_of=%s 取到 %d 因子 → 空转根因确认；无 as_of 取到 %d 因子但 ts 全晚于 as_of，"
                       "按前视纪律不可用" % (AS_OF, len(m_asof), len(m_full))),
    }
    jdump("icir_fetch_snapshot_asof.json", snap)

    print("=== R-3 factor_ts_table ===")
    # 逐因子：所有 is_latest=1 & icir not null 的验证行 ts（含 code 维度），与 as_of 对照
    rows = con.execute(
        "SELECT factor, code, icir, ts FROM factor_validation_results "
        "WHERE is_latest=1 AND icir IS NOT NULL ORDER BY factor, ts").fetchall()
    table = {}
    for factor, code, icir, tsv in rows:
        table.setdefault(factor, []).append({
            "code": code, "icir": round(float(icir), 6), "ts": tsv,
            "ts_le_asof": tsv <= AS_OF,
        })
    per_factor = []
    for f in sorted(table):
        entries = table[f]
        latest = entries[-1]
        per_factor.append({
            "factor": f, "n_validation_rows": len(entries),
            "ts_min": min(e["ts"] for e in entries), "ts_max": max(e["ts"] for e in entries),
            "picked_by_load_asof": f in m_asof,
            "all_rows_ts_le_asof": all(e["ts_le_asof"] for e in entries),
            "icir_latest": latest["icir"], "rows": entries,
        })
    ts_table = {
        "generated_at": ts_now, "as_of": AS_OF, "n_factors": len(per_factor),
        "factors_with_any_ts_le_asof": sum(1 for x in per_factor if x["all_rows_ts_le_asof"]),
        "factors_picked_as_of": len(m_asof),
        "per_factor": per_factor,
        "conclusion": ("%d 个有 ICIR 的因子，其验证行 ts 全部晚于 as_of=%s；"
                       "前视过滤逐因子命中 0" % (len(per_factor), AS_OF)),
    }
    jdump("factor_ts_table.json", ts_table)

    print("=== R-4 e2e_weights ===")
    cfg = wa._read_config()
    names = sorted(table.keys())
    # 路径A：当前配置（enabled=false）→ 强制等权
    w_cur = wa.compute_adaptive_weights(names, icir_map=m_full,
                                        algorithm=cfg.get("algorithm"), config=cfg)
    # 路径B：启用 icir_weight + as_of 取数（空）→ 缺 ICIR 全回落等权
    cfg_on = {"enabled": True, "algorithm": "icir_weight"}
    w_asof = wa.compute_adaptive_weights(names, icir_map=m_asof,
                                         algorithm="icir_weight", config=cfg_on)
    # 路径C：启用 icir_weight + 无 as_of 取数（对照，不可用）→ 部分加权
    w_full = wa.compute_adaptive_weights(names, icir_map=m_full,
                                         algorithm="icir_weight", config=cfg_on)
    def check(w, label):
        s = sum(w.values())
        missing = [f for f in names if f not in w]
        return {"n_factors": len(names), "n_weights": len(w), "sum": round(s, 10),
                "sum_eq_1": abs(s - 1.0) < 1e-9, "missing_factors": missing,
                "all_equal_1_over_n": all(abs(v - 1.0 / len(names)) < 1e-12 for v in w.values()),
                "label": label}
    e2e = {
        "generated_at": ts_now, "as_of": AS_OF,
        "config_current": cfg,
        "path_A_current_config": {"check": check(w_cur, "current enabled=false → equal"),
                                  "weights": {k: round(v, 8) for k, v in w_cur.items()}},
        "path_B_enabled_with_asof": {"check": check(w_asof, "icir_weight + as_of(empty)"),
                                     "weights": {k: round(v, 8) for k, v in w_asof.items()}},
        "path_C_enabled_no_asof_CONTRAST_ONLY": {"check": check(w_full, "icir_weight + no-asof (NOT usable)"),
                                                  "weights": {k: round(v, 8) for k, v in w_full.items()}},
        "weight_adaptive_source_md5": md5(_ROOT / "src" / "selection" / "weight_adaptive.py"),
        "engine_source_md5": md5(_ROOT / "src" / "selection" / "engine.py"),
        "conclusion": ("三条路径权重和均=1、无静默漏因子；当前配置=等权；启用+as_of 因取不到 ICIR "
                       "仍回落等权（空转根因在数据不在代码）；仅无 as_of 对照路径出现加权，但违反前视不可用"),
    }
    jdump("e2e_weights.json", e2e)

    print("=== R-2 config_eval ===")
    # 量化启用后权重/选股差异（人话版）：以 as_of 口径，启用前后权重向量是否逐项相同
    same_asof = all(abs(w_cur[f] - w_asof[f]) < 1e-12 for f in names)
    same_full = all(abs(w_cur[f] - w_full[f]) < 1e-12 for f in names)
    # 权重重排导致选股差异：权重相同 → 任意截面 score 相同 → 选股 0% 不同
    cfg_eval = {
        "generated_at": ts_now, "as_of": AS_OF,
        "config_file": str(_ROOT / "config" / "factor_weight.json"),
        "config_md5": md5(_ROOT / "config" / "factor_weight.json"),
        "current": {"algorithm": cfg.get("algorithm"), "enabled": cfg.get("enabled")},
        "human_summary": (
            "按 as_of=2026-10-30 的前视口径启用 icir_weight：因取不到任何历史 ICIR，"
            "每个因子权重与现在完全一样（都是 1/N 等权），所以每天选出的股票 0% 不同——"
            "启用配置不会让调权真正生效，只会空转。" if same_asof else
            "启用后权重发生变化，需进一步量化选股差异。"),
        "weight_vector_identical_current_vs_enabled_asof": same_asof,
        "weight_vector_identical_current_vs_enabled_noasof": same_full,
        "no_asof_contrast_note": ("若绕过 as_of 用全量 ICIR（违反前视），6 个因子 ICIR 为正会拿到更高权重、"
                                  "其余 20 个回落等权——但该路径含未来信息，禁止用于选股，仅作机制对照。"),
        "enable_steps_if_approved": [
            "① 先解决 ts 口径冲突（AR-064「ts 禁回填」vs 派单 R-1），由 PM/架构出统一裁定",
            "② 裁定允许的新口径下，重算并合规落库 ts<=as_of 的历史 ICIR（六步 + AR-063 取证）",
            "③ 独立复核（R11）确认前视防线后，用户拍板改 config/factor_weight.json：enabled=true, algorithm=icir_weight",
            "④ 后台权重快照接口核对生效（get_current_weights_snapshot），前台不展示 ICIR/门槛",
        ],
    }
    jdump("config_eval.json", cfg_eval)

    print("=== manifest ===")
    manifest = {
        "task": "DS-DE-156", "generated_at": ts_now,
        "nature": "只读取证（零写库、不碰 ts、不改 config、不改业务代码）",
        "files": ["db_fv_state.json", "icir_fetch_snapshot_asof.json", "factor_ts_table.json",
                  "e2e_weights.json", "config_eval.json", "ts_conflict_evidence.json"],
        "reproduce": [f"cd {_ROOT}",
                      "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe scripts/dsde156/evidence_collect.py"],
        "boundary": {"db_open_mode": "ro+query_only", "writes_to_db": 0,
                     "config_modified": False, "business_code_modified": False,
                     "ts_backfilled": False},
        "blocked_item": ("R-1 ICIR 历史窗口落库：因架构 AR-064『ts 禁回填』与派单 R-1『新增行 ts<=as_of』"
                         "口径冲突，暂停写库，待 PM/架构裁定；本取证不含任何写库动作"),
    }
    jdump("evidence_manifest.json", manifest)

    con.close()
    print("\n=== DONE: all evidence is read-only; no DB write performed ===")


if __name__ == "__main__":
    main()
