# -*- coding: utf-8 -*-
"""DS-DE-125 · 块 C —— 防复发自检脚本（每日盘后三表对齐 + adj_factor 非空率哨兵）。

目的（规范 §三.2 清单盲区治本 + 派单 §三块C）：
  日线导入后下游"复权回填 + B 侧因子重算"两道工序若未串联，会导致 stock_daily 有最新日、
  而 adj_factor / B 侧因子表落后，口径校验清单入库-2/3/8 因 `WHERE adj_factor IS NOT NULL`
  在全空段退化为"空集通过"。本哨兵每日盘后主动检查，把"数据到位"与"下游可用"分开暴露。

检查三项（任一不满足即告警）：
  ① stock_daily MAX 日 vs adj_factor 非空 MAX 日 是否一致（A 侧日线与复权因子对齐）
  ② B 侧因子表(post_close_daily_factors) MAX 日 是否 == stock_daily MAX 日（B 侧对齐）
  ③ 最新交易日 stock_daily.adj_factor 非空率 是否 ≥ 99%（全空段不再"空集通过"）

告警落点（用户偏好 B62-02：不上任何用户页面，只落 agent 侧日志）：
  - 写 data/dsde125/guard_log/guard_<日期>.json + guard_log/latest.json（最新快照）
  - 退出码（DS-DE-224 R-2 加固）：0=脚本正常完成（含 ALERT 告警，systemd 不标 failed）/
    1=脚本自身崩溃（比对无法完成，traceback 落 stdout）

用法：
  python scripts/dsde125_integrity_guard.py                 # 自检当日（生产库 mode=ro 读）
  python scripts/dsde125_integrity_guard.py --simulate-lag  # 模拟"因子表落后一天"场景（验收自证非恒真）
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROD = "data/fusiontrader.db"
RT = "data/store_sys_realtime.db"
GUARD_DIR = ROOT / "data" / "dsde125" / "guard_log"
NONNULL_RATE_MIN = 0.99


def _conn(path):
    return sqlite3.connect(f"file:{ROOT / path}?mode=ro", uri=True)


def snapshot(path="latest.json"):
    """供计划任务/agent 读取的最新快照（agent 侧，不上用户页面）"""
    GUARD_DIR.mkdir(parents=True, exist_ok=True)
    return GUARD_DIR / path


def run_check(prod_db, rt_db, simulate_lag=False):
    pc = _conn(prod_db)
    sd_max = pc.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
    af_max = pc.execute("SELECT MAX(trade_date) FROM stock_daily WHERE adj_factor IS NOT NULL").fetchone()[0]
    # 最新日 adj_factor 非空率（按最新交易日）
    tot, nn = pc.execute(
        "SELECT COUNT(*), SUM(CASE WHEN adj_factor IS NOT NULL THEN 1 ELSE 0 END) "
        "FROM stock_daily WHERE trade_date=?", (sd_max,)).fetchone()
    rate = (nn / tot) if tot else 0.0
    pc.close()

    if simulate_lag:
        # 验收自证场景：模拟"B 侧因子表落后一天"（用 11-19 而非 11-20 作为 B 侧 MAX）
        rt_max = None
        for d in [sd_max]:
            pass
        # 构造：把 B 侧 MAX 视为 sd_max 的前一交易日
        import sqlite3 as _s
        p2 = _s.connect(f"file:{ROOT / prod_db}?mode=ro", uri=True)
        prev_td = p2.execute(
            "SELECT MAX(trade_date) FROM stock_daily WHERE trade_date < ?", (sd_max,)).fetchone()[0]
        p2.close()
        rt_max = prev_td  # 故意让 B 侧落后一天 → 检查② 必报不一致
        checks = {
            "a_side_aligned": af_max == sd_max,
            "b_side_aligned": rt_max == sd_max,           # simulate: 落后 → False
            "nonnull_rate_ok": rate >= NONNULL_RATE_MIN,
        }
    else:
        rc = _conn(rt_db)
        rt_max = rc.execute("SELECT MAX(trade_date) FROM post_close_daily_factors").fetchone()[0]
        rc.close()
        checks = {
            "a_side_aligned": af_max == sd_max,
            "b_side_aligned": (rt_max == sd_max),
            "nonnull_rate_ok": rate >= NONNULL_RATE_MIN,
        }

    ok = all(checks.values())
    result = {
        "ran_at": datetime.now().isoformat(timespec="seconds"),
        "simulate_lag": simulate_lag,
        "prod_db": prod_db, "rt_db": rt_db,
        "stock_daily_max": sd_max, "adj_factor_nonnull_max": af_max,
        "rt_factor_max": rt_max, "nonnull_rate_latest": round(rate, 4),
        "nonnull_rate_min_required": NONNULL_RATE_MIN,
        "checks": checks, "status": "OK" if ok else "ALERT",
        "alerts": [k for k, v in checks.items() if not v],
        "sink": "data/dsde125/guard_log/ (agent 侧，不上用户页面; B62-02)",
    }
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prod-db", default=PROD)
    ap.add_argument("--rt-db", default=RT)
    ap.add_argument("--simulate-lag", action="store_true",
                    help="验收自证：模拟 B 侧因子表落后一天，脚本必须报出 b_side_aligned 不一致（证明非恒真）")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    # 【DS-DE-224 R-2 退出码语义加固】正常完成（OK/ALERT）= exit 0：告警仍写 guard_log/
    #   latest.json（不丢），systemd 不再标 failed；仅脚本自身崩溃（比对无法完成，
    #   如库文件不可达）= exit 1 + traceback。
    try:
        res = run_check(args.prod_db, args.rt_db, simulate_lag=args.simulate_lag)
        # 落 agent 侧日志
        day = datetime.now().strftime("%Y%m%d")
        logs = [snapshot(f"guard_{day}.json"), snapshot("latest.json")]
        for p in logs:
            p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)

    if not args.quiet:
        print(f"[integrity-guard] status={res['status']} "
              f"(A侧对齐={res['checks']['a_side_aligned']} B侧对齐={res['checks']['b_side_aligned']} "
              f"非空率={res['nonnull_rate_latest']}≥{NONNULL_RATE_MIN}={res['checks']['nonnull_rate_ok']}) "
              f"alerts={res['alerts']} simulate_lag={args.simulate_lag}")
        print(f"[sink] 已写 {list(logs)}")
    # 退出码：0=正常完成（含 ALERT 告警）/ 1=脚本崩溃（DS-DE-224 R-2）
    sys.exit(0)


if __name__ == "__main__":
    main()
