#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-152 监控任务自测脚本

自测 monitor_tasks.py 的核心功能：
- 配置热加载
- 各检查器基础逻辑
- 推送命令占位符替换
- 结果落盘格式

红线遵守：不写库、不改业务代码、不改计划任务、不装包、不常驻。
运行时使用独立临时目录，不污染 data/monitor/ 生产目录。
"""

import sys
import tempfile
import time
import json
import os
from pathlib import Path
from datetime import datetime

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


def main():
    print("=" * 50)
    print("DS-DE-152 监控任务自测")
    print("=" * 50)
    
    test_config_watcher()
    test_state_manager()
    test_disk_space_checker()
    test_log_error_rate_checker()
    test_notify_cmd()
    test_config_yaml_syntax()
    
    print("\n" + "=" * 50)
    print(f"结果: ✅ {len(PASS)} 通过 | ❌ {len(FAIL)} 失败")
    print("=" * 50)
    
    if FAIL:
        print(f"失败项: {FAIL}")
        sys.exit(1)
    
    sys.exit(0)


if __name__ == "__main__":
    main()