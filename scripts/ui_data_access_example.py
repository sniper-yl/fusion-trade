#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
FusionTrader UI 数据接入示例脚本（DS-DE-078 产出）

用途：
- 验证 `data/fusiontrader.db` 只读连接与关键表可查性
- 输出前端可直接解析的 JSON（含元数据、采样数据、可用性标记）
- 实践 `docs/ui_data_access.md` 中的采样查询与不可用数据标注

运行：
    python scripts/ui_data_access_example.py

要求：
- 仅读生产库 `mode=ro`，不写库、不改 src/、不触 OOS
- 分钟线 5m、admission=pending/rejected 数据一律标「不可用」
"""

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

DB_PATH = Path(r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db")


def ro_conn() -> sqlite3.Connection:
    """生产库只读连接（mode=ro + query_only=1）"""
    uri = f"file:{DB_PATH}?mode=ro&cache=shared"
    conn = sqlite3.connect(uri, uri=True, timeout=30)
    conn.execute("PRAGMA query_only=1")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.row_factory = sqlite3.Row
    return conn


def fetch_one(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> Optional[Dict]:
    cur = conn.execute(sql, params)
    row = cur.fetchone()
    return dict(row) if row else None


def fetch_all(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> List[Dict]:
    cur = conn.execute(sql, params)
    return [dict(r) for r in cur.fetchall()]


def table_exists(conn: sqlite3.Connection, name: str) -> bool:
    return fetch_one(conn, "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)) is not None


def get_registry_status(conn: sqlite3.Connection) -> Dict[str, str]:
    """读取 data_source_registry 的 quality_status 映射"""
    rows = fetch_all(conn, "SELECT name, quality_status FROM data_source_registry")
    return {r["name"]: r["quality_status"] for r in rows}


def check_table_availability(conn: sqlite3.Connection, registry: Dict[str, str], table: str) -> Dict[str, Any]:
    """根据 registry 判断表可用性（与 docs/ui_data_access.md 保持一致）"""
    # 映射表名到 registry key
    mapping = {
        "stock_daily": "stock_daily",
        "daily_market_cap": "daily_market_cap",
        "trade_calendar": "trade_calendar",
        "stock_meta": "stock_meta",
        "share_capital": "share_capital",
        "stock_st_history": "stock_st_history",
        "stock_st_period": "stock_st_period",
        "universe_snapshot": "universe_snapshot",
        "stock_industry": "DA-CMN-09",
        "industry_tree": "DA-CMN-09",
        "zs_index": "DA-CMN-09",
        "concept_block": "DA-CMN-12",
        "concept_membership": "DA-CMN-12",
        "stock_lhb_detail": None,  # 已落库无 registry 条目，直接按文档可用
        "signals": None,           # 演示数据，文档列为可用
        "selection_results": None, # 演示数据，文档列为可用
    }
    key = mapping.get(table)
    # 明确可用但无 registry key 的表
    if key is None and table in ("stock_lhb_detail", "signals", "selection_results"):
        return {"available": True, "status": "documented"}
    if key is None:
        return {"available": False, "reason": "不在 UI 数据面清单"}
    if key not in registry:
        return {"available": False, "reason": f"registry 无对应条目 {key}"}
    status = registry[key]
    if status in ("ok", "admission: admitted", "admission: system_only"):
        if status == "admission: system_only" and key in ("DA-CMN-09", "DA-CMN-12"):
            return {"available": True, "status": status, "restriction": "仅当前快照，禁历史回测（L23 前视）"}
        return {"available": True, "status": status}
    if status in ("admission: pending", "declared_unverified"):
        return {"available": False, "status": status, "reason": f"{status}，不可在 UI 展示"}
    return {"available": False, "status": status, "reason": f"未知状态 {status}"}


def sample_stock_daily(conn: sqlite3.Connection, code: str = "sz.000001", limit: int = 20) -> List[Dict]:
    return fetch_all(conn, """
        SELECT trade_date, open, high, low, close, volume, amount, source
        FROM stock_daily WHERE code = ? ORDER BY trade_date DESC LIMIT ?
    """, (code, limit))


def sample_daily_market_cap(conn: sqlite3.Connection, code: str = "sz.000001", limit: int = 20) -> List[Dict]:
    return fetch_all(conn, """
        SELECT trade_date, circulating_mv, source_tag
        FROM daily_market_cap WHERE code = ? ORDER BY trade_date DESC LIMIT ?
    """, (code, limit))


def sample_universe_latest(conn: sqlite3.Connection, limit: int = 50) -> List[Dict]:
    # 取最新一期 rebalance_date
    latest = fetch_one(conn, "SELECT MAX(rebalance_date) AS d FROM universe_snapshot")
    if not latest or not latest["d"]:
        return []
    return fetch_all(conn, """
        SELECT u.code, m.name, u.included, u.exclude_reason, u.circulating_mv_at_screen, u.rule_version
        FROM universe_snapshot u
        JOIN stock_meta m ON u.code = m.code
        WHERE u.rebalance_date = ? AND u.included = 1
        ORDER BY u.circulating_mv_at_screen DESC LIMIT ?
    """, (latest["d"], limit))


def sample_lhb_detail(conn: sqlite3.Connection, code: str = "sz.000001", limit: int = 5) -> List[Dict]:
    return fetch_all(conn, """
        SELECT trade_date, reason, close, pct_chg, net_buy_amt, net_buy_ratio, as_of
        FROM stock_lhb_detail WHERE code = ? ORDER BY trade_date DESC LIMIT ?
    """, (code, limit))


def sample_industry_current(conn: sqlite3.Connection, limit: int = 20) -> List[Dict]:
    return fetch_all(conn, """
        SELECT i.code, m.name, i.sw_l1, i.sw_l2, i.sw_l3, i.source_tag
        FROM stock_industry i
        JOIN stock_meta m ON i.code = m.code
        WHERE m.status = '正常' AND i.source_tag = 'tdx_local'
        LIMIT ?
    """, (limit,))


def sample_concept_current(conn: sqlite3.Connection, limit: int = 20) -> List[Dict]:
    return fetch_all(conn, """
        SELECT c.code, m.name, b.block_name, b.snapshot_date
        FROM concept_membership c
        JOIN concept_block b ON c.block_code = b.block_code
        JOIN stock_meta m ON c.code = m.code
        WHERE b.snapshot_date = '2026-11-11' AND m.status = '正常'
        LIMIT ?
    """, (limit,))


def sample_signals(conn: sqlite3.Connection, limit: int = 10) -> List[Dict]:
    return fetch_all(conn, "SELECT * FROM signals ORDER BY ts DESC LIMIT ?", (limit,))


def sample_selection(conn: sqlite3.Connection, limit: int = 10) -> List[Dict]:
    return fetch_all(conn, "SELECT * FROM selection_results ORDER BY ts DESC LIMIT ?", (limit,))


def get_table_rowcount(conn: sqlite3.Connection, table: str) -> int:
    if not table_exists(conn, table):
        return 0
    return fetch_one(conn, f'SELECT COUNT(*) AS n FROM "{table}"')["n"]


def main() -> int:
    print(f"[UI Data Access] 连接生产库: {DB_PATH} (mode=ro)")
    conn = ro_conn()
    try:
        registry = get_registry_status(conn)
        print(f"[UI Data Access] Registry 条目数: {len(registry)}")

        # 1. 可用性检查
        tables_to_check = [
            "stock_daily", "daily_market_cap", "trade_calendar", "stock_meta",
            "share_capital", "stock_st_history", "stock_st_period",
            "universe_snapshot", "stock_industry", "industry_tree", "zs_index",
            "concept_block", "concept_membership", "stock_lhb_detail",
            "signals", "selection_results"
        ]
        availability = {}
        for t in tables_to_check:
            avail = check_table_availability(conn, registry, t)
            avail["rowcount"] = get_table_rowcount(conn, t) if table_exists(conn, t) else 0
            availability[t] = avail
            mark = "✅" if avail.get("available") else "❌"
            print(f"  {mark} {t}: {avail}")

        # 2. 采样数据
        samples = {
            "stock_daily": sample_stock_daily(conn),
            "daily_market_cap": sample_daily_market_cap(conn),
            "universe_snapshot_latest": sample_universe_latest(conn),
            "stock_lhb_detail": sample_lhb_detail(conn),
            "stock_industry_current": sample_industry_current(conn),
            "concept_membership_current": sample_concept_current(conn),
            "signals": sample_signals(conn),
            "selection_results": sample_selection(conn),
        }

        # 3. 不可用数据标注（显式列出）
        unavailable = {
            "minute_5m": {"available": False, "reason": "未入生产库（注册表无 5m 表），DA-STR-06 partial 未准入"},
            "DA-CMN-14-validation": {"available": False, "reason": "admission: pending（单源、待第二数值源），业绩预告"},
            "DA-CMN-17-validation": {"available": False, "reason": "admission: pending（单源、待第二数值源），回购明细"},
            "DATA-033_to_038": {"available": False, "reason": "declared_unverified（候选源、未实测验证）"},
            "baostock_core": {"available": False, "reason": "declared_unverified（核心源、未实测验证）"},
            "factor_validation_results": {"available": False, "reason": "策略线验证中间产物，非 UI 展示层"},
            "quality_ledger": {"available": False, "reason": "内部质量台账"},
            "dirty_data_ledger": {"available": False, "reason": "内部脏数据台账"},
            "backtest_results": {"available": False, "reason": "回测内部记录，含 OOS 封存区（2026-11-06 后）"},
            "backtest_trades": {"available": False, "reason": "回测内部记录"},
            "backtest_unfilled": {"available": False, "reason": "回测内部记录"},
            "trade_log": {"available": False, "reason": "实盘/模拟内部记录"},
            "trade_abandoned": {"available": False, "reason": "放弃票记录"},
            "position_snapshot": {"available": False, "reason": "持仓快照内部记录"},
            "custom_factor_registry": {"available": False, "reason": "空表/策略线内部"},
            "strategy_iteration_count": {"available": False, "reason": "策略线内部"},
            "etl_state": {"available": False, "reason": "运维状态表"},
            "stock_lhb_seat": {"available": False, "reason": "当前为空表，保留结构"},
            "stock_lhb_hm_map": {"available": False, "reason": "当前为空表，保留结构"},
            "stock_lhb_seat_alias": {"available": False, "reason": "当前为空表，保留结构"},
        }

        # 4. OOS 封存边界提示
        oos_notice = {
            "cutoff_date": "2026-11-06",
            "description": "2026-11-06 之后为样本外封存区，严禁用于训练/调参/因子筛选/展示为验证通过依据",
            "ui_hint": "若前端展示回测区间，必须在界面明示「2026-11-06 后为样本外封存区，数字仅供参考，不构成验证结论」"
        }

        # 5. 组装输出
        output = {
            "meta": {
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "db_path": str(DB_PATH),
                "connection_mode": "ro",
                "doc_ref": "docs/ui_data_access.md",
                "task_id": "DS-DE-078",
                "version": "1.0"
            },
            "availability": availability,
            "samples": samples,
            "unavailable_explicit": unavailable,
            "oos_boundary": oos_notice,
            "three_fields": {
                "data_caliber_declaration": "本轮未动任何清洗/填充逻辑，仅读生产库，产出文档与示例脚本，符合 R1。",
                "indicator_source_declaration": "本轮未动任何指标计算，不涉及盘后/实时管线指标同步，符合 R4。",
                "unfilled_record": "本任务为只读文档/脚本产出，不涉及回测/信号/交易执行，无未成交记录。"
            }
        }

        # 输出 JSON（标准输出，供前端/管道直接消费）
        json.dump(output, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
        print()  # 末尾换行
        return 0

    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())