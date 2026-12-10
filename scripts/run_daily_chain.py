#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-239 · 每日数据链编排器 run_daily_chain（清单驱动 + 体检单 + 红黄绿报告）

把 10 个各自独立的 systemd timer 串成有前置判断、有失败感知的链。

设计要点（对齐派单 §二/§三/§四）：
  1. 清单驱动：不硬编码 S0~S5，逐条读 config/daily_chain.yaml（--config 可换清单）。
     加链=改清单不改代码（情形 A 加记录填 depends_on；B 不进链；C 另起清单传 --config）。
  2. 事件驱动 + 兜底：S0 收到达戳 data/_ready/<交易日>.done 启动；到达戳未到则阻塞等待，
     越过 21:30（runtime.deadline_local）仍未到 → 发兜底告警后退出（不再等）。
  3. 交易日判定：日期是否存在于 trade_calendar（禁 is_open、禁 weekday<5，调休会误判）。
     非交易日 → 静默退出（不写体检单、不发告警）。
  4. 失败传播：某环节失败，其下游标 skipped 并进告警；不阻塞不相关同级环节。
  5. S4 体检单 / S5 告警 must_run=true：无论前面哪步失败都执行（保证次日看得到体检单）。
  6. 缺数据返回 null 不返回 0；禁为让体检单变绿手写 SQL 插数（R1 红线）。
  7. 编排器自身禁写 PROD（fusiontrader.db 只读；体检单写独立 data/daily_chain/health.db）。

用法：
  python scripts/run_daily_chain.py run [--config config/daily_chain.yaml] [--trade-date YYYY-MM-DD]
      [--wait-stamp] [--wait-timeout-sec N]
  python scripts/run_daily_chain.py report [--days 10]
      一条命令输出最近 N 个交易日的红黄绿汇总表（json+md）。
  python scripts/run_daily_chain.py backfill --from YYYY-MM-DD --to YYYY-MM-DD
      指定区间回补（S1 带增量区间，S2 派生表按链重跑）。

硬约束：分钟线只检测不自动入库；禁挂 timer（第 5 件）；禁写 PROD；禁改 monitor_tasks.py。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# [DE-275 三层防护] 公共模块（编排逻辑本身零改动，仅入口守卫）
sys.path.insert(0, str(ROOT / "scripts"))
import _disk_guard  # noqa: E402
import _proc_lock   # noqa: E402

DEFAULT_CONFIG = ROOT / "config" / "daily_chain.yaml"


# ---------------------------------------------------------------- config ----
def load_config(cfg_path: Path) -> dict:
    import yaml
    return yaml.safe_load(cfg_path.read_text(encoding="utf-8"))


def resolve(p: str) -> Path:
    """清单内相对路径一律相对仓库根解析（不依赖 cwd）。"""
    q = Path(p)
    return q if q.is_absolute() else (ROOT / q)


# ------------------------------------------------------------ trade cal ----
def load_trade_calendar(cfg: dict) -> list[str]:
    db = resolve(cfg["runtime"]["trade_calendar_db"])
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.execute("PRAGMA busy_timeout=10000")  # 生产库有常驻写者（rt_realtime_poll），瞬时锁不崩
    con.execute("PRAGMA query_only=1")
    try:
        rows = con.execute("SELECT trade_date FROM trade_calendar ORDER BY trade_date").fetchall()
    finally:
        con.close()
    return [r[0] for r in rows]


def expected_trading_day(today: str, cal: list[str]) -> str:
    """盘后检测口径：today 是交易日→today；否则取最近一个 ≤today 的交易日。"""
    for d in reversed(cal):
        if d <= today:
            return d
    return None


def deadline_remaining_seconds(deadline_str: str = "21:30") -> int:
    """截止时刻距今剩余秒数（本地时钟）。已过截止返回 0。"""
    now = dt.datetime.now()
    try:
        h, m = map(int, str(deadline_str).split(":"))
    except (ValueError, AttributeError):
        h, m = 21, 30
    deadline = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if deadline <= now:
        return 0
    return int((deadline - now).total_seconds())


def lag_trading_days(latest: str, expected: str, cal: list[str]):
    """latest < expected 时统计两者间交易日数；latest 为空→None（缺数据返回 null 不返回 0）。"""
    if not latest:
        return None
    return len([d for d in cal if latest < d <= expected])


# --------------------------------------------------------------- health ----
class Health:
    """体检单表（独立 SQLite，禁写 PROD）。字段对齐派单 §二 R-2。"""

    def __init__(self, cfg: dict):
        self.db = resolve(cfg["storage"]["health_db"])
        self.table = cfg["storage"]["health_table"]
        self.report_dir = resolve(cfg["storage"]["report_dir"])
        self.db.parent.mkdir(parents=True, exist_ok=True)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self._init()

    def _init(self):
        con = sqlite3.connect(str(self.db))
        con.execute(f"""
            CREATE TABLE IF NOT EXISTS {self.table} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_date TEXT NOT NULL,
                check_type TEXT NOT NULL,
                table_name TEXT,
                step_id TEXT,
                latest_date TEXT,
                rows_total INTEGER,
                lag_days INTEGER,
                passed INTEGER NOT NULL,
                level TEXT NOT NULL,
                message TEXT,
                timestamp TEXT NOT NULL
            )""")
        con.commit()
        con.close()

    def insert(self, row: dict):
        con = sqlite3.connect(str(self.db))
        con.execute(
            f"INSERT INTO {self.table} "
            "(trade_date, check_type, table_name, step_id, latest_date, rows_total, "
            " lag_days, passed, level, message, timestamp) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (row["trade_date"], row["check_type"], row.get("table_name"),
             row.get("step_id"), row.get("latest_date"), row.get("rows_total"),
             row.get("lag_days"), 1 if row["passed"] else 0, row["level"],
             row.get("message"), row["timestamp"]))
        con.commit()
        con.close()

    def recent(self, days: int) -> list[dict]:
        con = sqlite3.connect(str(self.db))
        con.row_factory = sqlite3.Row
        try:
            dates = [r[0] for r in con.execute(
                f"SELECT DISTINCT trade_date FROM {self.table} ORDER BY trade_date DESC LIMIT ?",
                (days,)).fetchall()]
            out = []
            for d in sorted(dates):
                rows = con.execute(
                    f"SELECT * FROM {self.table} WHERE trade_date=? ORDER BY id", (d,)).fetchall()
                out.append({"trade_date": d,
                            "checks": [dict(r) for r in rows]})
            return out
        finally:
            con.close()


# --------------------------------------------------------------- notify ----
def send_alert(cfg: dict, title: str, message: str, level: str = "warning") -> dict:
    """S5 告警：NOTIFY_CMD 环境变量优先（占位符 {title}/{message}/{level}）；未配则仅落文件。"""
    env_key = cfg["notify"]["env"]
    fallback = resolve(cfg["notify"]["fallback_file"])
    cmd = os.environ.get(env_key, "").strip()
    dispatched = False
    if cmd:
        try:
            subprocess.run(cmd.format(title=title, message=message, level=level),
                           shell=True, timeout=10, capture_output=True)
            dispatched = True
        except Exception as e:  # noqa: BLE001
            message = f"{message}（NOTIFY_CMD 执行失败: {e}）"
    fallback.parent.mkdir(parents=True, exist_ok=True)
    with open(fallback, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": dt.datetime.now().isoformat(timespec="seconds"),
                            "level": level, "title": title, "message": message,
                            "dispatched": dispatched}, ensure_ascii=False) + "\n")
    return {"dispatched": dispatched, "level": level, "title": title, "message": message}


# ------------------------------------------------------------ freshness ----
def read_table_freshness(cfg: dict, table: str, expected: str, cal: list[str],
                         th: dict, db_override: str = None, detect_only: bool = False,
                         date_col: str = "trade_date") -> dict:
    """读单表最新日/行数/滞后 → 红黄绿。缺数据 latest_date=None、lag=None（禁返回 0）。
    db_override: 表不在 PROD（如 min_bar 在 store_sys_realtime.db）时指定其所在库。
    detect_only: 分钟线 detect_only 口径——表空/缺数据为设计基线，落 info 不告警。
    date_col（DS-DE-258 新增）：表新鲜度基准列，默认 trade_date（存量行为不变）；
      非 trade_date 表（如 stock_xdxr_event→ex_date、share_capital→change_date）由
      step.freshness.date_col 指定。"""
    db = resolve(db_override or cfg["runtime"]["trade_calendar_db"])
    # DS-DE-261 韧性（12-02/12-04 两晚崩链根因）：写方（rt_realtime_poll）持锁可 >10s，
    # 单次读抛 OperationalError 会炸穿 run_chain、run log 不落盘。
    # 退避重试 3 次（5/10/15s），仍失败则降级为 critical 结果行，链照常收尾落盘。
    con = None
    last_err = None
    for wait in (5, 10, 15):
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            con.execute("PRAGMA busy_timeout=10000")
            con.execute("PRAGMA query_only=1")
            exists = con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
            break
        except sqlite3.OperationalError as e:  # database is locked 等瞬时锁
            last_err = e
            if con is not None:
                con.close()
                con = None
            time.sleep(wait)
    if con is None:
        return {"table_name": table, "latest_date": None, "rows_total": None,
                "lag_days": None, "passed": False, "level": "critical",
                "message": f"表 {table} 读取失败（DB 锁定，重试 3 次仍失败: {last_err}）"}
    try:
        if not exists:
            return {"table_name": table, "latest_date": None, "rows_total": None,
                    "lag_days": None, "passed": not detect_only,
                    "level": "info" if detect_only else "critical",
                    "message": (f"表 {table} 不存在（{db.name}；detect_only 设计口径，非故障）"
                                if detect_only else f"表 {table} 不存在")}
        latest = con.execute(f"SELECT MAX({date_col}) FROM {table}").fetchone()[0]
        if detect_only:
            # DS-DE-288 PM-1215：detect_only 大表（如 min_bar 在 12GB store_sys_realtime.db）
            # 全表 COUNT(*) 会 I/O 挂死（>90s 不返回，S4 health 因此卡死）。改用最新日有界计数
            # （走 idx_min_bar_trade_date，实测 2.5s 级）——rows_total 仅信息性，判定用 latest_date/lag，口径不变。
            rows_total = con.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {date_col} = (SELECT MAX({date_col}) FROM {table})"
            ).fetchone()[0]
        else:
            rows_total = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        con.close()
    lag = lag_trading_days(latest, expected, cal)
    if lag is None:
        level, passed = "info", True
        msg = (f"{table} 无数据（latest_date=null；detect_only 设计口径，非故障）"
               if detect_only else f"{table} 无数据（latest_date=null）")
        if not detect_only:
            level, passed = "critical", False
    elif lag == 0:
        level, passed = "info", True
        msg = f"{table} 最新 {latest}，与预期 {expected} 齐平"
    elif lag >= th["critical_lag"]:
        level, passed = "critical", False
        msg = f"{table} 最新 {latest}，落后 {lag} 交易日（critical）"
    elif lag >= th["warning_lag"]:
        level, passed = "warning", False
        msg = f"{table} 最新 {latest}，落后 {lag} 交易日（warning）"
    else:
        level, passed = "info", True
        msg = f"{table} 最新 {latest}，落后 {lag} 交易日"
    return {"table_name": table, "latest_date": latest, "rows_total": rows_total,
            "lag_days": lag, "passed": passed, "level": level, "message": msg}


# ------------------------------------------------------------ step exec ----
def _exec_cmd(cmd: str) -> str:
    """清单命令首 token 为 python/python3 时替换为当前解释器。

    【DS-DE-241 整改 2026-12-01】systemd 环境 PATH 无 `python`（本机只有 python3/venv），
    裸 `python` 经 shell=True 执行必然 exit 127（python: not found）——链首跑前置修复。
    编排器由 .venv/bin/python 启动（service ExecStart 锁定），sys.executable 即 venv 解释器，
    各 step 依赖（pandas 等）与之一致；清单文件本身不改写，保持可移植。
    """
    parts = cmd.strip().split(None, 1)
    if parts and parts[0] in ("python", "python3"):
        return sys.executable + ((" " + parts[1]) if len(parts) > 1 else "")
    return cmd


def run_step_command(step: dict, target: str, chain_cfg: dict, backfill=None) -> dict:
    """type=command：子进程调用外部脚本。cmd 内 {backfill} 占位符在回补时替换为增量区间参数。"""
    cmd = step["cmd"]
    bf_arg = f" --force-start {backfill[0]} --force-end {backfill[1]}" if backfill else ""
    cmd = cmd.replace("{backfill}", bf_arg)
    cmd = _exec_cmd(cmd)
    t0 = time.time()
    try:
        # DS-DE-288：`--trade-date` 透传给需要目标日的 scheduled steps（默认 scheduled target=today）。
        env = os.environ.copy()
        env["DS_DE_TRADE_DATE"] = str(target)
        proc = subprocess.run(cmd, shell=True, cwd=str(ROOT), capture_output=True,
                              text=True, timeout=3600 * 3, env=env)
        return {"step_id": step["id"], "status": "ok" if proc.returncode == 0 else "failed",
                "returncode": proc.returncode, "elapsed_s": round(time.time() - t0, 1),
                "cmd": cmd, "tail": (proc.stdout or "")[-400:] + (proc.stderr or "")[-400:]}
    except subprocess.TimeoutExpired:
        return {"step_id": step["id"], "status": "failed",
                "elapsed_s": round(time.time() - t0, 1),
                "cmd": cmd, "note": "timeout after 3h（步骤超时，不阻塞后续步骤）"}


def run_step_minute(step: dict, target: str, chain_cfg: dict, backfill=None) -> dict:
    """type=minute_detect：只检测不入库（复用 dsde155 --minute-check 的本地文件抽样）。"""
    cmd = step.get("minute_cmd")
    if not cmd:
        return {"step_id": step["id"], "status": "skipped", "reason": "no minute_cmd"}
    cmd = _exec_cmd(cmd)
    t0 = time.time()
    log_dir = Path(ROOT) / "data" / "daily_chain"
    log_dir.mkdir(parents=True, exist_ok=True)
    # DS-DE-288 PM-1215: persist child stdout/stderr so the next F2 run retains the
    # root cause (previous run discarded them, leaving S3 failure unattributed).
    # Log-only addition: no judgment change, same returncode-based status.
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = log_dir / f"S3_minute_detect_{target}_{stamp}.log"
    try:
        with open(log_path, "w", encoding="utf-8") as lf:
            proc = subprocess.run(cmd, shell=True, cwd=str(ROOT), capture_output=True,
                                  text=True, timeout=1800)
            lf.write(f"cmd: {cmd}\nreturncode: {proc.returncode}\n")
            lf.write(f"--- stdout ---\n{proc.stdout}\n--- stderr ---\n{proc.stderr}\n")
        return {"step_id": step["id"], "status": "ok" if proc.returncode == 0 else "failed",
                "returncode": proc.returncode, "elapsed_s": round(time.time() - t0, 1),
                "cmd": cmd, "log_path": str(log_path),
                "note": "detect_only：min_bar=0 是设计口径，不自动入库"}
    except subprocess.TimeoutExpired:
        return {"step_id": step["id"], "status": "failed",
                "elapsed_s": round(time.time() - t0, 1),
                "cmd": cmd, "note": "timeout after 1800s（S3 分钟线检测超时，不阻塞后续步骤）"}


# ------------------------------------------------------------ main flow ----
def topological_order(steps: list[dict]) -> list[dict]:
    """按 depends_on 拓扑排序（清单顺序优先，稳定）。"""
    by_id = {s["id"]: s for s in steps}
    done, order = set(), []

    def visit(sid):
        if sid in done:
            return
        s = by_id.get(sid)
        if s is None:
            return
        for dep in s.get("depends_on", []):
            visit(dep)
        if sid not in done:
            done.add(sid)
            order.append(s)

    for s in steps:
        visit(s["id"])
    return order


def run_chain(cfg: dict, target: str, cal: list[str], backfill=None,
              wait_stamp: bool = False, wait_timeout: int = 0,
              only_steps: list[str] = None) -> dict:
    """执行整条链（非交易日已在 run() 拦截，不进这里）。返回运行摘要。

    only_steps（DS-DE-258 新增）：隔离验证模式——只执行指定 step（不跑依赖、不跑
    S4/S5 除非指定），跳过 S0 到达戳等待。default（None）行为与原先完全一致。
    """
    now = dt.datetime.now()
    ts = now.strftime("%Y%m%d_%H%M%S")
    steps = topological_order(cfg["steps"])
    th = cfg["freshness_thresholds"]
    ready_dir = resolve(cfg["runtime"]["ready_dir"])
    stamp_path = ready_dir / f"{target}.done"

    run_log = {"trade_date": target, "started_at": now.isoformat(timespec="seconds"),
               "backfill": list(backfill) if backfill else None, "steps": {}, "alerts": []}

    # ---- S0 到达戳（事件驱动起点）----
    s0 = next((s for s in steps if s["type"] == "arrival_stamp"), None)
    stamp_ok = False
    only = set(only_steps) if only_steps else None
    if s0 is not None:
        if only is not None:
            # DS-DE-258 隔离验证：--only-steps 跳过到达戳等待（不依赖整链就绪）
            stamp_ok = True
            run_log["steps"][s0["id"]] = {"status": "ok", "note": "only-steps 模式跳过到达戳等待",
                                          "stamp": str(stamp_path)}
        elif stamp_path.exists():
            stamp_ok = True
            run_log["steps"][s0["id"]] = {"status": "ok", "stamp": str(stamp_path)}
        elif backfill:
            # 回补历史区间：历史到达戳可能已不在（_ready 只留最新日），放行并记 note
            stamp_ok = True
            run_log["steps"][s0["id"]] = {"status": "ok", "note": "backfill 跳过到达戳等待",
                                          "stamp": str(stamp_path)}
        elif wait_stamp:
            # 兜底截止：以 cfg runtime.deadline_local 计算剩余秒数作为等待上限
            # （CLI --wait-timeout-sec 可覆盖；未传则按截止时刻算）
            effective_timeout = wait_timeout if wait_timeout > 0 else deadline_remaining_seconds(
                cfg["runtime"].get("deadline_local", "21:30"))
            deadline = time.time() + max(0, effective_timeout)
            deadline_local = cfg["runtime"].get("deadline_local", "21:30")
            while time.time() < deadline:
                if stamp_path.exists():
                    stamp_ok = True
                    break
                time.sleep(5)
            if not stamp_ok:
                # 超过 deadline 仍无戳 → 发兜底告警（非静默），然后返回 blocked_no_stamp
                a = send_alert(
                    cfg,
                    f"[daily_chain] 到达戳超时",
                    f"到达戳未到 trade_date={target} deadline={deadline_local}",
                    "critical",
                )
                run_log.setdefault("alerts", []).append(a)
            run_log["steps"][s0["id"]] = {"status": "ok" if stamp_ok else "blocked",
                                          "stamp": str(stamp_path)}
        else:
            run_log["steps"][s0["id"]] = {"status": "blocked", "stamp": str(stamp_path)}

    if s0 is not None and not stamp_ok:
        # 删戳不启动：S0 未就绪 → 不执行任何 S1~S5（静默返回，非交易日外也不写体检单）
        run_log["status"] = "blocked_no_stamp"
        return run_log

    # ---- S1~S3 业务环节（失败传播）----
    status: dict[str, str] = {}
    for s in steps:
        sid, stype = s["id"], s["type"]
        if stype == "arrival_stamp":
            continue
        if only is not None and sid not in only:
            # DS-DE-258 隔离验证：不执行、不写 status（避免下游误判上游失败）
            run_log["steps"][sid] = {"status": "skipped",
                                     "reason": "not in --only-steps（隔离验证，不传播）"}
            continue
        deps = s.get("depends_on", [])
        upstream_failed = any(status.get(d) in ("failed", "skipped") for d in deps)
        if upstream_failed and not s.get("must_run", False):
            status[sid] = "skipped"
            run_log["steps"][sid] = {"status": "skipped",
                                     "reason": f"上游 {deps} 未成功"}
            continue
        if stype == "command":
            res = run_step_command(s, target, cfg, backfill)
            status[sid] = res["status"]
            run_log["steps"][sid] = res
        elif stype == "minute_detect":
            res = run_step_minute(s, target, cfg, backfill)
            status[sid] = res["status"]
            run_log["steps"][sid] = res
        elif stype == "builtin_health":
            res = health_step(cfg, target, steps, status, cal, th, backfill)
            run_log["steps"][sid] = {"status": "ok", "checks": res}
        elif stype == "builtin_alert":
            res = alert_step(cfg, run_log, status)
            run_log["steps"][sid] = {"status": "ok", "alert": res}
        else:
            status[sid] = "unknown"
            run_log["steps"][sid] = {"status": "skipped", "reason": f"未知 type={stype}"}

    run_log["status"] = "done"
    return run_log


def health_step(cfg: dict, target: str, steps: list[dict], status: dict,
                cal: list[str], th: dict, backfill=None) -> list[dict]:
    """S4 体检单：读各表最新日/行数/滞后 → 红黄绿；含链步骤运行态。失败也执行（must_run）。"""
    expected = expected_trading_day(target, cal) or target
    h = Health(cfg)
    ts = dt.datetime.now().isoformat(timespec="seconds")
    checks: list[dict] = []

    # data_freshness（读 freshness 声明）
    for s in steps:
        for f in s.get("freshness", []) or []:
            check_th = dict(th)
            for key in ("warning_lag", "critical_lag"):
                if key in f:
                    check_th[key] = f[key]
            fr = read_table_freshness(cfg, f["table"], expected, cal, check_th,
                                      db_override=f.get("db"),
                                      detect_only=f.get("detect_only", False),
                                      date_col=f.get("date_col", "trade_date"))
            row = {"trade_date": target, "check_type": f.get("check_type", "data_freshness"),
                   "table_name": fr["table_name"], "step_id": s["id"],
                   "latest_date": fr["latest_date"], "rows_total": fr["rows_total"],
                   "lag_days": fr["lag_days"], "passed": fr["passed"],
                   "level": fr["level"], "message": fr["message"], "timestamp": ts}
            h.insert(row)
            checks.append(row)

    # systemd_unit_heartbeat / process_alive：链步骤运行态（不采 systemd，禁改 monitor_tasks.py）
    for sid, st in status.items():
        ok = st == "ok"
        lvl = "info" if ok else ("warning" if st == "skipped" else "critical")
        row = {"trade_date": target, "check_type": "l2_business_metrics", "table_name": None,
               "step_id": sid, "latest_date": None, "rows_total": None, "lag_days": None,
               "passed": ok, "level": lvl, "message": f"链步骤 {sid} 状态={st}", "timestamp": ts}
        h.insert(row)
        checks.append(row)
    return checks


def alert_step(cfg: dict, run_log: dict, status: dict) -> dict:
    """S5 告警：失败/跳过的链步骤 + 异常指标（level != info 的 freshness）。失败也执行。"""
    alerts = []
    for sid, st in status.items():
        if st in ("failed", "skipped"):
            a = send_alert(cfg, f"[daily_chain] 步骤 {st.upper()}", f"{sid} 状态={st}",
                           "critical" if st == "failed" else "warning")
            alerts.append(a)
    for s in run_log.get("steps", {}).values():
        for c in s.get("checks", []) or []:
            if not c.get("passed", True) and c.get("level") in ("warning", "critical"):
                a = send_alert(cfg, f"[daily_chain] {c['level']}",
                               f"{c['table_name'] or c['step_id']}: {c['message']}", c["level"])
                alerts.append(a)
    run_log["alerts"] = alerts
    return {"n_alerts": len(alerts), "alerts": alerts}


# -------------------------------------------------------------- manifest ----
_MANIFEST_STATUS = {"ok": "ok", "failed": "fail", "skipped": "skip", "blocked": "fail"}


def append_run_manifest(cfg: dict, run_log: dict, only_steps: list[str] = None) -> dict:
    """DS-DE-261：统一 run manifest——链每 step 终态追加一行 JSONL 到 run_manifest。

    只追加不覆盖：同 trade_date 同 step 重跑 → 追加新行（ts 区分），不删旧行。
    既有各 step json 输出（data/daily_chain/run_*.json 等）全部保留——并行新增，零改动。
    only_steps 隔离验证模式（DS-DE-258）：未选中的 step 未真实执行，不落行（避免假全景）。
    status 映射：ok→ok / failed→fail / skipped→skip / blocked(S0 到达戳未到)→fail。
    """
    path = resolve(cfg.get("storage", {}).get(
        "run_manifest", "data/monitor/run_manifest.jsonl"))
    path.parent.mkdir(parents=True, exist_ok=True)
    target = run_log.get("trade_date", "")
    ts = dt.datetime.now().isoformat(timespec="seconds")
    rows = 0
    with open(path, "a", encoding="utf-8") as f:
        for sid, st in run_log.get("steps", {}).items():
            if only_steps and sid not in set(only_steps):
                continue
            raw = st.get("status", "skipped")
            status = _MANIFEST_STATUS.get(raw, "fail")
            if raw == "blocked":
                note = f"到达戳未到 stamp={st.get('stamp', '')}"
            elif raw == "failed":
                note = str(st.get("tail", ""))[:160]
            else:
                note = st.get("note") or st.get("reason") or ""
            f.write(json.dumps({"trade_date": target, "step_id": sid, "status": status,
                                "elapsed_s": st.get("elapsed_s"), "ts": ts,
                                "note": note}, ensure_ascii=False) + "\n")
            rows += 1
    return {"manifest": str(path), "trade_date": target, "rows": rows}


# ---------------------------------------------------------------- report ----
def write_report(cfg: dict, days: int) -> dict:
    """一条命令看 N 日红黄绿：汇总每交易日 overall passed/level + 表级明细。"""
    h = Health(cfg)
    data = h.recent(days)
    rows = []
    for d in data:
        checks = d["checks"]
        levels = [c["level"] for c in checks]
        overall = ("critical" if "critical" in levels else
                   "warning" if "warning" in levels else "info")
        n_pass = len([c for c in checks if c["passed"]])
        rows.append({"trade_date": d["trade_date"], "overall": overall,
                     "n_checks": len(checks), "n_passed": n_pass,
                     "n_total": len(checks),
                     "detail": [{"table_name": c["table_name"], "check_type": c["check_type"],
                                 "latest_date": c["latest_date"], "lag_days": c["lag_days"],
                                 "level": c["level"], "message": c["message"]}
                                for c in checks if c["check_type"] == "data_freshness"]})
    icon = {"info": "🟢", "warning": "🟡", "critical": "🔴"}
    lines = [f"# 数据链体检 · 最近 {len(rows)} 个交易日红黄绿", "",
             "| 交易日 | 总体 | 检查项 | 通过 | 表级明细 |", "|---|---|---|---|---|"]
    for r in rows:
        det = "；".join(f"{x['table_name']}={x['latest_date']}(lag={x['lag_days']},{x['level']})"
                       for x in r["detail"]) or "-"
        lines.append(f"| {r['trade_date']} | {icon[r['overall']]} {r['overall']} | "
                     f"{r['n_checks']} | {r['n_passed']}/{r['n_total']} | {det} |")
    md = "\n".join(lines) + "\n"
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    report_dir = resolve(cfg["storage"]["report_dir"])
    jp = report_dir / f"daily_chain_summary_{stamp}.json"
    mp = report_dir / f"daily_chain_summary_{stamp}.md"
    jp.write_text(json.dumps({"generated_at": dt.datetime.now().isoformat(timespec="seconds"),
                              "days": days, "rows": rows}, ensure_ascii=False, indent=2),
                  encoding="utf-8")
    mp.write_text(md, encoding="utf-8")
    print(md)
    print(f"[报告] {jp}\n[报告] {mp}")
    return {"rows": rows, "json": str(jp), "md": str(mp)}


# ------------------------------------------------------------------ cli ----
def cmd_run(cfg: dict, args) -> int:
    cal = load_trade_calendar(cfg)
    today = args.trade_date or dt.date.today().isoformat()
    # 交易日判定：日期是否存在于 trade_calendar（非交易日静默退出）
    if today not in cal:
        print(f"[daily_chain] {today} 不在 trade_calendar（非交易日），静默退出：不写体检单、不发告警")
        return 0
    target = today
    only_steps = None
    if getattr(args, "only_steps", None):
        only_steps = [x.strip() for x in args.only_steps.split(",") if x.strip()]
    run_log = run_chain(cfg, target, cal, backfill=None,
                        wait_stamp=args.wait_stamp, wait_timeout=args.wait_timeout_sec,
                        only_steps=only_steps)
    mf = append_run_manifest(cfg, run_log, only_steps=only_steps)  # DS-DE-261 统一 manifest
    print(f"[run_manifest] {json.dumps(mf, ensure_ascii=False)}")
    out = ROOT / "data" / "daily_chain"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"run_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(run_log, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(run_log, ensure_ascii=False, indent=2))
    if only_steps:
        return 0
    # DS-DE-288：核心链失败必须让 systemd `Restart=on-failure` 可见/可重试；
    # optional must_run=false 任务失败仍不拖垮无关同级。内部已完整落 run log + alert。
    required_step_ids = (
        "S0b_postclose_ready", "S1_daily_increment", "S2_derived_tables", "S2b_market_snapshot",
    )
    required_failed = [
        sid for sid in required_step_ids
        if run_log.get("steps", {}).get(sid, {}).get("status") in ("failed", "skipped", "blocked")
    ]
    if required_failed:
        print(f"[daily_chain] required steps not ok: {required_failed}", file=sys.stderr)
        return 1
    return 0


def cmd_backfill(cfg: dict, args) -> int:
    cal = load_trade_calendar(cfg)
    dates = [d for d in cal if args.start <= d <= args.end]
    if not dates:
        print(f"[daily_chain] 区间 {args.start}~{args.end} 无交易日")
        return 1
    target = dates[-1]
    run_log = run_chain(cfg, target, cal, backfill=(args.start, args.end))
    mf = append_run_manifest(cfg, run_log)  # DS-DE-261 统一 manifest（回补同样落行）
    print(f"[run_manifest] {json.dumps(mf, ensure_ascii=False)}")
    out = ROOT / "data" / "daily_chain"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"backfill_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(run_log, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(run_log, ensure_ascii=False, indent=2))
    return 0


def cmd_report(cfg: dict, args) -> int:
    write_report(cfg, args.days)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="DS-DE-239 每日数据链编排器")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run", help="执行整条链（事件驱动 + 非交易日静默）")
    p_run.add_argument("--config", default=str(DEFAULT_CONFIG))
    p_run.add_argument("--trade-date", help="覆盖目标交易日 YYYY-MM-DD（默认今天）")
    p_run.add_argument("--wait-stamp", action="store_true", help="到达戳未到则阻塞等待")
    p_run.add_argument("--wait-timeout-sec", type=int, default=0)
    p_run.add_argument("--only-steps", help="逗号分隔 step id（隔离验证，DS-DE-258；不跑依赖/整链）")
    p_bf = sub.add_parser("backfill", help="指定区间回补")
    p_bf.add_argument("--config", default=str(DEFAULT_CONFIG))
    p_bf.add_argument("--from", dest="start", required=True, help="起始日 YYYY-MM-DD")
    p_bf.add_argument("--to", dest="end", required=True, help="结束日 YYYY-MM-DD")
    p_rp = sub.add_parser("report", help="一条命令看 N 日红黄绿")
    p_rp.add_argument("--config", default=str(DEFAULT_CONFIG))
    p_rp.add_argument("--days", type=int, default=10)
    args = ap.parse_args()
    cfg = load_config(Path(args.config))
    # [DE-275 锁层+磁盘层] run/backfill 互斥（12-04 链撞锁教训）+ 磁盘门槛；report 只读不加锁
    if args.cmd in ("run", "backfill"):
        _proc_lock.startup_guard("daily_chain",
                                 dbs=[ROOT / "data" / "fusiontrader.db",
                                      ROOT / "data" / "store_sys_realtime.db"])
        _disk_guard.abort_if_low_space("daily_chain %s 启动" % args.cmd)
    if args.cmd == "run":
        return cmd_run(cfg, args)
    if args.cmd == "backfill":
        return cmd_backfill(cfg, args)
    if args.cmd == "report":
        return cmd_report(cfg, args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
