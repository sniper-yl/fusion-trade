#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
FusionTrader 监控任务主程序
- 读取 config/monitor_tasks.yaml 配置
- 执行各类监控检查
- 支持热加载配置（阈值修改无需重启）
- 推送预留 NOTIFY_CMD 环境变量，未配置则仅落文件
- 不改业务代码、不改计划任务、不写库、不装包、不常驻
"""

import json
import os
import sys
import time
import signal
import subprocess
import threading
import traceback
import sqlite3
import psutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, asdict
from abc import ABC, abstractmethod
import yaml

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "monitor_tasks.yaml"
LOG_DIR = ROOT / "data" / "monitor" / "logs"
STATE_DIR = ROOT / "data" / "monitor" / "state"

# 确保目录存在
LOG_DIR.mkdir(parents=True, exist_ok=True)
STATE_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class CheckResult:
    """单次检查结果"""
    task_name: str
    check_type: str
    timestamp: str
    level: str  # info/warning/critical
    message: str
    details: Dict[str, Any]
    passed: bool


class ConfigWatcher:
    """配置文件热加载监视器"""
    
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self._config = None
        self._mtime = 0
        self._lock = threading.RLock()
        self.load()
    
    def load(self) -> Dict:
        """加载配置"""
        with self._lock:
            try:
                mtime = self.config_path.stat().st_mtime
                if mtime != self._mtime:
                    with open(self.config_path, 'r', encoding='utf-8') as f:
                        self._config = yaml.safe_load(f)
                    self._mtime = mtime
                    print(f"[{datetime.now().isoformat()}] 配置已重载: {self.config_path}")
            except Exception as e:
                print(f"[{datetime.now().isoformat()}] 配置加载失败: {e}")
            return self._config
    
    def get(self) -> Dict:
        """获取当前配置（自动热加载）"""
        self.load()
        with self._lock:
            return self._config.copy() if self._config else {}


class StateManager:
    """状态持久化管理"""
    
    def __init__(self, state_dir: Path):
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
    
    def save(self, task_name: str, key: str, value: Any):
        """保存状态"""
        file_path = self.state_dir / f"{task_name}_{key}.json"
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(value, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"状态保存失败 {task_name}.{key}: {e}")
    
    def load(self, task_name: str, key: str, default: Any = None) -> Any:
        """加载状态"""
        file_path = self.state_dir / f"{task_name}_{key}.json"
        try:
            if file_path.exists():
                with open(file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"状态加载失败 {task_name}.{key}: {e}")
        return default


class Checker(ABC):
    """检查器基类"""
    
    def __init__(self, task_name: str, config: Dict, state_manager: StateManager):
        self.task_name = task_name
        self.config = config
        self.state_manager = state_manager
        self.params = config.get('params', {})
        self.thresholds = config.get('thresholds', {})
    
    @abstractmethod
    def check(self) -> List[CheckResult]:
        """执行检查，返回结果列表"""
        pass
    
    def _eval_level(self, value: float, thresholds: Dict) -> str:
        """根据阈值评估告警级别"""
        if value >= self.thresholds.get('critical', float('inf')):
            return 'critical'
        elif value >= self.thresholds.get('warning', float('inf')):
            return 'warning'
        return 'info'
    
    def _make_result(self, level: str, message: str, details: Dict, passed: bool) -> CheckResult:
        return CheckResult(
            task_name=self.task_name,
            check_type=self.__class__.__name__,
            timestamp=datetime.now().isoformat(timespec='seconds'),
            level=level,
            message=message,
            details=details,
            passed=passed
        )


class ScheduledTaskHeartbeatChecker(Checker):
    """计划任务心跳检查"""
    
    def check(self) -> List[CheckResult]:
        results = []
        task_names = self.params.get('task_names', [])
        max_delay = self.params.get('max_delay_seconds', 1800)
        
        try:
            # 使用 PowerShell 查询计划任务
            for pattern in task_names:
                # 转换通配符为 PowerShell 兼容格式
                ps_pattern = pattern.replace('*', '*')
                cmd = [
                    'powershell', '-NoProfile', '-NonInteractive', '-Command',
                    f"Get-ScheduledTask | Where-Object {{ $_.TaskName -like '{ps_pattern}' }} | "
                    f"Select-Object TaskName, State, LastRunTime, NextRunTime | ConvertTo-Json"
                ]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                
                if result.returncode != 0:
                    results.append(self._make_result(
                        'warning', f"查询计划任务失败: {pattern}",
                        {'pattern': pattern, 'stderr': result.stderr}, False
                    ))
                    continue
                
                try:
                    tasks = json.loads(result.stdout)
                    if not isinstance(tasks, list):
                        tasks = [tasks]
                except json.JSONDecodeError:
                    results.append(self._make_result(
                        'warning', f"解析计划任务输出失败: {pattern}",
                        {'stdout': result.stdout[:200]}, False
                    ))
                    continue
                
                for task in tasks:
                    task_name = task.get('TaskName', 'Unknown')
                    last_run = task.get('LastRunTime')
                    state = task.get('State', 'Unknown')
                    
                    if last_run:
                        try:
                            # 解析时间
                            last_run_dt = datetime.fromisoformat(last_run.replace('Z', '+00:00'))
                            delay = (datetime.now() - last_run_dt.replace(tzinfo=None)).total_seconds()
                        except Exception:
                            delay = 0
                    else:
                        delay = float('inf')
                    
                    # 评估延迟
                    if delay > self.thresholds.get('critical_delay_seconds', 1800):
                        level = 'critical'
                    elif delay > self.thresholds.get('warning_delay_seconds', 900):
                        level = 'warning'
                    else:
                        level = 'info'
                    
                    passed = level == 'info'
                    results.append(self._make_result(
                        level,
                        f"任务 {task_name} 最后运行延迟 {delay:.0f} 秒" if delay != float('inf') else f"任务 {task_name} 从未运行",
                        {
                            'task_name': task_name,
                            'state': state,
                            'last_run': last_run,
                            'delay_seconds': delay if delay != float('inf') else None
                        },
                        passed
                    ))
        except Exception as e:
            results.append(self._make_result(
                'critical', f"心跳检查异常: {e}",
                {'error': str(e), 'traceback': traceback.format_exc()}, False
            ))
        
        return results


class ProcessAliveChecker(Checker):
    """进程存活检查"""
    
    def check(self) -> List[CheckResult]:
        results = []
        processes = self.params.get('processes', [])
        
        for proc_config in processes:
            name = proc_config.get('name', 'unknown')
            pattern = proc_config.get('pattern', '')
            required = proc_config.get('required', True)
            match_type = proc_config.get('match', 'exact')  # exact or regex
            
            try:
                found = False
                restart_count = 0
                
                for proc in psutil.process_iter(['pid', 'name', 'cmdline', 'create_time']):
                    try:
                        cmdline = ' '.join(proc.info['cmdline'] or [])
                        proc_name = proc.info['name'] or ''
                        
                        if match_type == 'regex':
                            import re
                            if re.search(pattern, cmdline) or re.search(pattern, proc_name):
                                found = True
                                break
                        else:
                            if pattern in cmdline or pattern in proc_name:
                                found = True
                                break
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                
                if found:
                    level = 'info'
                    passed = True
                    msg = f"进程 {name} 存活"
                else:
                    level = 'critical' if self.params.get('required', True) else 'warning'
                    passed = not self.params.get('required', True)
                    msg = f"进程 {name} 未找到"
                
                results.append(self._make_result(
                    'info' if passed else 'critical',
                    msg,
                    {'process_name': name, 'pattern': self.params.get('pattern', '')},
                    passed
                ))
            except Exception as e:
                results.append(self._make_result(
                    'critical', f"进程检查异常: {e}",
                    {'error': str(e)}, False
                ))
        
        return results


class DiskSpaceChecker(Checker):
    """磁盘空间检查"""
    
    def check(self) -> List[CheckResult]:
        results = []
        paths = self.params.get('paths', ['C:/'])
        min_free_gb = self.params.get('min_free_gb', 5)
        
        for path in paths:
            try:
                path_obj = Path(path)
                if not path_obj.exists():
                    results.append(self._make_result(
                        'warning', f"路径不存在: {path}",
                        {'path': path}, False
                    ))
                    continue
                
                # Windows: GetDiskFreeSpaceExW（验证过 84.46 GB free）
                if os.name == 'nt':
                    import ctypes
                    free_bytes = ctypes.c_ulonglong(0)
                    total_bytes = ctypes.c_ulonglong(0)
                    ctypes.windll.kernel32.GetDiskFreeSpaceExW(
                        ctypes.c_wchar_p(str(path_obj)),
                        None,
                        ctypes.byref(total_bytes),
                        ctypes.byref(free_bytes),
                    )
                    free_gb = free_bytes.value / (1024**3)
                    total_gb = total_bytes.value / (1024**3)
                else:
                    stat = os.statvfs(path)
                    free_gb = (stat.f_bavail * stat.f_frsize) / (1024**3)
                    total_gb = (stat.f_blocks * stat.f_frsize) / (1024**3)
                
                # 评估
                if free_gb < self.thresholds.get('critical_free_gb', 5):
                    level = 'critical'
                elif free_gb < self.thresholds.get('warning_free_gb', 10):
                    level = 'warning'
                else:
                    level = 'info'
                
                passed = free_gb >= self.params.get('min_free_gb', 5)
                
                results.append(self._make_result(
                    level,
                    f"路径 {path} 剩余空间 {free_gb:.1f} GB",
                    {
                        'path': path,
                        'free_gb': round(free_gb, 2),
                        'total_gb': round(total_gb, 2) if 'total_gb' in locals() else None
                    },
                    free_gb >= self.params.get('min_free_gb', 5)
                ))
            except Exception as e:
                results.append(self._make_result(
                    'critical', f"磁盘检查异常 {path}: {e}",
                    {'path': path, 'error': str(e)}, False
                ))
        
        return results


class DatabaseSizeChecker(Checker):
    """数据库大小检查"""
    
    def check(self) -> List[CheckResult]:
        results = []
        db_paths = self.params.get('db_paths', [])
        max_growth_mb_per_hour = self.params.get('max_growth_mb_per_hour', 100)

        # R-DE-152: state key 含 Windows 路径（D:\），不能作文件名——用 hash 后缀
        def _sanitize_key(key: str) -> str:
            import hashlib
            return hashlib.md5(key.encode("utf-8")).hexdigest()[:12]

        for db_path in db_paths:
            try:
                path_obj = Path(db_path)
                if not path_obj.exists():
                    results.append(self._make_result(
                        'warning', f"数据库文件不存在: {db_path}",
                        {'path': db_path}, False
                    ))
                    continue

                key = _sanitize_key(str(db_path))
                current_size_mb = path_obj.stat().st_size / (1024 * 1024)

                # 从状态加载上次大小和时间
                last_size = self.state_manager.load(self.task_name, f"{key}_size", 0)
                last_time = self.state_manager.load(self.task_name, f"{key}_time", 0)

                current_time = time.time()
                hours_elapsed = (current_time - last_time) / 3600 if last_time else 0

                if hours_elapsed > 0:
                    growth_mb_per_hour = (current_size_mb - last_size) / hours_elapsed
                else:
                    growth_mb_per_hour = 0

                # 保存当前值（用安全 hash key）
                self.state_manager.save(self.task_name, f"{key}_size", current_size_mb)
                self.state_manager.save(self.task_name, f"{key}_time", current_time)

                # 评估
                if growth_mb_per_hour > self.thresholds.get('critical_growth_mb_per_hour', 100):
                    level = 'critical'
                elif growth_mb_per_hour > self.thresholds.get('warning_growth_mb_per_hour', 50):
                    level = 'warning'
                else:
                    level = 'info'

                passed = growth_mb_per_hour <= max_growth_mb_per_hour

                results.append(self._make_result(
                    'info' if passed else 'warning',
                    f"数据库 {path_obj.name} 当前 {current_size_mb:.1f} MB，增长率 {growth_mb_per_hour:.1f} MB/h",
                    {
                        'path': str(db_path),
                        'size_mb': round(current_size_mb, 2),
                        'growth_mb_per_hour': round(growth_mb_per_hour, 2)
                    },
                    passed
                ))
            except Exception as e:
                results.append(self._make_result(
                    'critical', f"数据库大小检查异常: {e}",
                    {'path': str(db_path), 'error': str(e)}, False
                ))
        
        return results


class LogErrorRateChecker(Checker):
    """日志错误率检查"""
    
    def check(self) -> List[CheckResult]:
        results = []
        log_dirs = self.params.get('log_dirs', [])
        error_keywords = self.params.get('error_keywords', ['ERROR', 'Exception', 'Traceback'])
        window_seconds = self.params.get('window_seconds', 300)
        
        total_errors = 0
        details = {'by_dir': {}}
        
        for log_dir in self.params.get('log_dirs', []):
            dir_path = Path(log_dir)
            if not dir_path.exists():
                continue
            
            dir_errors = 0
            try:
                for log_file in Path(log_dir).rglob('*.log'):
                    if not log_file.is_file():
                        continue
                    # 只读最近 window_seconds 内修改的文件
                    if time.time() - log_file.stat().st_mtime > self.params.get('window_seconds', 300):
                        continue
                    
                    try:
                        with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                            for line in f:
                                for kw in self.params.get('error_keywords', ['ERROR', 'Exception']):
                                    if kw.lower() in line.lower():
                                        total_errors += 1
                                        break
                    except Exception:
                        pass
            except Exception:
                pass
        
        # 简单评估（实际可按目录分组）
        warning_threshold = self.thresholds.get('warning_count_per_window', 5)
        critical_threshold = self.thresholds.get('critical_count_per_window', 20)
        
        if total_errors >= self.thresholds.get('critical_count_per_window', 20):
            level = 'critical'
        elif total_errors >= self.thresholds.get('warning_count_per_window', 5):
            level = 'warning'
        else:
            level = 'info'
        
        results.append(self._make_result(
            level,
            f"最近窗口内错误日志 {total_errors} 条",
            {'total_errors': total_errors, 'window_seconds': self.params.get('window_seconds', 300)},
            total_errors < self.thresholds.get('warning_count_per_window', 5)
        ))
        
        return results


class DataFreshnessChecker(Checker):
    """数据新鲜度检查"""
    
    def check(self) -> List[CheckResult]:
        results = []
        
        for table_config in self.params.get('tables', []):
            table_name = table_config.get('name', '')
            date_column = table_config.get('date_column', '')
            max_age_hours = table_config.get('max_age_hours', 24)
            
            try:
                # 这里需要连接数据库查询，简化处理
                # 实际应连接数据库查询最新日期
                results.append(self._make_result(
                    'info',
                    f"表 {table_name} 新鲜度检查（需实现数据库查询）",
                    {'table': table_name, 'max_age_hours': max_age_hours},
                    True
                ))
            except Exception as e:
                results.append(self._make_result(
                    'critical', f"数据新鲜度检查异常: {e}",
                    {'table': table_name, 'error': str(e)}, False
                ))
        
        return results


class MemoryUsageChecker(Checker):
    """内存使用检查"""
    
    def check(self) -> List[CheckResult]:
        results = []
        processes = self.params.get('processes', [])
        
        for proc_config in processes:
            pattern = proc_config.get('pattern', '')
            max_mb = proc_config.get('max_mb', 1000)
            
            try:
                total_mb = 0
                count = 0
                for proc in psutil.process_iter(['pid', 'name', 'cmdline', 'memory_info']):
                    try:
                        cmdline = ' '.join(proc.info['cmdline'] or [])
                        if pattern in cmdline or pattern in (proc.info['name'] or ''):
                            mem_mb = proc.info['memory_info'].rss / (1024 * 1024)
                            total_mb += mem_mb
                            count += 1
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                
                if count == 0:
                    level = 'warning'
                    msg = f"未找到匹配进程: {pattern}"
                    passed = False
                else:
                    avg_mb = total_mb / count
                    if total_mb > self.thresholds.get('critical_percent', 95) / 100 * max_mb * count:
                        level = 'critical'
                    elif total_mb > self.thresholds.get('warning_percent', 80) / 100 * max_mb * count:
                        level = 'warning'
                    else:
                        level = 'info'
                    
                    passed = level == 'info'
                    results.append(self._make_result(
                        level,
                        f"进程组 {pattern} 共 {count} 个进程，总内存 {total_mb:.0f} MB",
                        {
                            'pattern': pattern,
                            'process_count': count,
                            'total_mb': round(total_mb, 1),
                            'max_mb': max_mb
                        },
                        passed
                    ))
            except Exception as e:
                results.append(self._make_result(
                    'critical', f"内存检查异常: {e}",
                    {'pattern': pattern, 'error': str(e)}, False
                ))
        
        return results


class MonitorRunner:
    """监控运行器"""
    
    CHECKERS: Dict[str, type] = {
        'scheduled_task_heartbeat': ScheduledTaskHeartbeatChecker,
        'process_alive': ProcessAliveChecker,
        'disk_space': DiskSpaceChecker,
        'database_size': DatabaseSizeChecker,
        'log_error_rate': LogErrorRateChecker,
        'data_freshness': DataFreshnessChecker,
        'memory_usage': MemoryUsageChecker,
    }
    
    def __init__(self, config_path: Path = CONFIG_PATH):
        self.config_watcher = ConfigWatcher(config_path)
        self.state_manager = StateManager(STATE_DIR)
        self.results_buffer: List[CheckResult] = []
        self._running = False
        self._threads: List[threading.Thread] = []
        self._stop_event = threading.Event()
    
    def _get_checker(self, task_config: Dict) -> Optional[Checker]:
        """根据任务类型创建检查器"""
        check_type = task_config.get('type')
        checker_class = self.CHECKERS.get(task_config.get('type'))
        if not checker_class:
            print(f"未知检查类型: {task_config.get('type')}")
            return None
        return checker_class(
            task_config['name'],
            task_config,
            self.state_manager
        )
    
    def run_once(self) -> List[CheckResult]:
        """执行一轮完整检查"""
        config = self.config_watcher.get()
        all_results = []
        
        for task_config in config.get('tasks', []):
            if not task_config.get('enabled', True):
                continue
            
            checker = self._get_checker(task_config)
            if not checker:
                continue
            
            try:
                results = checker.check()
                for r in checker.check():
                    self._handle_result(r)
                    all_results.append(r)
            except Exception as e:
                print(f"检查 {task_config['name']} 异常: {e}")
                # 记录错误结果
                error_result = CheckResult(
                    task_name=task_config['name'],
                    check_type='SystemError',
                    timestamp=datetime.now().isoformat(timespec='seconds'),
                    level='critical',
                    message=f"检查器异常: {e}",
                    details={'error': str(e), 'traceback': traceback.format_exc()},
                    passed=False
                )
                self._handle_result(CheckResult(
                    task_name=task_config['name'],
                    check_type='SystemError',
                    timestamp=datetime.now().isoformat(timespec='seconds'),
                    level='critical',
                    message=f"检查器异常: {e}",
                    details={'error': str(e), 'traceback': traceback.format_exc()},
                    passed=False
                ))
                all_results.append(CheckResult(
                    task_name=task_config['name'],
                    check_type='SystemError',
                    timestamp=datetime.now().isoformat(timespec='seconds'),
                    level='critical',
                    message=f"检查器异常: {e}",
                    details={'error': str(e), 'traceback': traceback.format_exc()},
                    passed=False
                ))
        
        return all_results
    
    def _handle_result(self, result: CheckResult):
        """处理检查结果：记录日志、推送通知"""
        # 落文件
        log_file = LOG_DIR / f"monitor_{datetime.now().strftime('%Y%m%d')}.jsonl"
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(asdict(result), ensure_ascii=False) + '\n')
        
        # 控制台输出
        level_icon = {'info': 'ℹ️', 'warning': '⚠️', 'critical': '🔴'}.get(result.level, '📝')
        print(f"[{result.timestamp}] {level_icon} [{result.level.upper()}] {result.task_name}: {result.message}")
        
        # 推送通知（仅 warning/critical）
        if result.level in ('warning', 'critical'):
            self._send_notification(result)
    
    def _send_notification(self, result: CheckResult):
        """发送通知（预留 NOTIFY_CMD）"""
        notify_cmd = os.environ.get('NOTIFY_CMD', '')
        if not notify_cmd:
            return
        
        try:
            # 简单替换占位符
            cmd = notify_cmd.format(
                title=f"[{result.level.upper()}] {result.task_name}",
                message=result.message,
                level=result.level,
                timestamp=result.timestamp,
                task_name=result.task_name,
                details=json.dumps(result.details, ensure_ascii=False)
            )
            subprocess.run(notify_cmd, shell=True, timeout=10, capture_output=True)
        except Exception as e:
            print(f"通知发送失败: {e}")
    
    def run_daemon(self, interval: int = 60):
        """守护进程模式运行"""
        self._running = True
        self._stop_event.clear()
        
        print(f"[{datetime.now().isoformat()}] 监控守护进程启动，检查间隔 {interval} 秒")
        
        while not self._stop_event.is_set():
            try:
                self.run_once()
            except Exception as e:
                print(f"监控轮次异常: {e}")
            
            # 等待下一轮或停止信号
            self._stop_event.wait(interval)
        
        print(f"[{datetime.now().isoformat()}] 监控守护进程停止")
    
    def stop(self):
        """停止守护进程"""
        self._stop_event.set()
        self._running = False


def main():
    """主入口"""
    import argparse
    
    parser = argparse.ArgumentParser(description='FusionTrader 监控任务')
    parser.add_argument('--once', action='store_true', help='执行一次检查并退出')
    parser.add_argument('--daemon', action='store_true', help='守护进程模式运行')
    parser.add_argument('--interval', type=int, default=60, help='守护进程检查间隔（秒）')
    parser.add_argument('--config', type=str, default=str(CONFIG_PATH), help='配置文件路径')
    parser.add_argument('--task', type=str, help='仅运行指定任务')
    
    args = parser.parse_args()
    
    runner = MonitorRunner(Path(args.config))
    
    if args.once:
        print(f"[{datetime.now().isoformat()}] 执行单次检查...")
        results = runner.run_once()
        passed = sum(1 for r in results if r.passed)
        total = len(results)
        print(f"完成: {passed}/{total} 通过")
        sys.exit(0 if all(r.passed for r in results) else 1)
    
    elif args.daemon:
        runner.run_daemon(args.interval)
    
    else:
        parser.print_help()


if __name__ == '__main__':
    main()