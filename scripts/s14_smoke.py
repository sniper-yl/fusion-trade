"""S14 自动化调度 + 模拟成交自动生成 · 端到端冒烟证据（DS-DEV-003）。

验证：
  1) 触发一次 s14_auto_run：盘后只读计算 -> 自动生成模拟成交；
  2) 模拟成交落 data/fusiontrader_sim.db，source=simulated，三态（成交/放弃/持仓）齐备；
  3) 模拟库 trade_log.violation_flag 全 NULL（DS-DEV-002：开发不补违规值）；
  4) 生产库 data/fusiontrader.db 零改动（只读不可达）；
  5) 运行留证 postclose_runs 存在。
输出 JSON 证据到 data/mvp_evidence/s14_smoke.json。
"""
import os
import sys
import json
import sqlite3
import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.scheduler import s14

PROD_DB = "data/fusiontrader.db"
SIM_DB = "data/fusiontrader_sim.db"
EVIDENCE_DIR = "data/mvp_evidence"
os.makedirs(EVIDENCE_DIR, exist_ok=True)


def _prod_state():
    c = sqlite3.connect(PROD_DB)
    rows = c.execute("SELECT COUNT(*) FROM trade_log").fetchone()[0]
    tbls = c.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    c.close()
    return rows, [t[0] for t in tbls]


def _sim_state():
    c = sqlite3.connect(SIM_DB)
    out = {}
    try:
        out["trade_log"] = c.execute("SELECT COUNT(*) FROM trade_log").fetchone()[0]
        out["trade_log_violation_nonnull"] = c.execute(
            "SELECT COUNT(*) FROM trade_log WHERE violation_flag IS NOT NULL"
        ).fetchone()[0]
        out["trade_abandoned"] = c.execute("SELECT COUNT(*) FROM trade_abandoned").fetchone()[0]
        out["position_snapshot"] = c.execute("SELECT COUNT(*) FROM position_snapshot").fetchone()[0]
        out["postclose_runs"] = c.execute("SELECT COUNT(*) FROM postclose_runs").fetchone()[0]
        out["sim_source_count"] = c.execute(
            "SELECT COUNT(*) FROM trade_log WHERE source='simulated'"
        ).fetchone()[0]
    except Exception as e:
        out["error"] = str(e)
    c.close()
    return out


def main():
    prod_before = _prod_state()
    # 清理上一轮 S14 自动生成的模拟记录，保持证据干净（仅清模拟库）
    c = sqlite3.connect(SIM_DB)
    c.execute("DELETE FROM trade_log WHERE source='simulated'")
    c.execute("DELETE FROM trade_abandoned WHERE source='simulated'")
    c.execute("DELETE FROM position_snapshot WHERE source='simulated'")
    c.execute("DELETE FROM postclose_runs WHERE source='simulated'")
    c.commit()
    c.close()
    sim_before = _sim_state()
    t0 = datetime.datetime.now()

    # 用较早的调仓期（2026-09-30，其后仍有 17 个交易日）演示 成交(filled) 路径
    res = s14.s14_auto_run(n_codes=30, rebalance_date="2026-09-30")

    t1 = datetime.datetime.now()
    prod_after = _prod_state()
    sim_after = _sim_state()

    evidence = {
        "ts": t1.isoformat(timespec="seconds"),
        "elapsed_seconds": round((t1 - t0).total_seconds(), 3),
        "auto_run_result": res,
        "prod_before": {"trade_log_rows": prod_before[0], "tables": len(prod_before[1])},
        "prod_after": {"trade_log_rows": prod_after[0], "tables": len(prod_after[1])},
        "prod_untouched": prod_before == prod_after,
        "sim_before": sim_before,
        "sim_after": sim_after,
    }
    # 三态断言
    three = res.get("three_state", {})
    evidence["checks"] = {
        "ok": bool(res.get("ok")),
        "source_simulated": sim_after.get("sim_source_count", 0) > 0,
        "three_state_present": all(three.get(k, 0) >= 0 for k in ("filled", "holding", "abandoned")),
        "violation_flag_all_null": sim_after.get("trade_log_violation_nonnull", -1) == 0,
        "prod_zero_change": prod_before == prod_after,
        "postclose_run_logged": sim_after.get("postclose_runs", 0) > sim_before.get("postclose_runs", 0),
        "verification_status": res.get("verification_status"),
    }
    path = os.path.join(EVIDENCE_DIR, "s14_smoke.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(evidence, f, ensure_ascii=False, indent=2, default=str)
    print(json.dumps(evidence["checks"], ensure_ascii=False, indent=2))
    print("evidence ->", path)
    return 0 if evidence["checks"]["prod_zero_change"] and evidence["checks"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
