#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DEV-018 返工 · 心跳三态 + 交易时段判据 单测（mock systemctl，不依赖真实单元）

覆盖：
  T1 oneshot 首次触发未到（LastTrigger 空 + NextElapse 指向未来）→ INFO（非 CRITICAL）
  T2 oneshot 已过首触点仍未触发（LastTrigger 空 + NextElapse 空/已过）→ CRITICAL（真故障）
  T3 oneshot 已触发且在阈值内 → INFO
  T4 实时库交易时段无当日数据 → CRITICAL
  T5 实时库非交易时段无当日数据 → INFO

隔离：FT_TEST_DB 指向 /tmp 临时库；不污染 data/monitor/ 生产目录；只读探测。
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.monitor_tasks import SystemdUnitHeartbeatChecker, DataFreshnessChecker, StateManager

FT_TEST_DB = os.environ.get('FT_TEST_DB') or os.path.join(
    tempfile.gettempdir(), 'dsdev018_rework_test_realtime.db')
TMP = Path(tempfile.gettempdir()) / 'dsdev018_rework_selftest'
TMP.mkdir(parents=True, exist_ok=True)
PASS = 0
FAIL = 0


def check(name, cond, detail=''):
    global PASS, FAIL
    icon = '✅' if cond else '❌'
    print(f"  {icon} {name}" + (f" —— {detail}" if detail else ''))
    if cond:
        PASS += 1
    else:
        FAIL += 1


def _mk_checker(task_cfg_units, session=None):
    cfg = {'name': 'hb', 'type': 'systemd_unit_heartbeat',
           'params': {'units': task_cfg_units}}
    sm = StateManager(TMP)
    ck = SystemdUnitHeartbeatChecker('hb', cfg, sm)
    return ck


def test_t1_first_trigger_pending():
    """T1 oneshot 首次触发未到 → INFO（非 CRITICAL）"""
    print("=== T1: oneshot 首次触发未到（LastTrigger空 + NextElapse未来）→ INFO ===")
    future = (datetime.now() + timedelta(hours=7)).strftime('%a %Y-%m-%d %H:%M:%S CST')
    units = [{'name': 'fusiontrader-dsde116-sampler.service',
              'kind': 'oneshot', 'timer': 'fusiontrader-dsde116-sampler.timer',
              'warn_gap_hours': 8, 'crit_gap_hours': 40}]
    ck = _mk_checker(units)
    # mock is-enabled=enabled（已装）；show: [LastTriggerUSec空, NextElapseUSecRealtime未来]
    def fake_show(unit, props):
        vals = {'LastTriggerUSec': '', 'NextElapseUSecRealtime': future}
        return [vals.get(p, '') for p in props]
    with mock.patch.object(ck, '_is_installed', return_value=(True, 'enabled')), \
         mock.patch.object(ck, '_show', side_effect=fake_show):
        res = ck.check()
    r = res[0]
    check('已装 oneshot 首触未到判 INFO（非 CRITICAL）', r.level == 'info', f"level={r.level}")
    check('消息含"首次触发待定"', '首次触发待定' in r.message)
    check('消息含 NEXT 时刻', 'NEXT=' in r.message)
    check('passed=True（非故障）', r.passed is True)
    check('带 first_trigger_pending 标记', r.details.get('first_trigger_pending') is True)


def test_t2_past_first_trigger_no_fire():
    """T2 已过首触点仍未触发 → CRITICAL（真故障）"""
    print("=== T2: oneshot 已过首触点仍未触发（LastTrigger空 + NextElapse空）→ CRITICAL ===")
    units = [{'name': 'fusiontrader-dsde999-x.service',
              'kind': 'oneshot', 'timer': 'fusiontrader-dsde999-x.timer',
              'warn_gap_hours': 8, 'crit_gap_hours': 40}]
    ck = _mk_checker(units)

    def fake_show(unit, props):
        vals = {'LastTriggerUSec': '', 'NextElapseUSecRealtime': ''}
        return [vals.get(p, '') for p in props]

    with mock.patch.object(ck, '_is_installed', return_value=(True, 'enabled')), \
         mock.patch.object(ck, '_show', side_effect=fake_show):
        res = ck.check()
    r = res[0]
    check('已过首触点仍未触发判 CRITICAL', r.level == 'critical', f"level={r.level}")
    check('消息含"首触点已过"', '首触点已过' in r.message)
    check('passed=False（真故障）', r.passed is False)


def test_t3_oneshot_within_threshold():
    """T3 oneshot 已触发且在阈值内 → INFO"""
    print("=== T3: oneshot 已触发且在阈值内 → INFO ===")
    past = (datetime.now() - timedelta(hours=2)).strftime('%a %Y-%m-%d %H:%M:%S CST')
    units = [{'name': 'fusiontrader-dsde125-guard.service',
              'kind': 'oneshot', 'timer': 'fusiontrader-dsde125-guard.timer',
              'warn_gap_hours': 26, 'crit_gap_hours': 30}]
    ck = _mk_checker(units)

    def fake_show(unit, props):
        vals = {'LastTriggerUSec': past, 'NextElapseUSecRealtime': ''}
        return [vals.get(p, '') for p in props]

    with mock.patch.object(ck, '_is_installed', return_value=(True, 'enabled')), \
         mock.patch.object(ck, '_show', side_effect=fake_show):
        res = ck.check()
    r = res[0]
    check('已触发且在阈值内判 INFO', r.level == 'info', f"level={r.level}")
    check('消息含上次触发时刻', '上次触发=' in r.message)
    check('passed=True', r.passed is True)


def _mk_fresh(session_start, session_end, now_override=None):
    cfg = {'name': 'df', 'type': 'data_freshness',
           'params': {'realtime_heartbeat': {
               'db': FT_TEST_DB, 'table': 'realtime_daily_snapshot',
               'write_stale_minutes': 5}},
           'thresholds': {}}
    sm = StateManager(TMP)
    ck = DataFreshnessChecker('df', cfg, sm)
    return ck


def test_t4_t5_realtime_session():
    """T4/T5 实时库交易时段 vs 非交易时段判据"""
    print("=== T4/T5: 实时库交易时段 CRITICAL / 非交易时段 INFO ===")
    import sqlite3
    # 建临时实时库：latest trade_date=昨天（无当日）
    conn = sqlite3.connect(FT_TEST_DB)
    conn.execute("create table if not exists realtime_daily_snapshot"
                 "(code text, trade_date text, ingested_at text)")
    conn.execute("delete from realtime_daily_snapshot")
    yday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    conn.execute("insert into realtime_daily_snapshot values('sh.600000',?, '2026-11-25T14:00:00')",
                 (yday,))
    conn.commit()
    conn.close()

    # T4 交易时段（mock now=周三 10:00 → in_session=True）→ CRITICAL
    ck = _mk_fresh('09:25', '15:05')
    with mock.patch('scripts.monitor_tasks._is_trading_day', return_value=True), \
         mock.patch('scripts.monitor_tasks._in_session', return_value=True), \
         mock.patch('scripts.monitor_tasks.datetime') as mdt:
        mdt.now.return_value = datetime(2026, 11, 26, 10, 0, 0)
        mdt.side_effect = lambda *a, **k: datetime(*a, **k)
        mdt.strftime = datetime.strftime
        res = ck._realtime_heartbeat()
    r = res[0]
    check('T4 交易时段无当日数据 → CRITICAL', r.level == 'critical', f"level={r.level}")
    check('T4 消息含"交易时段无当日数据"', '交易时段无当日数据' in r.message)
    check('T4 passed=False', r.passed is False)

    # T5 非交易时段（mock now=周三 08:00 → in_session=False）→ INFO
    ck = _mk_fresh('09:25', '15:05')
    with mock.patch('scripts.monitor_tasks._is_trading_day', return_value=True), \
         mock.patch('scripts.monitor_tasks._in_session', return_value=False), \
         mock.patch('scripts.monitor_tasks.datetime') as mdt:
        mdt.now.return_value = datetime(2026, 11, 26, 8, 0, 0)
        mdt.side_effect = lambda *a, **k: datetime(*a, **k)
        mdt.strftime = datetime.strftime
        res = ck._realtime_heartbeat()
    r = res[0]
    check('T5 非交易时段无当日数据 → INFO', r.level == 'info', f"level={r.level}")
    check('T5 消息含"非交易时段"', '非交易时段' in r.message)
    check('T5 passed=True（非故障）', r.passed is True)


def main():
    print("=== DS-DEV-018 返工单测：心跳三态 + 交易时段判据 ===")
    test_t1_first_trigger_pending()
    test_t2_past_first_trigger_no_fire()
    test_t3_oneshot_within_threshold()
    test_t4_t5_realtime_session()
    print("==================================================")
    print(f"结果: {'✅' if FAIL == 0 else '❌'} {PASS} 通过 | ❌ {FAIL} 失败")
    print("==================================================")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == '__main__':
    main()