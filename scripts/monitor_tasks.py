#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
FusionTrader 监控任务主程序（DS-DE-154 返工版）
- 读取 config/monitor_tasks.yaml 配置，所有阈值热加载（改后无需重启）
- DS-DE-154 整改五项：
  R-1 systemd 单元心跳（DS-DEV-018 Ubuntu 迁移：常驻 service 按 ActiveState/SubState 判；
      enable_only 设计上只 enable 不 start，inactive 不算故障；oneshot 按对应 timer 的
      LastTriggerUSec 判延迟；过渡期严格区分「未安装（transitional warning）」与
      「已安装但从未触发（真故障）」，不误报）
  R-2 进程存活按命令行匹配真实业务进程（RealtimePoll=rt_realtime_poll.py）
  R-3 DataFreshnessChecker 真正只读连库（mode=ro）：实时库心跳 + 写入增量 + 表新鲜度
  R-4 补齐 L2 六项业务指标（DSDE116 零样本/覆盖率、DSDE118 写入行数/S5 通过率、
      RealtimePoll 覆盖率/降级率），全部只读探测
  R-5 告警去重（DS-DE-214 定版，AlertDedup）：WARNING 30 分钟窗口去重；
      CRITICAL 持续态心跳（critical_heartbeat_hours 默认 1h 必报一次，永不永久静默）；
      恢复确认（异常→passed 推 resolved 事件，不去重）
- 硬边界：不改业务代码、不写生产库（一律 file:...?mode=ro）、不装包、不常驻
- 推送预留 NOTIFY_CMD 环境变量，未配置则仅落文件
"""

import hashlib
import json
import os
import re
import shlex
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import psutil
import yaml

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "monitor_tasks.yaml"
LOG_DIR = ROOT / "data" / "monitor" / "logs"
STATE_DIR = ROOT / "data" / "monitor" / "state"
ALERT_DIR = ROOT / "data" / "monitor"  # last_alert_*.txt 落这里（派单 §R-5 命名）

# 确保目录存在
LOG_DIR.mkdir(parents=True, exist_ok=True)
STATE_DIR.mkdir(parents=True, exist_ok=True)


def _resolve(p: str) -> Path:
    """YAML 里的路径：相对则拼 ROOT，绝对则原样。"""
    q = Path(p)
    return q if q.is_absolute() else ROOT / q


def _sqlite_readonly(db_path: Path, query_timeout_s: int = 30) -> sqlite3.Connection:
    """只读连库（DS-DE-154 R-3：mode=ro 硬边界；timeout=busy_timeout 防写方锁库）。

    DS-DE-196：busy_timeout 10s→30s，消除盘中 RealtimePoll 写库高峰时
    data_freshness_check 只读查询偶发 `database is locked`（改默认值，4 调用点受益）。
    """
    uri = f"file:{db_path.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=query_timeout_s)
    return conn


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
    suppressed: bool = False  # R-5：True=被去重（30 分钟内同任务同指标已告警过）


class ConfigWatcher:
    """配置文件热加载监视器"""

    def __init__(self, config_path: Path):
        self.config_path = config_path
        self._config = None
        self._mtime = 0
        self._lock = threading.RLock()
        self.load()

    def load(self) -> Dict:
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
        self.load()
        with self._lock:
            return self._config.copy() if self._config else {}


class StateManager:
    """状态持久化管理"""

    def __init__(self, state_dir: Path):
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, task_name: str, key: str) -> Path:
        # state key 可能含 Windows 路径等非法文件名字符 → hash 后缀
        h = hashlib.md5(f"{task_name}|{key}".encode('utf-8')).hexdigest()[:12]
        return self.state_dir / f"{h}.json"

    def save(self, task_name: str, key: str, value: Any):
        file_path = self._safe_path(task_name, key)
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(value, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"状态保存失败 {task_name}.{key}: {e}")

    def load(self, task_name: str, key: str, default: Any = None) -> Any:
        file_path = self._safe_path(task_name, key)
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
        self.params = config.get('params', {}) or {}
        self.thresholds = config.get('thresholds', {}) or {}

    @abstractmethod
    def check(self) -> List[CheckResult]:
        pass

    def _make_result(self, level: str, message: str, details: Dict, passed: bool,
                     metric: str = '') -> CheckResult:
        """metric：同一任务内的指标标识，供 R-5 去重（同任务同指标 30 分钟只告警一次）。"""
        d = dict(details)
        if metric:
            d['metric'] = metric
        return CheckResult(
            task_name=self.task_name,
            check_type=self.__class__.__name__,
            timestamp=datetime.now().isoformat(timespec='seconds'),
            level=level,
            message=message,
            details=d,
            passed=passed,
        )


def _is_trading_day(dt: datetime) -> bool:
    """工作日粗判（周一至周五）。法定节假日会误报，需精确请接交易日历（本单边界：不加依赖）。"""
    return dt.weekday() < 5


def _in_session(dt: datetime, start: str = "09:25", end: str = "15:05") -> bool:
    hm = dt.strftime("%H:%M")
    return _is_trading_day(dt) and start <= hm <= end


def _trading_calendar_state(dt: datetime, db_path: Path) -> str:
    """DS-DEV-023：按 trade_calendar 精确判某日是否开市。

    返回 'open' / 'closed' / 'unknown'：
      - 该日有行且 is_open=1   → open
      - 该日在 [min,max] 覆盖内但无行（或 is_open=0）→ closed（节假日=日历无行）
      - 库不可读 / 该日超出覆盖（日历未续期）→ unknown
    调用方对 unknown 一律退回工作日粗判，即**宁可告警也不静默降级**。
    只读：mode=ro。
    """
    d = dt.strftime('%Y-%m-%d')
    try:
        conn = _sqlite_readonly(db_path)
        try:
            row = conn.execute(
                "select is_open from trade_calendar where trade_date=?", (d,)).fetchone()
            if row is not None:
                return 'open' if int(row[0]) else 'closed'
            lo_hi = conn.execute(
                "select min(trade_date), max(trade_date) from trade_calendar").fetchone()
        finally:
            conn.close()
    except Exception:
        return 'unknown'
    lo, hi = (lo_hi or (None, None))
    if not lo or not hi:
        return 'unknown'
    return 'closed' if str(lo)[:10] <= d <= str(hi)[:10] else 'unknown'


# ---------------------------------------------------------------------------
# R-1 · systemd 单元心跳（DS-DEV-018 Ubuntu 迁移）
#       常驻 service 按 ActiveState/SubState 判；enable_only 设计上只 enable 不
#       start（inactive 不算故障）；oneshot service 按对应 timer 的 LastTriggerUSec
#       判延迟。过渡期严格区分「未安装（transitional warning）」与「已安装但从未
#       运行（真故障）」。
# ---------------------------------------------------------------------------
class SystemdUnitHeartbeatChecker(Checker):
    """systemd 单元心跳检查（DS-DEV-018，替代原 Windows Get-ScheduledTaskInfo 读法）。

    按 unit 类型分流：
      service_resident : 常驻服务（realtime-poll）。ActiveState=active 即正常。
      enable_only      : 设计上只 enable 不 start（de065-bmonitor）。inactive 不算
                         故障，只看是否已 enable；其 inactive 仅作信息记录。
      oneshot          : 定时触发（dsde116/118/119/122/125）。按对应 timer 的
                         LastTriggerUSec 判距上次触发的延迟（warn/crit_gap_hours）。

    过渡期关键：7 个业务 unit 可能尚未安装——`systemctl is-enabled` 返回 not-found
    （rc=4）。此时判为 transitional warning（非故障），与「已安装但从未触发（真故障）」
    严格区分，避免误报。注意 `systemctl show` 对已装/未装 unit 都返回 inactive/dead
    且 rc=0，无法据此区分，故必须以 is-enabled 的 not-found 作判据。
    """

    def _is_installed(self, unit: str) -> tuple:
        """返回 (installed: bool, enabled_state: str)。

        `systemctl is-enabled` 对未安装 unit 返回 'not-found'（rc=4），对已安装返回
        enabled/disabled/static/alias/...。以是否 not-found 区分「未安装/已安装」。
        """
        try:
            r = subprocess.run(['systemctl', 'is-enabled', unit],
                               capture_output=True, text=True, timeout=20)
            state = (r.stdout or '').strip() or (r.stderr or '').strip()
            return state != 'not-found', state
        except Exception as e:
            return False, f"error:{e}"

    def _show(self, unit: str, props: List[str]) -> List[str]:
        """`systemctl show --value`，按 props 顺序返回各行（缺行补空串）。"""
        cmd = ['systemctl', 'show', unit]
        for p in props:
            cmd += ['-p', p]
        cmd += ['--value']
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        lines = (r.stdout or '').splitlines()
        while len(lines) < len(props):
            lines.append('')
        return lines

    def _parse_last_trigger(self, raw: str) -> Optional[datetime]:
        """解析 timer 的 LastTriggerUSec（--value 人类可读串，如
        'Tue 2026-11-25 20:00:07 UTC 2min ago'）。取日期+时间当本地 naive 处理
        （systemd 默认按本地时区显示，与 datetime.now() 同基准）。空/无法解析=从未触发。
        """
        s = (raw or '').strip()
        if not s:
            return None
        m = re.search(r'(\d{4})-(\d{2})-(\d{2})\s+(\d{2}):(\d{2}):(\d{2})', s)
        if not m:
            return None
        try:
            return datetime(*map(int, m.groups()))
        except Exception:
            return None

    def check(self) -> List[CheckResult]:
        results: List[CheckResult] = []
        now = datetime.now()
        for tc in self.params.get('units', []) or []:
            name = tc.get('name')
            if not name:
                continue
            kind = tc.get('kind', 'oneshot')
            metric = f"unit:{name}"

            installed, en_state = self._is_installed(name)
            if not installed:
                # 过渡期：unit 文件未安装到 /etc/systemd/system，属预期，非故障
                results.append(self._make_result(
                    'warning',
                    f"unit {name} 未安装（systemctl is-enabled={en_state}）——过渡期，非故障",
                    {'unit': name, 'kind': kind, 'enabled_state': en_state,
                     'transitional': True},
                    False, metric=metric))
                continue

            if kind == 'service_resident':
                active, sub = self._show(name, ['ActiveState', 'SubState'])[0:2]
                if active == 'active':
                    results.append(self._make_result(
                        'info', f"常驻服务 {name} 运行中（ActiveState={active}, SubState={sub}）",
                        {'unit': name, 'active_state': active, 'sub_state': sub},
                        True, metric=metric))
                elif active == 'activating':
                    results.append(self._make_result(
                        'warning', f"常驻服务 {name} 启动中（SubState={sub}）",
                        {'unit': name, 'active_state': active, 'sub_state': sub},
                        False, metric=metric))
                else:
                    results.append(self._make_result(
                        'critical', f"常驻服务 {name} 未运行（ActiveState={active}, SubState={sub}）",
                        {'unit': name, 'active_state': active, 'sub_state': sub},
                        False, metric=metric))

            elif kind == 'enable_only':
                active, sub = self._show(name, ['ActiveState', 'SubState'])[0:2]
                if en_state == 'enabled':
                    lvl, passed, note = 'info', True, "已设自启（enable-only，设计不常驻）"
                else:
                    lvl, passed, note = 'warning', False, f"未设自启（is-enabled={en_state}）"
                results.append(self._make_result(
                    lvl, f"enable-only 服务 {name}：{note}，当前 ActiveState={active}"
                         f"（inactive 不算故障）",
                    {'unit': name, 'enabled_state': en_state,
                     'active_state': active, 'sub_state': sub},
                    passed, metric=metric))

            elif kind == 'oneshot':
                timer = tc.get('timer')
                warn_h = float(tc.get('warn_gap_hours', 26))
                crit_h = float(tc.get('crit_gap_hours', 30))
                if not timer:
                    results.append(self._make_result(
                        'warning', f"oneshot unit {name} 未配置对应 timer",
                        {'unit': name, 'kind': kind}, False, metric=metric))
                    continue
                raw = self._show(timer, ['LastTriggerUSec'])[0]
                last_dt = self._parse_last_trigger(raw)
                if last_dt is None:
                    # DS-DEV-018 返工：已安装但从未触发 ≠ 立即故障。
                    # 首装当日，timer 的首次触发点可能仍在未来（如 09:30/16:00/月任务），
                    # 属"首次触发未到"，应判 INFO/NORMAL；仅当当前已过首次应触发点
                    # （NextElapseUSec 为空或已过）且 LastTrigger 仍为空，才判真故障 CRITICAL。
                    next_raw = self._show(timer, ['NextElapseUSecRealtime'])[0]
                    next_dt = self._parse_last_trigger(next_raw)  # 同格式解析 NEXT 时刻
                    if next_dt is not None and next_dt > now:
                        results.append(self._make_result(
                            'info',
                            f"oneshot {name} 首次触发待定（timer {timer} NEXT={next_dt:%Y-%m-%d %H:%M}，"
                            f"首装后首触点未到，非故障）",
                            {'unit': name, 'timer': timer, 'next_trigger': str(next_dt),
                             'first_trigger_pending': True},
                            True, metric=metric))
                        continue
                    results.append(self._make_result(
                        'critical',
                        f"oneshot {name} 已安装但定时器 {timer} 从未触发且首触点已过"
                        f"（真故障，非过渡期）",
                        {'unit': name, 'timer': timer, 'last_trigger_raw': raw,
                         'next_trigger_raw': next_raw},
                        False, metric=metric))
                    continue
                gap_h = (now - last_dt).total_seconds() / 3600.0
                # 【DS-DE-249 R-1】失败态可见：oneshot 只看 timer 触发会漏掉「触发了但跑失败」。
                # 读服务自身 Result / ExecMainStatus / ExecMainExitTimestamp：
                #   - Result != success 且退出时间 >= 本次 timer 的 LastTrigger → 判 critical；
                #   - Result=success / 退出时间早于 LastTrigger（上一轮旧结果或本轮尚在跑）/ 无退出时间 → 不报；
                #   - 同一 unit 本轮只报一条（命中即 continue，不再叠加 gap 判定）。
                # 注意：systemctl show 多属性 --value 的输出顺序不保证等于 -p 请求顺序，
                # 故三个属性分别单查（每个一次 systemctl，oneshot 数量有限，开销可忽略）。
                svc_result = self._show(name, ['Result'])[0]
                svc_status = self._show(name, ['ExecMainStatus'])[0]
                svc_exit_raw = self._show(name, ['ExecMainExitTimestamp'])[0]
                svc_exit_dt = self._parse_last_trigger(svc_exit_raw)
                if (svc_result and svc_result != 'success'
                        and svc_exit_dt is not None and svc_exit_dt >= last_dt):
                    results.append(self._make_result(
                        'critical',
                        f"oneshot {name} 服务执行失败（Result={svc_result}, "
                        f"ExecMainStatus={svc_status}，退出={svc_exit_dt:%Y-%m-%d %H:%M:%S}，"
                        f"不早于 timer {timer} 上次触发 {last_dt:%Y-%m-%d %H:%M:%S}）",
                        {'unit': name, 'timer': timer, 'result': svc_result,
                         'exec_main_status': svc_status,
                         'exec_main_exit': svc_exit_dt.strftime('%Y-%m-%d %H:%M:%S'),
                         'last_trigger': str(last_dt), 'service_failed': True},
                        False, metric=metric))
                    continue
                # DS-DEV-023 R-3 方案B：schedule_aware 条目改为与「最近一个应有触发时刻」
                # （timer 的 NEXT）比较。NEXT 仍在未来（含宽容窗口）→ 属计划内空档
                # （周末/节假日/夜间），不告警；NEXT 缺失或已逾期 → 退回 gap 阈值判真故障。
                schedule_aware = bool(tc.get('schedule_aware', False))
                next_raw = ''
                next_dt = None
                if schedule_aware:
                    next_raw = self._show(timer, ['NextElapseUSecRealtime'])[0]
                    next_dt = self._parse_last_trigger(next_raw)
                    grace_min = float(tc.get('next_grace_minutes', 10))
                    if next_dt is not None and now < next_dt + timedelta(minutes=grace_min):
                        results.append(self._make_result(
                            'info', f"oneshot {name} 上次触发={last_dt:%Y-%m-%d %H:%M}"
                                    f"（{gap_h:.1f}h 前），下次应触发={next_dt:%Y-%m-%d %H:%M}，"
                                    f"当前属计划内空档（timer={timer}）",
                            {'unit': name, 'timer': timer, 'last_trigger': str(last_dt),
                             'next_trigger': str(next_dt), 'gap_hours': round(gap_h, 2),
                             'basis': 'next_elapse'},
                            True, metric=metric))
                        continue
                level, passed = ('critical', False) if gap_h > crit_h else \
                                ('warning', False) if gap_h > warn_h else ('info', True)
                detail = {'unit': name, 'timer': timer, 'last_trigger': str(last_dt),
                          'gap_hours': round(gap_h, 2)}
                if schedule_aware:
                    detail['basis'] = 'gap_threshold'
                    detail['next_trigger'] = str(next_dt) if next_dt else (next_raw or '')
                results.append(self._make_result(
                    level, f"oneshot {name} 上次触发={last_dt:%Y-%m-%d %H:%M}"
                           f"（{gap_h:.1f}h 前，timer={timer}）",
                    detail, passed, metric=metric))
            else:
                results.append(self._make_result(
                    'warning', f"unit {name} 未知 kind={kind}",
                    {'unit': name, 'kind': kind}, False, metric=metric))
        return results


# ---------------------------------------------------------------------------
# R-2 · 进程存活（按命令行匹配真实业务进程）
# ---------------------------------------------------------------------------
class ProcessAliveChecker(Checker):
    """进程存活检查。

    DS-DE-154 问题 B：业务常驻是 `python.exe scripts/rt_realtime_poll.py --loop`，
    进程名恒为 python.exe——只按固定进程名匹配必然恒误报。
    本版按**命令行子串/正则**匹配，并输出命中的 PID 作证据。
    """

    def check(self) -> List[CheckResult]:
        results: List[CheckResult] = []
        for pc in self.params.get('processes', []) or []:
            name = pc.get('name', 'unknown')
            pattern = pc.get('pattern', '')
            required = pc.get('required', True)
            match_type = pc.get('match', 'contains')  # contains | regex
            if not pattern:
                continue
            try:
                hit_pids = []
                for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                    try:
                        cmdline = ' '.join(proc.info['cmdline'] or [])
                        if not cmdline:
                            continue
                        if match_type == 'regex':
                            if re.search(pattern, cmdline):
                                hit_pids.append(proc.info['pid'])
                        elif pattern.lower() in cmdline.lower():
                            hit_pids.append(proc.info['pid'])
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue

                if hit_pids:
                    results.append(self._make_result(
                        'info', f"进程 {name} 存活（PID {hit_pids}）",
                        {'process_name': name, 'pattern': pattern, 'pids': hit_pids},
                        True, metric=f"proc:{name}"))
                elif required:
                    results.append(self._make_result(
                        'critical', f"进程 {name} 未找到（命令行匹配 '{pattern}'）",
                        {'process_name': name, 'pattern': pattern},
                        False, metric=f"proc:{name}"))
                else:
                    results.append(self._make_result(
                        'info', f"进程 {name} 未运行（非必需，如仅在运行期存在）",
                        {'process_name': name, 'pattern': pattern},
                        True, metric=f"proc:{name}"))
            except Exception as e:
                results.append(self._make_result(
                    'critical', f"进程检查异常 {name}: {e}",
                    {'error': str(e)}, False, metric=f"proc:{name}"))
        return results


# ---------------------------------------------------------------------------
# R-3 · 数据新鲜度（真正只读连库）
# ---------------------------------------------------------------------------
class DataFreshnessChecker(Checker):
    """数据新鲜度检查。

    DS-DE-154 问题 C：原实现三张表全部占位文案、从未连库。
    本版真正 `mode=ro` 只读查询（busy_timeout 防写方短暂锁），输出真实数值：
      1. 实时库整体心跳：realtime_daily_snapshot 最新 trade_date 是否==今天（交易日）
      2. RealtimePoll 写入增量：交易时段内 max(ingested_at) 距今 < stale_minutes
      3. 其余表最新日期 vs max_age_hours
    """

    def _realtime_heartbeat(self) -> List[CheckResult]:
        out: List[CheckResult] = []
        cfg = self.params.get('realtime_heartbeat') or {}
        if not cfg:
            return out
        db = _resolve(cfg.get('db', 'data/store_sys_realtime.db'))
        table = cfg.get('table', 'realtime_daily_snapshot')
        stale_min = float(cfg.get('write_stale_minutes', 5))
        if not db.exists():
            return [self._make_result('critical', f"实时库不存在: {db}",
                                      {'db': str(db)}, False, metric='rt:db_exists')]
        try:
            conn = _sqlite_readonly(db)
            try:
                row = conn.execute(
                    f"select max(trade_date), count(*) from {table}").fetchone()
                latest_date, total = row[0], row[1] or 0
                today = datetime.now().strftime('%Y-%m-%d')
                trading = _is_trading_day(datetime.now())

                # 心跳 1：交易日最新 trade_date==今天
                # DS-DEV-018 返工：区分「交易时段」与「非交易时段」。
                #   交易时段（09:25~15:05 交易日）无当日数据 → CRITICAL（应已开盘写入）；
                #   非交易时段（当日 09:25 前 / 15:00 后 / 周末 / 节假日）无当日数据 → INFO
                #   （当日尚未开盘或已收盘，无当日数据是正常的）。
                in_sess_now = _in_session(datetime.now())
                if trading and latest_date != today:
                    if in_sess_now:
                        out.append(self._make_result(
                            'critical',
                            f"实时库心跳异常：最新 trade_date={latest_date}，今天={today}"
                            f"（交易时段无当日数据）",
                            {'latest_trade_date': latest_date, 'today': today,
                             'in_session': True},
                            False, metric='rt:trade_date'))
                    else:
                        out.append(self._make_result(
                            'info',
                            f"实时库心跳正常（非交易时段）：最新 trade_date={latest_date}，"
                            f"今天={today}（非交易时段无当日数据属预期）",
                            {'latest_trade_date': latest_date, 'today': today,
                             'in_session': False},
                            True, metric='rt:trade_date'))
                else:
                    out.append(self._make_result(
                        'info', f"实时库当日心跳正常：latest trade_date={latest_date}，总行数={total}",
                        {'latest_trade_date': latest_date, 'rows': total},
                        True, metric='rt:trade_date'))

                # 心跳 2：交易时段写入增量（max ingested_at 距今）
                if _in_session(datetime.now()):
                    r2 = conn.execute(
                        f"select max(ingested_at) from {table} where trade_date=?",
                        (today,)).fetchone()
                    max_ing = r2[0] if r2 else None
                    if not max_ing:
                        out.append(self._make_result(
                            'critical', "交易时段内当日无 ingested_at 记录（RealtimePoll 未在写入）",
                            {'today': today}, False, metric='rt:write_delta'))
                    else:
                        try:
                            dt = datetime.fromisoformat(str(max_ing).replace('Z', '+00:00'))
                            if dt.tzinfo:
                                dt = dt.astimezone().replace(tzinfo=None)
                            age_min = (datetime.now() - dt).total_seconds() / 60.0
                        except Exception:
                            age_min, dt = float('inf'), None
                        if age_min > stale_min:
                            out.append(self._make_result(
                                'warning',
                                f"交易时段 RealtimePoll 写入停滞：最新 ingested_at={max_ing}（{age_min:.1f} 分钟前 > {stale_min:.0f}）",
                                {'max_ingested_at': max_ing, 'age_minutes': round(age_min, 1)},
                                False, metric='rt:write_delta'))
                        else:
                            out.append(self._make_result(
                                'info', f"RealtimePoll 写入正常：最新 ingested_at={max_ing}（{age_min:.1f} 分钟前）",
                                {'max_ingested_at': max_ing, 'age_minutes': round(age_min, 1)},
                                True, metric='rt:write_delta'))
            finally:
                conn.close()
        except Exception as e:
            out.append(self._make_result('critical', f"实时库心跳查询异常: {e}",
                                         {'error': str(e)}, False, metric='rt:query'))
        return out

    def _table_freshness(self) -> List[CheckResult]:
        out: List[CheckResult] = []
        for tc in self.params.get('tables', []) or []:
            table = tc.get('table') or tc.get('name', '')
            col = tc.get('date_column', '')
            db = _resolve(tc.get('db', 'data/fusiontrader.db'))
            max_age_h = float(tc.get('max_age_hours', 48))
            metric = f"table:{table}"
            if not db.exists():
                out.append(self._make_result('warning', f"库文件不存在: {db}",
                                             {'table': table}, False, metric=metric))
                continue
            try:
                conn = _sqlite_readonly(db)
                try:
                    latest = conn.execute(
                        f"select max({col}) from {table}").fetchone()[0]
                finally:
                    conn.close()
                if latest is None:
                    out.append(self._make_result('critical', f"表 {table} 为空（{col} 无值）",
                                                 {'table': table}, False, metric=metric))
                    continue
                s = str(latest)
                # 兼容 '2026-11-24' / '2026-11-23 17:27:09' / ISO 带 T / 紧凑 20261120
                dt = None
                for fmt in ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S',
                            '%Y-%m-%d', '%Y%m%d'):
                    try:
                        dt = datetime.strptime(s, fmt)
                        break
                    except ValueError:
                        continue
                if dt is None:
                    out.append(self._make_result('warning', f"表 {table} 最新值无法解析: {s}",
                                                 {'table': table, 'latest': s}, False, metric=metric))
                    continue
                if len(s) in (8, 10):
                    # 纯日期列：按「距今天的工作日滞后」评估（日线类通常 T+1~T+2 落库，
                    # 用小时龄会必然误报——DS-DE-154 去噪音要求）。滞后 ≤1 工作日=info，
                    # ≤max_age_days=warning，更久=critical。
                    lag = 0
                    d = dt.date()
                    today_d = datetime.now().date()
                    while d < today_d:
                        d += timedelta(days=1)
                        if d.weekday() < 5:
                            lag += 1
                    max_age_days = float(tc.get('max_age_days', max_age_h / 24.0))
                    if lag <= 1:
                        level, passed = 'info', True
                    elif lag <= max_age_days:
                        level, passed = 'warning', False
                    else:
                        level, passed = 'critical', False
                    out.append(self._make_result(
                        level, f"表 {table}.{col} 最新={s}（滞后 {lag} 个工作日，容忍 {max_age_days:.0f}）",
                        {'table': table, 'latest': s, 'workday_lag': lag}, passed, metric=metric))
                    continue
                age_h = (datetime.now() - dt).total_seconds() / 3600.0
                if age_h > max_age_h + self.thresholds.get('critical_hours_overdue', 24):
                    level, passed = 'critical', False
                elif age_h > max_age_h:
                    level, passed = 'warning', False
                else:
                    level, passed = 'info', True
                out.append(self._make_result(
                    level, f"表 {table}.{col} 最新={s}（距今约 {age_h:.1f}h，阈值 {max_age_h:.0f}h）",
                    {'table': table, 'latest': s, 'age_hours': round(age_h, 1),
                     'max_age_hours': max_age_h}, passed, metric=metric))
            except Exception as e:
                out.append(self._make_result('critical', f"表 {table} 新鲜度查询异常: {e}",
                                             {'table': table, 'error': str(e)}, False, metric=metric))
        return out

    def check(self) -> List[CheckResult]:
        return self._realtime_heartbeat() + self._table_freshness()


# ---------------------------------------------------------------------------
# R-4 · L2 业务指标六项（全部只读探测）
# ---------------------------------------------------------------------------
class L2BusinessMetricsChecker(Checker):
    """L2 七项业务数据质量指标。

    1. dsde116_zero_sample  最近一轮样本行数 =0 → critical（R-3 硬判据）
    2. dsde116_coverage      最近采样日有样本的票数 / 应有票数 <100% → warning
    3. dsde118_write_rows    最近 run 批次 change_count>0 行数 =0 → warning
    4. dsde118_s5_pass       最近 run 批次 actual_disclosure_date 非空率 <95% → warning
    5. rt_poll_coverage      当日 realtime_daily_snapshot distinct code / 预期池 <95% → warning
    6. rt_poll_degrade       最新批次 source 非 realtime（如 post_close）占比 >0% → warning
    7. chain_manifest        DS-DE-261 统一 run manifest 链全景（只读扫，禁写）：
       失败清单 → warning / 漏步（对照 daily_chain 期望步骤缺失）→ critical /
       manifest 缺失或为空 → warning「无链记录」（禁静默，R5/N-5 同源）
    """

    def _dsde116(self) -> List[CheckResult]:
        out: List[CheckResult] = []
        d = _resolve(self.params.get('dsde116_dir', 'data/dsde116'))
        expected = int(self.params.get('dsde116_expected_stocks', 3))
        files = sorted(d.glob('samples_*.jsonl'),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            return [self._make_result('critical', "DSDE116 无任何样本文件",
                                      {'dir': str(d)}, False, metric='l2:dsde116_zero_sample')]
        # 最近一轮 = 最新 mtime 文件所在采样日（文件名 samples_<date>_<code>.jsonl）
        # 注意：mtime 差异≠ 采样日差异（本次盲区来源：break日期文件很旧，但最近 mtime 是上周样本）
        latest = files[0]
        m = re.match(r'samples_(\d{4}-\d{2}-\d{2})_(\S+)\.jsonl$', latest.name)
        sample_date = m.group(1) if m else ''
        # 新增：断链判据——交易日且已过当日采样点（>09:31），样本日≠今天 → critical
        now = datetime.now()
        sample_cutoff = now.replace(hour=9, minute=31, second=0, microsecond=0)
        # DS-DEV-023 R-3：交易日判定改用 trade_calendar（周末/节假日不误报断链）；
        # 日历不可读或超出覆盖 → unknown，退回工作日粗判（宁可告警，不静默降级）。
        cal_state = _trading_calendar_state(
            now, _resolve(self.params.get('prod_db', 'data/fusiontrader.db')))
        is_td = _is_trading_day(now) if cal_state == 'unknown' else (cal_state == 'open')
        if is_td and now > sample_cutoff:
            if sample_date != now.strftime('%Y-%m-%d'):
                # 交易时段内且最新样本非今天 → 断链，报 critical
                return [self._make_result('critical',
                    f"DSDE116 今日断链：交易时段内（{now.strftime('%H:%M')}），最新样本{sample_date} ≠ 今天{now.strftime('%Y-%m-%d')}",
                    {'file': latest.name, 'sample_date': sample_date,
                     'today': now.strftime('%Y-%m-%d'), 'calendar': cal_state},
                    False, metric='l2:dsde116_stale')]
        day_files = [f for f in files if sample_date and f.name.startswith(f'samples_{sample_date}_')]
        rows = sum(1 for _ in open(latest, encoding='utf-8', errors='ignore'))
        total_rows = sum(sum(1 for _ in open(f, encoding='utf-8', errors='ignore')) for f in day_files)

        if rows == 0:
            out.append(self._make_result('critical',
                                         f"DSDE116 单轮零样本：最新文件 {latest.name} 行数=0",
                                         {'file': latest.name, 'lines': 0}, False,
                                         metric='l2:dsde116_zero_sample'))
        else:
            out.append(self._make_result('info',
                                         f"DSDE116 单轮样本正常：{latest.name} {rows} 行"
                                         f"（采样日 {sample_date} 共 {len(day_files)} 只票 {total_rows} 行）",
                                         {'file': latest.name, 'lines': rows,
                                          'sample_date': sample_date}, True,
                                         metric='l2:dsde116_zero_sample'))

        n = len(day_files)
        ratio = n / expected if expected else 0
        if ratio < self.thresholds.get('coverage_min_ratio', 1.0):
            out.append(self._make_result('warning',
                                         f"DSDE116 采样覆盖率 {n}/{expected}（{ratio:.0%}）< 100%",
                                         {'have': n, 'expected': expected, 'date': sample_date},
                                         False, metric='l2:dsde116_coverage'))
        else:
            out.append(self._make_result('info',
                                         f"DSDE116 采样覆盖率 {n}/{expected}（{ratio:.0%}）",
                                         {'have': n, 'expected': expected}, True,
                                         metric='l2:dsde116_coverage'))
        return out

    def _dsde118(self) -> List[CheckResult]:
        out: List[CheckResult] = []
        db = _resolve(self.params.get('prod_db', 'data/fusiontrader.db'))
        tbl = 'stock_disclosure_schedule'
        try:
            conn = _sqlite_readonly(db)
            try:
                as_of = conn.execute(f"select max(as_of) from {tbl}").fetchone()[0]
                if not as_of:
                    return [self._make_result('critical', f"表 {tbl} 为空，DSDE118 从未写入",
                                              {}, False, metric='l2:dsde118')]
                batch, changed, s5_ok = conn.execute(
                    f"select count(*),"
                    f"sum(case when change_count>0 then 1 else 0 end),"
                    f"sum(case when actual_disclosure_date is not null and actual_disclosure_date<>'' then 1 else 0 end) "
                    f"from {tbl} where as_of=?", (as_of,)).fetchone()
            finally:
                conn.close()

            if (changed or 0) == 0:
                out.append(self._make_result('warning',
                                             f"DSDE118 最近 run（as_of={as_of}）新增/更新行数=0（批次 {batch} 行）",
                                             {'as_of': as_of, 'batch': batch, 'changed': 0},
                                             False, metric='l2:dsde118_write_rows'))
            else:
                out.append(self._make_result('info',
                                             f"DSDE118 最近 run（as_of={as_of}）{batch} 行，其中 change_count>0 共 {changed} 行",
                                             {'as_of': as_of, 'batch': batch, 'changed': changed},
                                             True, metric='l2:dsde118_write_rows'))

            s5_ratio = (s5_ok or 0) / batch if batch else 0
            min_pass = self.thresholds.get('s5_min_pass_rate', 0.95)
            if s5_ratio < min_pass:
                out.append(self._make_result('warning',
                                             f"DSDE118 S5 通过率 {s5_ratio:.2%} < {min_pass:.0%}（as_of={as_of}）",
                                             {'as_of': as_of, 'ratio': round(s5_ratio, 4)},
                                             False, metric='l2:dsde118_s5_pass'))
            else:
                out.append(self._make_result('info',
                                             f"DSDE118 S5 通过率 {s5_ratio:.2%}（as_of={as_of}，{s5_ok}/{batch}）",
                                             {'ratio': round(s5_ratio, 4)}, True,
                                             metric='l2:dsde118_s5_pass'))
        except Exception as e:
            out.append(self._make_result('critical', f"DSDE118 指标查询异常: {e}",
                                         {'error': str(e)}, False, metric='l2:dsde118'))
        return out

    def _realtime_poll(self) -> List[CheckResult]:
        out: List[CheckResult] = []
        cfg = {}
        for t in self.params.get('tables', []) or []:
            pass  # 复用 rt db 路径配置（见 YAML realtime_db）
        db = _resolve(self.params.get('realtime_db', 'data/store_sys_realtime.db'))
        tbl = 'realtime_daily_snapshot'
        pool = int(self.params.get('rt_expected_pool', 2728))
        cov_min = self.thresholds.get('rt_coverage_min_ratio', 0.95)
        deg_max = self.thresholds.get('rt_degrade_max_ratio', 0.0)
        try:
            conn = _sqlite_readonly(db)
            try:
                today = datetime.now().strftime('%Y-%m-%d')
                latest_date = conn.execute(f"select max(trade_date) from {tbl}").fetchone()[0]
                if not latest_date:
                    return [self._make_result('critical', "实时快照表为空",
                                              {}, False, metric='l2:rt_poll_coverage')]
                q_date = today if _is_trading_day(datetime.now()) and latest_date == today else latest_date
                codes = conn.execute(
                    f"select count(distinct code) from {tbl} where trade_date=?",
                    (q_date,)).fetchone()[0]
                ratio = codes / pool if pool else 0
                lvl = 'info' if ratio >= cov_min else 'warning'
                out.append(self._make_result(
                    lvl, f"RealtimePoll 覆盖率 {codes}/{pool}（{ratio:.1%}，trade_date={q_date}）",
                    {'codes': codes, 'pool': pool, 'trade_date': q_date},
                    ratio >= cov_min, metric='l2:rt_poll_coverage'))

                # 降级率：最新批次（max ingested_at 同刻）source 非 realtime 占比
                mx = conn.execute(f"select max(ingested_at) from {tbl} where trade_date=?",
                                  (q_date,)).fetchone()[0]
                if mx:
                    total_b, non_rt = conn.execute(
                        f"select count(*), sum(case when source<>'realtime' then 1 else 0 end) "
                        f"from {tbl} where trade_date=? and ingested_at=?",
                        (q_date, mx)).fetchone()
                    deg = (non_rt or 0) / total_b if total_b else 0
                    if deg > deg_max:
                        out.append(self._make_result(
                            'warning',
                            f"RealtimePoll 降级率 {deg:.1%}：最新批次（{mx}）{non_rt}/{total_b} 行非 realtime 源",
                            {'batch': mx, 'non_realtime': non_rt, 'total': total_b},
                            False, metric='l2:rt_poll_degrade'))
                    else:
                        out.append(self._make_result(
                            'info', f"RealtimePoll 最新批次（{mx}）{total_b} 行全部 realtime 源，无降级",
                            {'batch': mx, 'total': total_b}, True, metric='l2:rt_poll_degrade'))
            finally:
                conn.close()
        except Exception as e:
            out.append(self._make_result('critical', f"RealtimePoll 指标查询异常: {e}",
                                         {'error': str(e)}, False, metric='l2:rt_poll'))
        return out

    def _chain_manifest(self) -> List[CheckResult]:
        """DS-DE-261 · 统一 run manifest 链全景（只读扫，禁写 manifest——C3）。

        取 manifest 最新 trade_date（可 params.chain_manifest_trade_date 指定）的行，
        同 step 重跑取 ts 最新一行后聚合：总步数/ok/fail/skip + 失败清单 + 漏步
        （对照 config/daily_chain.yaml 期望步骤）。manifest 缺失/为空 → 明确报
        「无链记录」（禁静默，R5/N-5 同源）。
        """
        out: List[CheckResult] = []
        mf = _resolve(self.params.get('run_manifest_path', 'data/monitor/run_manifest.jsonl'))
        chain_cfg = _resolve(self.params.get('daily_chain_config', 'config/daily_chain.yaml'))
        if not mf.exists():
            return [self._make_result(
                'warning', f"无链记录：run manifest 不存在（{mf}）——链尚未产出，非静默",
                {'manifest': str(mf), 'exists': False}, False, metric='l2:chain_panorama')]
        rows, n_bad = [], 0
        with open(mf, encoding='utf-8', errors='ignore') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    n_bad += 1
        if not rows:
            return [self._make_result(
                'warning', f"无链记录：run manifest 为空（{mf}）——链尚未产出，非静默",
                {'manifest': str(mf), 'exists': True, 'lines': 0}, False,
                metric='l2:chain_panorama')]
        fixed = self.params.get('chain_manifest_trade_date')
        target = str(fixed) if fixed else max(str(r.get('trade_date', '')) for r in rows)
        day = [r for r in rows if str(r.get('trade_date', '')) == target]
        by_step: Dict[str, dict] = {}
        for r in day:
            sid = str(r.get('step_id', ''))
            if not sid:
                continue
            prev = by_step.get(sid)
            if prev is None or str(r.get('ts', '')) >= str(prev.get('ts', '')):
                by_step[sid] = r
        oks = sorted(s for s, r in by_step.items() if r.get('status') == 'ok')
        fails = {s: r for s, r in sorted(by_step.items()) if r.get('status') == 'fail'}
        skips = sorted(s for s, r in by_step.items() if r.get('status') == 'skip')
        expected, exp_err = [], None
        try:
            cc = yaml.safe_load(chain_cfg.read_text(encoding='utf-8')) or {}
            expected = [str(s.get('id')) for s in (cc.get('steps') or []) if s.get('id')]
        except Exception as e:
            exp_err = str(e)[:80]
        missing = [s for s in expected if s not in by_step]
        summary = {'trade_date': target, 'manifest': str(mf), 'n_steps': len(by_step),
                   'ok': len(oks), 'fail': len(fails), 'skip': len(skips),
                   'expected_steps': len(expected), 'missing_steps': missing,
                   'bad_lines': n_bad}
        # ① 失败清单（S5 链内已 critical 过，监控侧 warning 提供可见性）
        if fails:
            fail_list = [f"{s}（{str(r.get('note', ''))[:60]}）" for s, r in fails.items()]
            out.append(self._make_result(
                'warning', f"链失败步骤 {len(fails)}：{'、'.join(fail_list)}（trade_date={target}）",
                {**summary, 'fail_detail': {s: str(r.get('note', ''))[:120]
                                            for s, r in fails.items()}},
                False, metric='l2:chain_fail'))
        else:
            out.append(self._make_result(
                'info', f"链无失败步骤（trade_date={target}，ok={len(oks)} skip={len(skips)}）",
                summary, True, metric='l2:chain_fail'))
        # ② 漏步告警（任一期望步骤在 manifest 无行 → critical，非静默）
        if missing:
            out.append(self._make_result(
                'critical', f"链跑漏步：{len(missing)} 步 manifest 缺失"
                f"（trade_date={target}）：{'、'.join(missing)}",
                {**summary, 'missing_steps': missing}, False, metric='l2:chain_missing_step'))
        elif exp_err:
            out.append(self._make_result(
                'warning', f"链期望步骤不可读（{chain_cfg}）：{exp_err}——漏步检查本轮跳过（非静默）",
                {**summary, 'expected_config_error': exp_err}, False,
                metric='l2:chain_missing_step'))
        else:
            out.append(self._make_result(
                'info', f"链 {len(by_step)}/{len(expected)} 步齐，无漏步（trade_date={target}）",
                summary, True, metric='l2:chain_missing_step'))
        # ③ 全景聚合（总步数/ok/fail/skip 一眼读）
        clean = not fails and not missing
        out.append(self._make_result(
            'info' if clean else 'warning',
            f"链全景 trade_date={target}：{len(by_step)} 步 ok={len(oks)} "
            f"fail={len(fails)} skip={len(skips)} 缺失={len(missing)}",
            summary, clean, metric='l2:chain_panorama'))
        return out

    def check(self) -> List[CheckResult]:
        return self._dsde116() + self._dsde118() + self._realtime_poll() + self._chain_manifest()


# ---------------------------------------------------------------------------
# 保留项：以下四个通用运维检查器（DS-DE-152 框架，粗评认可，不推翻）
# ---------------------------------------------------------------------------
class DiskSpaceChecker(Checker):
    """磁盘空间检查（Windows GetDiskFreeSpaceExW，DS-DE-152 已验证）"""

    def check(self) -> List[CheckResult]:
        results = []
        for path in self.params.get('paths', ['C:/']):
            try:
                path_obj = _resolve(path)
                probe = path_obj if path_obj.exists() else ROOT
                if os.name == 'nt':
                    import ctypes
                    free_bytes = ctypes.c_ulonglong(0)
                    total_bytes = ctypes.c_ulonglong(0)
                    ctypes.windll.kernel32.GetDiskFreeSpaceExW(
                        ctypes.c_wchar_p(str(probe)), None,
                        ctypes.byref(total_bytes), ctypes.byref(free_bytes))
                    free_gb = free_bytes.value / (1024 ** 3)
                else:
                    stat = os.statvfs(str(probe))
                    free_gb = (stat.f_bavail * stat.f_frsize) / (1024 ** 3)
                if free_gb < self.thresholds.get('critical_free_gb', 5):
                    level = 'critical'
                elif free_gb < self.thresholds.get('warning_free_gb', 10):
                    level = 'warning'
                else:
                    level = 'info'
                results.append(self._make_result(
                    level, f"路径 {path} 剩余空间 {free_gb:.1f} GB",
                    {'path': path, 'free_gb': round(free_gb, 2)},
                    free_gb >= self.params.get('min_free_gb', 5), metric=f"disk:{path}"))
            except Exception as e:
                results.append(self._make_result('critical', f"磁盘检查异常 {path}: {e}",
                                                 {'path': path, 'error': str(e)}, False,
                                                 metric=f"disk:{path}"))
        return results


class DatabaseSizeChecker(Checker):
    """数据库大小异常增长检查"""

    def check(self) -> List[CheckResult]:
        results = []
        for db_path in self.params.get('db_paths', []):
            try:
                path_obj = _resolve(db_path)
                if not path_obj.exists():
                    results.append(self._make_result('warning', f"数据库文件不存在: {db_path}",
                                                     {'path': db_path}, False, metric=f"db_size:{db_path}"))
                    continue
                current_size_mb = path_obj.stat().st_size / (1024 * 1024)
                last_size = self.state_manager.load(self.task_name, f"{db_path}_size", 0)
                last_time = self.state_manager.load(self.task_name, f"{db_path}_time", 0)
                current_time = time.time()
                hours_elapsed = (current_time - last_time) / 3600 if last_time else 0
                growth = (current_size_mb - last_size) / hours_elapsed if hours_elapsed > 0 else 0
                self.state_manager.save(self.task_name, f"{db_path}_size", current_size_mb)
                self.state_manager.save(self.task_name, f"{db_path}_time", current_time)
                if growth > self.thresholds.get('critical_growth_mb_per_hour', 100):
                    level = 'critical'
                elif growth > self.thresholds.get('warning_growth_mb_per_hour', 50):
                    level = 'warning'
                else:
                    level = 'info'
                results.append(self._make_result(
                    level, f"数据库 {path_obj.name} 当前 {current_size_mb:.1f} MB，增长率 {growth:.1f} MB/h",
                    {'path': db_path, 'size_mb': round(current_size_mb, 2),
                     'growth_mb_per_hour': round(growth, 2)},
                    level == 'info', metric=f"db_size:{db_path}"))
            except Exception as e:
                results.append(self._make_result('critical', f"数据库大小检查异常: {e}",
                                                 {'path': str(db_path), 'error': str(e)}, False,
                                                 metric=f"db_size:{db_path}"))
        return results


class LogErrorRateChecker(Checker):
    """日志错误率检查"""

    def check(self) -> List[CheckResult]:
        total_errors = 0
        kws = self.params.get('error_keywords', ['ERROR', 'Exception', 'Traceback'])
        window = self.params.get('window_seconds', 300)
        for log_dir in self.params.get('log_dirs', []):
            dir_path = _resolve(log_dir)
            if not dir_path.exists():
                continue
            for log_file in dir_path.rglob('*.log'):
                try:
                    if not log_file.is_file():
                        continue
                    if time.time() - log_file.stat().st_mtime > window:
                        continue
                    with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                        for line in f:
                            if any(k.lower() in line.lower() for k in kws):
                                total_errors += 1
                except Exception:
                    pass
        if total_errors >= self.thresholds.get('critical_count_per_window', 20):
            level = 'critical'
        elif total_errors >= self.thresholds.get('warning_count_per_window', 5):
            level = 'warning'
        else:
            level = 'info'
        return [self._make_result(level, f"最近 {window}s 窗口内错误日志 {total_errors} 条",
                                  {'total_errors': total_errors, 'window_seconds': window},
                                  total_errors < self.thresholds.get('warning_count_per_window', 5),
                                  metric='log_error_rate')]


class MemoryUsageChecker(Checker):
    """内存使用检查"""

    def check(self) -> List[CheckResult]:
        results = []
        for pc in self.params.get('processes', []):
            pattern = pc.get('pattern', '')
            max_mb = pc.get('max_mb', 1000)
            if not pattern:
                continue
            total_mb = 0.0
            count = 0
            try:
                for proc in psutil.process_iter(['pid', 'name', 'cmdline', 'memory_info']):
                    try:
                        cmdline = ' '.join(proc.info['cmdline'] or [])
                        if pattern.lower() in cmdline.lower() or \
                                re.search(pattern, proc.info['name'] or ''):
                            total_mb += proc.info['memory_info'].rss / (1024 * 1024)
                            count += 1
                    except (psutil.NoSuchProcess, psutil.AccessDenied, AttributeError):
                        continue
                if count == 0:
                    results.append(self._make_result('info', f"无匹配进程: {pattern}（未运行）",
                                                     {'pattern': pattern}, True, metric=f"mem:{pattern}"))
                    continue
                budget = max_mb * count
                level = 'critical' if total_mb > budget else ('warning' if total_mb > 0.8 * budget else 'info')
                results.append(self._make_result(level,
                                                 f"进程组 {pattern} 共 {count} 个，总内存 {total_mb:.0f} MB（预算 {budget:.0f} MB）",
                                                 {'pattern': pattern, 'count': count,
                                                  'total_mb': round(total_mb, 1)},
                                                 level == 'info', metric=f"mem:{pattern}"))
            except Exception as e:
                results.append(self._make_result('critical', f"内存检查异常: {e}",
                                                 {'pattern': pattern, 'error': str(e)}, False,
                                                 metric=f"mem:{pattern}"))
        return results


# ---------------------------------------------------------------------------
# DS-DE-214 · 告警去重引擎（独立成类，供 MonitorRunner 复用 + 单测直接 import）
#   维度一 分级别：WARNING 30 分钟窗口去重；CRITICAL 无去重窗口但改心跳。
#   维度二 持续态：同一 CRITICAL 持续期间每 critical_heartbeat_hours 发一次心跳，
#          永不永久静默（心跳间隔内仅抑制，heartbeat_count 持续累计留痕）。
#   维度三 恢复确认：上一级别 warning/critical 且本轮 passed → 放行 resolved 事件。
#   时钟与状态目录可注入（单测用可控时钟，不 mock datetime 模块）。
# ---------------------------------------------------------------------------
class AlertDedup:
    STATE_FILE_PREFIX = "alert_state_"

    def __init__(self, config_watcher, state_dir: Optional[Path] = None, now_fn=None):
        self.config_watcher = config_watcher
        self._state_dir_override = Path(state_dir) if state_dir else None   # None = 读配置
        self._now = now_fn or datetime.now

    # ---------------- 配置 ----------------
    def config(self) -> dict:
        """读取去重配置（热加载）；兼容旧字段 alert_dedup_minutes。"""
        cfg = self.config_watcher.get() or {}
        dedup = (cfg.get('global') or {}).get('alert_dedup', {}) or {}
        warning_min = dedup.get('warning_minutes')
        if warning_min is None:
            warning_min = (cfg.get('global') or {}).get('alert_dedup_minutes', 30)
        return {
            'warning_minutes': float(warning_min),
            'critical_heartbeat_hours': float(dedup.get('critical_heartbeat_hours', 1)),
            'resolve_notify': bool(dedup.get('resolve_notify', True)),
            'state_dir': dedup.get('state_dir', 'data/monitor/alert_state'),
        }

    # ---------------- 状态读写 ----------------
    def _resolve_state_dir(self) -> Path:
        d = self._state_dir_override or _resolve(str(self.config()['state_dir']))
        return Path(d)

    def state_file(self, task_name: str, metric: str) -> Path:
        key = re.sub(r'[^A-Za-z0-9_一-鿿-]', '_', f"{task_name}_{metric}")
        if len(key) > 80:
            key = key[:60] + "_" + hashlib.md5(key.encode('utf-8')).hexdigest()[:12]
        return self._resolve_state_dir() / f"{self.STATE_FILE_PREFIX}{key}.json"

    def load(self, task_name: str, metric: str) -> dict:
        f = self.state_file(task_name, metric)
        try:
            if f.exists():
                with open(f, 'r', encoding='utf-8') as fp:
                    return json.load(fp)
        except Exception as e:
            print(f"告警状态读取失败（按无状态处理，放行告警）: {e}")
            return {}
        return {}

    def save(self, task_name: str, metric: str, state: dict) -> None:
        f = self.state_file(task_name, metric)
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix('.json.tmp')
            tmp.write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8')
            tmp.replace(f)
        except Exception as e:
            print(f"告警状态保存失败: {e}")

    # ---------------- 判定 ----------------
    def should_alert(self, result: CheckResult) -> bool:
        """返回 True=放行推送；结果为 resolved 时会把 details['resolved'] 置 True。"""
        metric = str(result.details.get('metric', result.check_type))
        cfg = self.config()
        state = self.load(result.task_name, metric) or {}
        now = self._now()
        last_level = state.get('last_level')
        last_alert_str = state.get('last_alert_time')

        def _parse(s):
            try:
                return datetime.fromisoformat(s) if s else None
            except Exception:
                return None

        # 维度三：恢复确认（上一级别异常且本轮 passed → resolved 事件）
        if last_level in ('warning', 'critical') and result.passed:
            if cfg['resolve_notify']:
                result.details['resolved'] = True
                result.details['previous_level'] = last_level
                state['last_level'] = 'resolved'
                # DS-QA-128 缺陷2：恢复时刻不得作为下一次 WARNING 的去重锚点，
                # 否则恢复后 10min 内复发的 WARNING 会被 30min 窗口吞掉。
                state['last_alert_time'] = None
                state['last_resolved_time'] = now.isoformat(timespec='seconds')
                state['heartbeat_count'] = 0
                self.save(result.task_name, metric, state)
                return True
            state['last_level'] = None
            state['last_alert_time'] = None
            state['heartbeat_count'] = 0
            self.save(result.task_name, metric, state)
            return False

        if result.level == 'info':
            return False  # info 不告警，只落日志

        # 维度一：WARNING → 30 分钟窗口去重
        if result.level == 'warning':
            last_alert = _parse(last_alert_str)
            if last_alert and (now - last_alert).total_seconds() < cfg['warning_minutes'] * 60:
                # 窗口内抑制推送，但必须记录当前级别（不刷新推送时刻）：
                # 使随后的 CRITICAL 升级命中「升级立即放行」，避免升级被吞（DS-QA-128 缺陷1）。
                state['last_level'] = 'warning'
                state['suppressed_count'] = int(state.get('suppressed_count', 0)) + 1
                self.save(result.task_name, metric, state)
                return False
            state['last_level'] = 'warning'
            state['last_alert_time'] = now.isoformat(timespec='seconds')
            state['heartbeat_count'] = 0
            self.save(result.task_name, metric, state)
            return True

        # 维度二：CRITICAL → 持续态心跳（首次必报；之后每 critical_heartbeat_hours 报一次）
        if result.level == 'critical':
            last_alert = _parse(last_alert_str)
            if last_level == 'critical' and last_alert is not None:
                elapsed_h = (now - last_alert).total_seconds() / 3600.0
                if elapsed_h < cfg['critical_heartbeat_hours']:
                    # 心跳间隔内：仅抑制本轮推送，状态与计数照常留痕（不静默化）
                    state['suppressed_count'] = int(state.get('suppressed_count', 0)) + 1
                    self.save(result.task_name, metric, state)
                    return False
            state['last_level'] = 'critical'
            state['last_alert_time'] = now.isoformat(timespec='seconds')
            state['heartbeat_count'] = int(state.get('heartbeat_count', 0)) + 1
            self.save(result.task_name, metric, state)
            result.details['heartbeat_count'] = state['heartbeat_count']
            return True

        return False


# ---------------------------------------------------------------------------
# 运行器（含 DS-DE-214 去重）
# ---------------------------------------------------------------------------
class MonitorRunner:
    CHECKERS: Dict[str, type] = {
        'systemd_unit_heartbeat': SystemdUnitHeartbeatChecker,
        'process_alive': ProcessAliveChecker,
        'disk_space': DiskSpaceChecker,
        'database_size': DatabaseSizeChecker,
        'log_error_rate': LogErrorRateChecker,
        'data_freshness': DataFreshnessChecker,
        'memory_usage': MemoryUsageChecker,
        'l2_business_metrics': L2BusinessMetricsChecker,
    }

    def __init__(self, config_path: Path = CONFIG_PATH):
        self.config_path = config_path
        self.config_watcher = ConfigWatcher(config_path)
        self.state_manager = StateManager(STATE_DIR)
        self._stop_event = threading.Event()
        self.alert_dedup = AlertDedup(self.config_watcher)

    # ---------------- DS-DE-214 去重（委托 AlertDedup） ----------------
    def should_alert(self, result: CheckResult) -> bool:
        """分级别窗口去重 + 持续态心跳 + 恢复确认，见 AlertDedup。"""
        return self.alert_dedup.should_alert(result)

    # ---------------- 主流程 ----------------
    def _get_checker(self, task_config: Dict) -> Optional[Checker]:
        cls = self.CHECKERS.get(task_config.get('type'))
        if not cls:
            print(f"未知检查类型: {task_config.get('type')}")
            return None
        return cls(task_config['name'], task_config, self.state_manager)

    def run_once(self, only_task: Optional[str] = None) -> List[CheckResult]:
        config = self.config_watcher.get()
        all_results: List[CheckResult] = []
        for task_config in config.get('tasks', []):
            if not task_config.get('enabled', True):
                continue
            if only_task and task_config.get('name') != only_task:
                continue
            checker = self._get_checker(task_config)
            if not checker:
                continue
            try:
                results = checker.check()  # 修正：原实现调了两次 check()
            except Exception as e:
                results = [CheckResult(
                    task_name=task_config['name'], check_type='SystemError',
                    timestamp=datetime.now().isoformat(timespec='seconds'),
                    level='critical', message=f"检查器异常: {e}",
                    details={'error': str(e), 'traceback': traceback.format_exc(),
                             'metric': 'system_error'}, passed=False)]
            for r in results:
                self._handle_result(r)
                all_results.append(r)
        return all_results

    def _handle_result(self, result: CheckResult):
        # 落文件（全量，含被去重的，suppressed 标记）
        log_file = LOG_DIR / f"monitor_{datetime.now().strftime('%Y%m%d')}.jsonl"
        if result.level in ('warning', 'critical'):
            # should_alert：分级别窗口去重 + 持续态心跳（DS-DE-214）
            result.suppressed = not self.should_alert(result)
        else:
            # info：仅用于探测恢复确认事件（上一级别异常且本轮 passed → resolved）
            self.should_alert(result)
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(asdict(result), ensure_ascii=False) + '\n')

        if result.details.get('resolved'):
            # 恢复确认：异常已解除，推 resolved（此前为 warning/critical，独立于去重窗口）
            print(f"[{result.timestamp}] ✅ [RESOLVED] {result.task_name}: "
                  f"{result.message}（此前 {result.details.get('previous_level', '?').upper()}）")
            self._send_notification(result)
            return

        if result.level in ('warning', 'critical'):
            if result.suppressed:
                print(f"[{result.timestamp}] 🔇 [去重] [{result.level.upper()}] "
                      f"{result.task_name}: {result.message}")
                return  # 窗口内 / 心跳间隔内不重复推送
            icon = {'warning': '⚠️', 'critical': '🔴'}.get(result.level, '📝')
            hb = result.details.get('heartbeat_count')
            hb_note = f"（持续态第 {hb} 次心跳）" if result.level == 'critical' and hb and hb > 1 else ''
            print(f"[{result.timestamp}] {icon} [{result.level.upper()}] "
                  f"{result.task_name}: {result.message}{hb_note}")
            self._send_notification(result)
        else:
            print(f"[{result.timestamp}] ℹ️ [INFO] {result.task_name}: {result.message}")

    def _send_notification(self, result: CheckResult):
        # DS-DE-260 §一.2：推送通道接通——正文按 notification_templates.default 填充，
        # 再注入 notify_cmd 占位符（{body}/{title}/{level}/{urgency}），推送与落文件双写。
        # 注：monitor 判定/去重逻辑（should_alert/_handle_result）禁动，本方法仅推送调用点。
        notify_cmd = os.environ.get('NOTIFY_CMD', '') or \
            str((self.config_watcher.get().get('global') or {}).get('notify_cmd', '') or '')
        if not notify_cmd:
            return
        try:
            tmpl = ((self.config_watcher.get().get('notification_templates') or {}) or {}).get('default')
            if tmpl:
                body = tmpl.format(
                    level=result.level.upper(),
                    timestamp=result.timestamp,
                    task_name=result.task_name,
                    message=result.message,
                    details=json.dumps(result.details, ensure_ascii=False)[:300],
                )
            else:
                body = f"[{result.level.upper()}] {result.task_name}: {result.message}"
            urgency = ('critical' if result.level == 'critical'
                       else ('normal' if result.level == 'warning' else 'low'))
            for ph, val in (
                ('{body}', body),
                ('{title}', f"FusionTrader {result.level.upper()} - {result.task_name}"),
                ('{level}', result.level.upper()),
                ('{urgency}', urgency),
            ):
                notify_cmd = notify_cmd.replace(ph, shlex.quote(val))
            proc = subprocess.run(notify_cmd, shell=True, timeout=10, capture_output=True)
            if proc.returncode != 0:
                # 推送失败不静默（§二）：告警已落文件（_handle_result 先行写入），此处如实上报
                print(f"通知发送失败(rc={proc.returncode}): "
                      f"{proc.stderr.decode('utf-8', 'ignore')[:200]}")
        except Exception as e:
            print(f"通知发送失败: {e}")

    def run_daemon(self, interval: int = 60):
        self._stop_event.clear()
        print(f"[{datetime.now().isoformat()}] 监控守护进程启动，检查间隔 {interval} 秒")
        while not self._stop_event.is_set():
            try:
                self.run_once()
            except Exception as e:
                print(f"监控轮次异常: {e}")
            self._stop_event.wait(interval)
        print(f"[{datetime.now().isoformat()}] 监控守护进程停止")

    def stop(self):
        self._stop_event.set()


def main():
    import argparse
    parser = argparse.ArgumentParser(description='FusionTrader 监控任务（DS-DE-154 返工版）')
    parser.add_argument('--once', action='store_true', help='执行一次检查并退出')
    parser.add_argument('--daemon', action='store_true', help='守护进程模式运行')
    parser.add_argument('--interval', type=int, default=60, help='守护进程检查间隔（秒）')
    parser.add_argument('--config', type=str, default=str(CONFIG_PATH), help='配置文件路径')
    parser.add_argument('--task', type=str, help='仅运行指定任务')
    args = parser.parse_args()

    runner = MonitorRunner(Path(args.config))
    if args.once:
        print(f"[{datetime.now().isoformat()}] 执行单次检查...")
        # 【DS-DE-224 R-1 退出码语义加固】检查正常完成（含告警/CRITICAL）= exit 0：
        #   systemd 不再标 failed；告警仍全量落 monitor_*.jsonl + alert_state（不丢）。
        #   仅脚本自身崩溃（检查无法完成，如配置加载异常致 run_once 抛错）= exit 1 + traceback。
        try:
            results = runner.run_once(only_task=args.task)
        except Exception:
            traceback.print_exc()
            sys.exit(1)
        passed = sum(1 for r in results if r.passed)
        total = len(results)
        print(f"完成: {passed}/{total} 通过（未通过项为告警，退出码 0——DS-DE-224 R-1）")
        sys.exit(0)
    elif args.daemon:
        runner.run_daemon(args.interval)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
