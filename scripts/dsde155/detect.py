# -*- coding: utf-8 -*-
"""DS-DE-155 · R-4 本地未更新检测提示模块（只读，不写库修复）。

每日运行（--once 触发）：
  1. 对比「本地产物最新日期」 vs 「库内对应表最新日期」 vs 「预期最新交易日」
  2. 落后则输出提示：哪类数据、本地最新、库内最新、与预期交易日差距、severity
  3. 同一天同一条提示去重（per_day_per_metric），避免告警轰炸
  4. 控制台 + 落日志双通道（data/dsde155/detect/detect_{ts}.json）

检测逻辑只读：本地文件 + 库只读 mode=ro；发现落后只提示，
入库更新由 R-1/R-2/R-3 的入库机制负责。

去重实现：data/monitor/last_alert/dsde155_{metric}_{date}.txt 文件存在则跳过（自然日去重）。
"""
import os
import json
import sqlite3
import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # 仓库根；2026-11-25 迁 Ubuntu 时由硬编码改为 __file__ 推导
os.chdir(ROOT)
sys = None
import sys as _sys
_sys.path.insert(0, str(ROOT))


def _load_trade_calendar(cfg: dict) -> list:
    p = Path(cfg["detect"]["trade_calendar_json"])
    data = json.loads(p.read_text(encoding="utf-8"))
    return data["trade_dates"]


def _lag_trading_days(latest: str, expected: str, trade_calendar: list) -> int:
    """latest < expected 时，统计两者之间（含 expected、不含 latest）的交易日数。
    若 latest 为空 → 整段 lag（从最早交易日到 expected）。"""
    if not latest:
        return len([d for d in trade_calendar if d <= expected])
    lag = 0
    for d in trade_calendar:
        if latest < d <= expected:
            lag += 1
    return lag


def _should_alert(metric: str, today: str, dedup_cfg: dict, out_dir: Path) -> bool:
    """按 dedup.scope 判同一天同一条提示是否已输出过（自然日去重）"""
    if not dedup_cfg.get("enabled", False):
        return True
    state_dir = Path(dedup_cfg.get("state_dir", "data/monitor/last_alert"))
    state_dir.mkdir(parents=True, exist_ok=True)
    marker = state_dir / f"dsde155_{metric}_{today}.txt"
    if marker.exists():
        return False
    marker.write_text(
        f"alerted_at={datetime.datetime.now().isoformat(timespec='seconds')}\n",
        encoding="utf-8")
    return True


def _severity_for(lag: int, cfg: dict) -> str:
    detect_cfg = cfg["detect"]
    critical = detect_cfg.get("critical_lag_trading_days", 3)
    warning = detect_cfg.get("warning_lag_trading_days", 1)
    if lag >= critical:
        return "critical"
    if lag >= warning:
        return "warning"
    return "info"


def _expected_trading_day(today: str, trade_calendar: list) -> str:
    """today 是交易日 → today；否则取最近一个 ≤today 的交易日（盘后检测口径）"""
    expected = None
    for d in reversed(trade_calendar):
        if d <= today:
            expected = d
            break
    return expected


def detect_all(cfg: dict, out_dir: Path, ts: str, today: str = None,
               trade_calendar: list = None,
               local_latest_map: dict = None,
               db_latest_map: dict = None) -> list:
    """统一检测入口：
    local_latest_map: {"daily": "2026-11-23", "minute_1m": "2026-11-22", ...}
    db_latest_map: {"stock_daily": "2026-11-20", "min_bar": None, ...}
    返回提示列表（每项含 metric/local_latest/db_latest/expected_date/lag_trading_days/severity/alerted）。
    """
    detect_cfg = cfg["detect"]
    dedup_cfg = detect_cfg.get("dedup", {})
    out_dir.mkdir(parents=True, exist_ok=True)
    today = today or datetime.date.today().isoformat()
    if trade_calendar is None:
        trade_calendar = _load_trade_calendar(cfg)
    expected = _expected_trading_day(today, trade_calendar)

    hints = []
    # 逐数据类检测
    checks = [
        # (metric, local_latest_map key, db_latest_map key, target_table_for_display)
        ("daily", "daily", "stock_daily", "stock_daily"),
        ("minute_1m", "minute_1m", "min_bar", "min_bar"),
        ("minute_5m", "minute_5m", "min_bar", "min_bar"),
    ]
    for metric, local_key, db_key, target in checks:
        local_latest = (local_latest_map or {}).get(local_key)
        db_latest = (db_latest_map or {}).get(db_key)
        # 滞后：以 local_latest 为基准（本地产物没更新到 expected）
        lag_local = _lag_trading_days(local_latest, expected, trade_calendar) if local_latest else \
            (len([d for d in trade_calendar if d <= expected]) if local_latest is not None else 0)
        # 库内滞后（库内比本地还旧）
        lag_db = _lag_trading_days(db_latest, expected, trade_calendar) if db_latest else \
            (len([d for d in trade_calendar if d <= expected]) if db_latest is not None else 0)
        lag = max(lag_local, lag_db)
        severity = _severity_for(lag, cfg)
        alerted = _should_alert(metric, today, dedup_cfg, out_dir)
        hint = {
            "metric": metric,
            "target_table": target,
            "local_latest": local_latest,
            "db_latest": db_latest,
            "expected_date": expected,
            "lag_trading_days": lag,
            "lag_local": lag_local,
            "lag_db": lag_db,
            "severity": severity,
            "alerted": alerted,
            "ts": ts,
        }
        hints.append(hint)
        if lag > 0 or severity != "info":
            mark = "ALERT" if alerted else "SUPPRESSED(已去重)"
            print(f"[R-4 检测] {metric}: 本地={local_latest} 库内={db_latest} 预期={expected} "
                  f"滞后={lag}交易日 severity={severity} {mark}")
        else:
            print(f"[R-4 检测] {metric}: 本地={local_latest} 库内={db_latest} 预期={expected} "
                  f"无滞后（info）")

    # 维度数据检测（R-3 检测-only 模式）
    dim_hints = []
    if cfg.get("dimension", {}).get("enabled"):
        try:
            from scripts.dsde155 import dimension_update
            dim_hints = dimension_update.detect_dimension(cfg, out_dir, ts)
        except Exception as e:
            print(f"[R-4 检测] 维度数据检测异常: {e}")
    hints.extend(dim_hints)

    # 落日志
    log_p = out_dir / f"detect_{ts}.json"
    log_p.write_text(json.dumps({"ts": ts, "today": today, "expected": expected,
                                 "hints": hints}, ensure_ascii=False, indent=2),
                     encoding="utf-8")
    print(f"[R-4 检测] 日志已落 {log_p}")
    return hints
