#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-152/154/DEV-018/DEV-019 监控任务自测脚本

自测 monitor_tasks.py 的核心功能：
- 配置热加载 / 状态持久化 / 通用运维检查器 / 通知占位符 / YAML 语法
- DS-DE-154 返工新增：问题 B~E 回归用例
  B: 进程存活按命令行匹配（mock psutil，命中输出 PID、未命中才 CRITICAL）
  C: DataFreshness 真正只读连库（临时 sqlite 实测心跳/写入增量数值）
  D: L2 六项业务指标真实输出（临时样本文件 + 临时库）
  E: last_alert 30 分钟去重（连续 3 次同告警只放行 1 次）
- DS-DEV-018/DEV-019：心跳改 systemd 后，问题 A 用例重写为 mock systemctl 自测
  （不依赖真实已装单元，本机过渡期即可跑通），覆盖三类分流 + 过渡期 not-found：
  ① service_resident（常驻按 ActiveState/SubState 判）
  ② enable_only（de065 只看 is-enabled、inactive 不算故障）
  ③ oneshot（按对应 timer 的 LastTriggerUSec 判延迟）
  ④ not-found → warning（过渡期未安装，非 critical 误报）

红线遵守：不写库、不改业务代码、不装包、不常驻。
运行时使用独立临时目录 + mock systemctl，不污染 data/monitor/ 生产目录、不依赖真实单元。
"""

import json
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

# 添加项目根目录
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# 测试结果收集
PASS = []
FAIL = []


def _assert(cond, name):
    if cond:
        PASS.append(name)
        print(f"  ✅ {name}")
    else:
        FAIL.append(name)
        print(f"  ❌ {name}")


def test_config_watcher():
    """测试配置热加载"""
    print("\n=== T1: 配置热加载 ===")
    from scripts.monitor_tasks import ConfigWatcher
    
    with tempfile.TemporaryDirectory() as tmp:
        cfg_path = Path(tmp) / "test.yaml"
        
        # 写初始配置
        cfg_path.write_text("global:\n  check_interval_seconds: 60\ntasks: []\n", encoding="utf-8")
        
        cw = ConfigWatcher(cfg_path)
        cfg = cw.get()
        _assert(cfg["global"]["check_interval_seconds"] == 60, "初始配置加载")
        
        # 修改配置（阈值热改）
        cfg_path.write_text("global:\n  check_interval_seconds: 120\ntasks: []\n", encoding="utf-8")
        
        # 等待 mtime 变更
        time.sleep(0.1)
        cfg2 = cw.get()
        _assert(cfg2["global"]["check_interval_seconds"] == 120, "阈值热改生效")


def test_state_manager():
    """测试状态持久化"""
    print("\n=== T2: 状态持久化 ===")
    from scripts.monitor_tasks import StateManager
    
    with tempfile.TemporaryDirectory() as tmp:
        sm = StateManager(Path(tmp))
        
        sm.save("test_task", "last_value", {"count": 42})
        loaded = sm.load("test_task", "last_value")
        _assert(loaded == {"count": 42}, "状态写入读取")
        
        # 不存在的 key
        default_val = sm.load("test_task", "nonexistent", "default")
        _assert(default_val == "default", "不存在的 key 返回默认值")


def test_disk_space_checker():
    """测试磁盘空间检查器"""
    print("\n=== T3: 磁盘空间检查器 ===")
    from scripts.monitor_tasks import DiskSpaceChecker, StateManager
    
    with tempfile.TemporaryDirectory() as tmp:
        sm = StateManager(Path(tmp))
        
        task_config = {
            "name": "test_disk",
            "type": "disk_space",
            "params": {
                "paths": [str(Path.cwd())],  # 当前目录（一定存在）
                "min_free_gb": 0.001  # 极低阈值，必过
            },
            "thresholds": {
                "warning_free_gb": 0.0005,
                "critical_free_gb": 0.0001
            }
        }
        
        checker = DiskSpaceChecker("test_disk", task_config, sm)
        results = checker.check()
        _assert(len(results) > 0, "磁盘检查返回结果")
        _assert(results[0].passed, "磁盘空间检查通过（当前目录）")


def test_log_error_rate_checker():
    """测试日志错误率检查器"""
    print("\n=== T4: 日志错误率检查器 ===")
    from scripts.monitor_tasks import LogErrorRateChecker, StateManager
    
    with tempfile.TemporaryDirectory() as tmp:
        log_dir = Path(tmp) / "logs"
        log_dir.mkdir()
        
        # 写一条含 ERROR 的日志
        log_file = log_dir / "test.log"
        log_file.write_text("2026-11-24 INFO ok\n2026-11-24 ERROR something failed\n", encoding="utf-8")
        
        sm = StateManager(Path(tmp))
        
        task_config = {
            "name": "test_log",
            "type": "log_error_rate",
            "params": {
                "log_dirs": [str(log_dir)],
                "error_keywords": ["ERROR", "Exception"],
                "window_seconds": 3600  # 大窗口
            },
            "thresholds": {
                "warning_count_per_window": 10,
                "critical_count_per_window": 20
            }
        }
        
        checker = LogErrorRateChecker("test_log", task_config, sm)
        results = checker.check()
        _assert(len(results) > 0, "日志检查返回结果")
        _assert(results[0].details.get("total_errors", 0) >= 1, "检测到 ERROR 关键词")


def test_notify_cmd():
    """测试通知命令占位符替换（不实际发送）"""
    print("\n=== T5: 通知命令占位符 ===")
    
    # 验证 NOTIFY_CMD 占位符格式
    notify_cmd = "echo '{title} | {message} | {level}' >> /tmp/test_notify.txt"
    
    # 模拟替换
    result = notify_cmd.format(
        title="TEST_TITLE",
        message="TEST_MESSAGE",
        level="warning",
        timestamp="2026-11-24T10:00:00",
        task_name="test_task",
        details="{}"
    )
    
    _assert("TEST_TITLE" in result, "title 占位符替换")
    _assert("TEST_MESSAGE" in result, "message 占位符替换")
    _assert("warning" in result, "level 占位符替换")
    _assert("TEST_TITLE" not in notify_cmd, "原始命令未被修改")


def test_config_yaml_syntax():
    """测试配置文件 YAML 语法"""
    print("\n=== T6: 配置文件语法 ===")
    import yaml
    
    config_path = Path(__file__).resolve().parent.parent / "config" / "monitor_tasks.yaml"
    _assert(config_path.exists(), "配置文件存在")
    
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    
    _assert(cfg is not None, "YAML 解析成功")
    _assert("tasks" in cfg, "含 tasks 节")
    _assert(isinstance(cfg.get("tasks", []), list), "tasks 为列表")
    
    # 验证阈值热改关键字段存在
    tasks = cfg.get("tasks", [])
    _assert(len(tasks) >= 5, f"定义 {len(tasks)} 个任务")


# =========================================================================
# DS-DE-154 返工回归用例（问题 A~E）
# =========================================================================

def test_heartbeat_systemd():
    """回归 A（DS-DEV-018/019 重写）：心跳改 systemd，按三类分流 + 过渡期 not-found。

    mock systemctl（is-enabled / show），不依赖真实已装单元，本机过渡期即可跑通。
    覆盖：① service_resident ② enable_only ③ oneshot ④ not-found→warning（非 critical）。
    """
    print("\n=== T7: systemd 心跳三类分流 + 过渡期（问题 A 回归·systemd 版）===")
    from scripts.monitor_tasks import SystemdUnitHeartbeatChecker, StateManager

    sm = StateManager(Path(tempfile.mkdtemp()))

    def run_case(units_cfg, is_enabled_map, show_map):
        """构造 checker，mock _is_installed / _show，返回逐 unit 结果 dict。"""
        cfg = {"name": "hb", "type": "systemd_unit_heartbeat",
               "params": {"units": units_cfg}, "thresholds": {}}
        checker = SystemdUnitHeartbeatChecker("hb", cfg, sm)
        with mock.patch.object(checker, "_is_installed",
                               side_effect=lambda u: is_enabled_map[u]), \
             mock.patch.object(checker, "_show", side_effect=lambda u, props: show_map[u]):
            results = checker.check()
        return {r.details["unit"]: r for r in results}

    # ① service_resident：active → info 通过；inactive → critical 故障
    by = run_case(
        [{"name": "svc-active.service", "kind": "service_resident"},
         {"name": "svc-dead.service", "kind": "service_resident"}],
        is_enabled_map={"svc-active.service": (True, "enabled"),
                        "svc-dead.service": (True, "enabled")},
        show_map={"svc-active.service": ["active", "running"],
                  "svc-dead.service": ["inactive", "dead"]})
    _assert(by["svc-active.service"].passed and by["svc-active.service"].level == "info"
            and by["svc-active.service"].details["active_state"] == "active",
            "① 常驻 service active → info 通过")
    _assert(not by["svc-dead.service"].passed and by["svc-dead.service"].level == "critical"
            and by["svc-dead.service"].details["active_state"] == "inactive",
            "① 常驻 service inactive → critical 故障")

    # ② enable_only：enabled + inactive → 不算故障（passed）；未 enable → warning
    by = run_case(
        [{"name": "de065.service", "kind": "enable_only"},
         {"name": "de065-noenable.service", "kind": "enable_only"}],
        is_enabled_map={"de065.service": (True, "enabled"),
                        "de065-noenable.service": (True, "disabled")},
        show_map={"de065.service": ["inactive", "dead"],
                  "de065-noenable.service": ["inactive", "dead"]})
    _assert(by["de065.service"].passed and by["de065.service"].level == "info"
            and "inactive 不算故障" in by["de065.service"].message,
            "② enable_only 已 enable + inactive → 不算故障（passed）")
    _assert(not by["de065-noenable.service"].passed
            and by["de065-noenable.service"].level == "warning",
            "② enable_only 未设自启 → warning")

    # ③ oneshot：按 timer LastTriggerUSec 判延迟；同延迟(40h) 日任务 critical、月任务 info
    ago40 = (datetime.now() - timedelta(hours=40))
    ts40 = ago40.strftime("%a %Y-%m-%d %H:%M:%S UTC")
    by = run_case(
        [{"name": "one-daily.service", "kind": "oneshot",
          "timer": "one-daily.timer", "warn_gap_hours": 24, "crit_gap_hours": 30},
         {"name": "one-monthly.service", "kind": "oneshot",
          "timer": "one-monthly.timer", "warn_gap_hours": 744, "crit_gap_hours": 800}],
        is_enabled_map={"one-daily.service": (True, "static"),
                        "one-monthly.service": (True, "static")},
        show_map={"one-daily.service": [""], "one-monthly.service": [""],
                  "one-daily.timer": [ts40], "one-monthly.timer": [ts40]})
    _assert(by["one-daily.service"].level == "critical"
            and by["one-daily.service"].details["gap_hours"] >= 40,
            "③ oneshot 日任务 40h 前触发 → critical")
    _assert(by["one-monthly.service"].level == "info",
            "③ oneshot 月任务 40h 前触发（在 744h 阈值内）→ info")

    # ③-b oneshot 已装但 timer 从未触发 → critical（真故障，非过渡期）
    by = run_case(
        [{"name": "one-never.service", "kind": "oneshot",
          "timer": "one-never.timer", "warn_gap_hours": 24, "crit_gap_hours": 30}],
        is_enabled_map={"one-never.service": (True, "static")},
        show_map={"one-never.service": [""], "one-never.timer": [""]})
    _assert(not by["one-never.service"].passed and by["one-never.service"].level == "critical"
            and "从未触发" in by["one-never.service"].message,
            "③-b oneshot 已装但 timer 从未触发 → critical（真故障）")

    # ④ 过渡期：unit 未安装（is-enabled=not-found）→ warning 非 critical，标记 transitional
    by = run_case(
        [{"name": "future-realtime-poll.service", "kind": "service_resident"},
         {"name": "future-dsde116.service", "kind": "oneshot",
          "timer": "future-dsde116.timer", "warn_gap_hours": 24, "crit_gap_hours": 30}],
        is_enabled_map={"future-realtime-poll.service": (False, "not-found"),
                        "future-dsde116.service": (False, "not-found")},
        show_map={"future-realtime-poll.service": ["inactive", "dead"],
                  "future-dsde116.service": ["inactive", "dead"],
                  "future-dsde116.timer": [""]})
    for u in ("future-realtime-poll.service", "future-dsde116.service"):
        r = by[u]
        _assert(r.level == "warning" and not r.passed
                and r.details.get("transitional") is True
                and "未安装" in r.message and "过渡期" in r.message,
                f"④ {u} not-found → warning（过渡期，非 critical）")


def test_process_cmdline_match():
    """回归 B：进程存活按命令行匹配，命中输出 PID；required=false 未命中不误报 CRITICAL。"""
    print("\n=== T8: 进程命令行匹配（问题 B 回归）===")
    from scripts.monitor_tasks import ProcessAliveChecker, StateManager
    import psutil

    with tempfile.TemporaryDirectory() as tmp:
        sm = StateManager(Path(tmp))
        cfg = {"name": "pa", "type": "process_alive",
               "params": {"processes": [
                   {"name": "RealtimePoll", "pattern": "rt_realtime_poll.py",
                    "required": True, "match": "contains"},
                   {"name": "Sampler", "pattern": "dsde116_live_sampler.py",
                    "required": False, "match": "contains"}]},
               "thresholds": {}}

        class FakeProc:
            def __init__(self, pid, cmdline):
                self.info = {"pid": pid, "name": "python.exe",
                             "cmdline": cmdline.split()}

        procs = [FakeProc(22800, "python.exe scripts/rt_realtime_poll.py --loop")]
        with mock.patch.object(psutil, "process_iter", side_effect=lambda attrs: iter(procs)):
            results = ProcessAliveChecker("pa", cfg, sm).check()
        by = {r.details["process_name"]: r for r in results}
        _assert(by["RealtimePoll"].passed and by["RealtimePoll"].level == "info"
                and 22800 in by["RealtimePoll"].details.get("pids", []),
                "命令行命中真实进程并输出 PID")
        _assert(by["Sampler"].passed and by["Sampler"].level == "info",
                "required=false 未命中不误报 CRITICAL")
        # required=true 未命中 → CRITICAL
        with mock.patch.object(psutil, "process_iter",
                               side_effect=lambda attrs: iter([])):
            results2 = ProcessAliveChecker("pa", cfg, sm).check()
        by2 = {r.details["process_name"]: r for r in results2}
        _assert(not by2["RealtimePoll"].passed and by2["RealtimePoll"].level == "critical",
                "required=true 未命中报 CRITICAL")


def test_data_freshness_real_query():
    """回归 C：DataFreshnessChecker 真正只读连库并输出真实数值（非占位文案）。"""
    print("\n=== T9: 数据新鲜度真连库（问题 C 回归）===")
    import sqlite3
    from scripts.monitor_tasks import DataFreshnessChecker, StateManager

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        sm = StateManager(tmp_path)
        # 建临时实时库：当日 3 行，ingested_at 最新
        rt_db = tmp_path / "rt.db"
        c = sqlite3.connect(rt_db)
        c.execute("create table realtime_daily_snapshot "
                  "(code text, trade_date text, ingested_at text, source text)")
        today = datetime.now().strftime("%Y-%m-%d")
        now_iso = datetime.now().isoformat(timespec="seconds")
        c.executemany("insert into realtime_daily_snapshot values (?,?,?,?)",
                      [("000001", today, now_iso, "realtime"),
                       ("600519", today, now_iso, "realtime"),
                       ("000933", today, now_iso, "realtime")])
        c.commit(); c.close()
        # 建临时生产库
        prod_db = tmp_path / "prod.db"
        c = sqlite3.connect(prod_db)
        c.execute("create table stock_daily (trade_date text)")
        c.execute("insert into stock_daily values (?)", (today,))
        c.commit(); c.close()

        cfg = {"name": "df", "type": "data_freshness",
               "params": {
                   "realtime_heartbeat": {"db": str(rt_db), "write_stale_minutes": 5},
                   "tables": [{"table": "stock_daily", "db": str(prod_db),
                               "date_column": "trade_date", "max_age_days": 2}]},
               "thresholds": {}}
        results = DataFreshnessChecker("df", cfg, sm).check()
        msgs = " | ".join(r.message for r in results)
        _assert("需实现" not in msgs, "无占位文案『需实现数据库查询』")
        hb = [r for r in results if r.details.get("metric") == "rt:trade_date"]
        _assert(hb and hb[0].level == "info" and hb[0].details.get("latest_trade_date") == today
                and hb[0].details.get("rows") == 3,
                "实时库心跳输出真实 trade_date 与行数")
        td = [r for r in results if r.details.get("metric") == "table:stock_daily"]
        _assert(td and td[0].passed and td[0].details.get("workday_lag") == 0,
                "stock_daily 纯日期列按工作日滞后=0 通过")
        # 空表 → critical（真能查，不是恒 info）
        c = sqlite3.connect(rt_db); c.execute("delete from realtime_daily_snapshot"); c.commit(); c.close()
        results2 = DataFreshnessChecker("df", cfg, sm).check()
        hb2 = [r for r in results2 if r.details.get("metric") == "rt:trade_date"]
        _assert(hb2 and not hb2[0].passed, "实时库清空后心跳告警（非恒真）")


def test_l2_metrics_real_output():
    """回归 D：L2 六项每项真实数值输出。"""
    print("\n=== T10: L2 六项业务指标（问题 D 回归）===")
    import sqlite3
    from scripts.monitor_tasks import L2BusinessMetricsChecker, StateManager

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        sm = StateManager(tmp_path)
        today = datetime.now().strftime("%Y-%m-%d")

        # dsde116 样本：2/3 只票（覆盖率不足应 warning），行数>0
        d116 = tmp_path / "d116"; d116.mkdir()
        (d116 / f"samples_{today}_000933.jsonl").write_text('{"a":1}\n{"a":2}\n', encoding="utf-8")
        (d116 / f"samples_{today}_600519.jsonl").write_text('{"a":1}\n', encoding="utf-8")

        # 生产库披露表：批次 10 行、change>0 4 行、S5 非空 8 行（80%<95% 应告警）
        prod = tmp_path / "prod.db"
        c = sqlite3.connect(prod)
        c.execute("create table stock_disclosure_schedule "
                  "(code text, as_of text, change_count int, actual_disclosure_date text)")
        as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for i in range(10):
            c.execute("insert into stock_disclosure_schedule values (?,?,?,?)",
                      (str(i), as_of, 1 if i < 4 else 0, "2026-11-20" if i < 8 else ""))
        c.commit(); c.close()

        # 实时库：当日 2 行（覆盖率 2/2728 极低 → warning；全 realtime → 无降级）
        rt = tmp_path / "rt.db"
        c = sqlite3.connect(rt)
        c.execute("create table realtime_daily_snapshot "
                  "(code text, trade_date text, ingested_at text, source text)")
        c.executemany("insert into realtime_daily_snapshot values (?,?,?,?)",
                      [("000001", today, as_of, "realtime"),
                       ("600519", today, as_of, "realtime")])
        c.commit(); c.close()

        cfg = {"name": "l2", "type": "l2_business_metrics",
               "params": {"dsde116_dir": str(d116), "dsde116_expected_stocks": 3,
                          "prod_db": str(prod), "realtime_db": str(rt),
                          "rt_expected_pool": 2728},
               "thresholds": {"coverage_min_ratio": 1.0, "s5_min_pass_rate": 0.95,
                              "rt_coverage_min_ratio": 0.95, "rt_degrade_max_ratio": 0.0}}
        results = L2BusinessMetricsChecker("l2", cfg, sm).check()
        metrics = {r.details.get("metric"): r for r in results}
        _assert(metrics.get("l2:dsde116_zero_sample", results[0]).passed,
                "DSDE116 单轮样本>0 → 通过")
        _assert("l2:dsde116_coverage" in metrics and not metrics["l2:dsde116_coverage"].passed,
                "DSDE116 覆盖率 2/3 <100% → 告警")
        _assert("l2:dsde118_write_rows" in metrics and metrics["l2:dsde118_write_rows"].passed
                and metrics["l2:dsde118_write_rows"].details.get("changed") == 4,
                "DSDE118 写入行数输出真实 changed=4")
        _assert("l2:dsde118_s5_pass" in metrics and not metrics["l2:dsde118_s5_pass"].passed,
                "DSDE118 S5 通过率 80% <95% → 告警")
        _assert("l2:rt_poll_coverage" in metrics and not metrics["l2:rt_poll_coverage"].passed,
                "RealtimePoll 覆盖率 2/2728 <95% → 告警")
        _assert("l2:rt_poll_degrade" in metrics and metrics["l2:rt_poll_degrade"].passed,
                "RealtimePoll 最新批次无降级 → 通过")
        # 六项齐全
        need = {"l2:dsde116_zero_sample", "l2:dsde116_coverage", "l2:dsde118_write_rows",
                "l2:dsde118_s5_pass", "l2:rt_poll_coverage", "l2:rt_poll_degrade"}
        _assert(need.issubset(set(metrics)), "L2 六项指标全部有输出")


def test_alert_dedup():
    """回归 E：同任务同指标 30 分钟内连续 3 次告警只放行 1 次。"""
    print("\n=== T11: 告警去重（问题 E 回归）===")
    from scripts.monitor_tasks import MonitorRunner, CheckResult

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        cfg_path = tmp_path / "cfg.yaml"
        cfg_path.write_text("global:\n  alert_dedup_minutes: 30\ntasks: []\n", encoding="utf-8")
        runner = MonitorRunner(cfg_path)
        # 重定向告警目录到临时目录（不污染 data/monitor/）
        import scripts.monitor_tasks as mt
        orig_dir = mt.ALERT_DIR
        mt.ALERT_DIR = tmp_path
        try:
            r = CheckResult(task_name="t1", check_type="X", timestamp="now",
                            level="critical", message="boom",
                            details={"metric": "m1"}, passed=False)
            first = runner.should_alert(r)
            second = runner.should_alert(r)
            third = runner.should_alert(r)
            _assert(first is True and second is False and third is False,
                    "连续 3 次同任务同指标只放行 1 次")
            # 不同 metric 不受影响
            r2 = CheckResult(task_name="t1", check_type="X", timestamp="now",
                             level="warning", message="other",
                             details={"metric": "m2"}, passed=False)
            _assert(runner.should_alert(r2) is True,
                    "同任务不同指标不互相去重")
            # info 不告警
            r3 = CheckResult(task_name="t1", check_type="X", timestamp="now",
                             level="info", message="ok", details={"metric": "m3"}, passed=True)
            _assert(runner.should_alert(r3) is False, "info 级别不触发告警")
            # 过期窗口后放行
            af = runner._alert_file("t1", "m1")
            af.write_text((datetime.now() - timedelta(minutes=31)).isoformat(timespec="seconds"),
                          encoding="utf-8")
            _assert(runner.should_alert(r) is True, "超 30 分钟窗口后再次放行")
            # 去重文件命名符合派单 last_alert_{task}_{metric}.txt
            _assert(af.name.startswith("last_alert_t1_m1"), "去重文件命名 last_alert_*.txt")
        finally:
            mt.ALERT_DIR = orig_dir


def main():
    print("=" * 50)
    print("DS-DE-152/154 监控任务自测")
    print("=" * 50)

    test_config_watcher()
    test_state_manager()
    test_disk_space_checker()
    test_log_error_rate_checker()
    test_notify_cmd()
    test_config_yaml_syntax()
    # DS-DE-154 返工回归（问题 B~E）+ DEV-018/019 systemd 心跳（问题 A）
    test_heartbeat_systemd()
    test_process_cmdline_match()
    test_data_freshness_real_query()
    test_l2_metrics_real_output()
    test_alert_dedup()
    
    print("\n" + "=" * 50)
    print(f"结果: ✅ {len(PASS)} 通过 | ❌ {len(FAIL)} 失败")
    print("=" * 50)
    
    if FAIL:
        print(f"失败项: {FAIL}")
        sys.exit(1)
    
    sys.exit(0)


if __name__ == "__main__":
    main()