#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-065 · baostock 可达性监控 + B 族断点续跑守护（只读探测 + 产线守护，不写生产库）
DS-DEV-022 · Linux 兼容 + 冻结闸（monitor-only）：默认冻结，只探测不续跑

冻结判定（R-2，优先级从高到低）：
  env DE065_B_FAMILY_FROZEN=1/0 → data/de065/freeze_state.json 的 frozen → 默认 true
冻结时：探测 / 状态 / 进度读取照常，但绝不调用 start_b_family()/kill_b_family()；
解冻只能显式配置（env=0 或 JSON frozen=false），探测结果不得自动解冻。

任务（用户 2026-11-15 18:30 指令）：
  1. 持续监控 baostock 登录与 query_profit_data 接口可达性
     （定时探测每 6 分钟；连续 3 次失败标记异常）
  2. 判定恢复（登录成功 + 接口返回有效数据连续 2 次）后重启 B 族抓取
     （de024_family_b.py 断点续跑：done 集合自动跳过，不重头）——仅在未冻结时
  3. 直至抓取 100%（done == 346,800 全量任务数）
  4. 完成后写通知文件，由 PM 正式派发 DS-DE-046（补漏+灌库）

红线：
  - 不改生产库数据（fusiontrader.db / store_sys_margin.db 零写入）
  - 不改 registry、不判准入/gate、不触样本外
  - 只读写 data/de024/ 既有断点产物 + data/de065/ 监控留痕

探测口径：
  - login:     bs.login().error_code == "0"
  - 有效数据:  query_profit_data(code="sh.600000", year=2024, quarter=4)
               返回 error_code=="0" 且首行 pubDate 非空（浦发银行 2024 年报，2025-03 披露，必有值）
  - 一轮探测 = login + query + logout，全程 try/except，任一异常 = 该轮失败

日志：data/de065/baostock_monitor.log（追加写，不覆盖）
状态：data/de065/monitor_state.json（每轮覆盖写快照）
完成通知：data/de065/b_family_complete_notice.json（done==346800 时写）

运行：
  python scripts/de065_baostock_monitor.py            # 前台（Ctrl-C 停止）
  python scripts/de065_baostock_monitor.py --once     # 单轮探测（手动验证用）
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone, timedelta
from pathlib import Path

CST = timezone(timedelta(hours=8))
now_ts = lambda: datetime.now(CST).isoformat(timespec="seconds")

ROOT = str(Path(__file__).resolve().parents[1])

# [DE-275 三层防护] 锁层 + 磁盘层 + socket 超时兜底（baostock 连接无显式超时，12-01 挂死教训同源风险）
sys.path.insert(0, str(Path(ROOT) / "scripts"))
import _net_guard   # noqa: E402
import _disk_guard  # noqa: E402
import _proc_lock   # noqa: E402

_net_guard.set_default_socket_timeout()
PYEXE = sys.executable   # 原硬编码 Windows 解释器，改为当前解释器
OUT = os.path.join(ROOT, "data", "de065")
LOG = os.path.join(OUT, "baostock_monitor.log")
STATE = os.path.join(OUT, "monitor_state.json")
NOTICE = os.path.join(OUT, "b_family_complete_notice.json")
FREEZE = os.path.join(OUT, "freeze_state.json")

B_SCRIPT = os.path.join(ROOT, "scripts", "de024_family_b.py")
B_PROGRESS = os.path.join(ROOT, "data", "de024", "progress_b.json")
B_TASKLOG = os.path.join(ROOT, "data", "de024", "b_task.log")

INTERVAL = 360          # 探测间隔（秒），落在 5~10 分钟要求区间中央
FAIL_MARK = 3           # 连续失败 N 次标记异常
RECOVER_NEED = 2        # 连续成功 N 次判定恢复
STALL_ROUNDS = 2        # B 族运行中连续 N 轮 done 零增长 + 探测失败 → 杀进程回等待
TOTAL_JOBS = 346_800    # 全量任务数（5100 票 × 17 年 × 4 季）

PROBE_CODE, PROBE_YEAR, PROBE_Q = "sh.600000", 2024, 4


def log_write(msg):
    line = f"[{now_ts()}] {msg}"
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def save_state(st):
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)


def _parse_flag(v):
    v = (v or "").strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    return None


def resolve_freeze():
    """冻结判定（R-2）：env DE065_B_FAMILY_FROZEN → freeze_state.json → 默认 true。

    返回 (frozen: bool, reason: str, source: str)。
    配置文件缺失或损坏一律按冻结处理（fail-closed：宁可不动 B 族）。
    """
    env_v = _parse_flag(os.environ.get("DE065_B_FAMILY_FROZEN"))
    if env_v is not None:
        return env_v, "env DE065_B_FAMILY_FROZEN", "env"
    try:
        with open(FREEZE, encoding="utf-8") as f:
            cfg = json.load(f)
        if isinstance(cfg.get("frozen"), bool):
            return cfg["frozen"], str(cfg.get("reason") or "freeze_state.json"), "file"
    except Exception:
        pass
    return True, "DS-DE-090", "default"


def probe_once():
    """一轮探测：login + query_profit_data 有效数据 + logout。
    返回 (ok: bool, detail: str)。"""
    try:
        import baostock as bs
        lg = bs.login()
        if lg.error_code != "0":
            try:
                bs.logout()
            except Exception:
                pass
            return False, f"login_error_code={lg.error_code} msg={lg.error_msg}"
        try:
            rs = bs.query_profit_data(code=PROBE_CODE, year=PROBE_YEAR, quarter=PROBE_Q)
            if rs.error_code != "0":
                return False, f"query_error_code={rs.error_code}"
            if not rs.next():
                return False, "query_empty_no_row"
            row = rs.get_row_data()
            pub = (row[1] or "").strip()   # 第 2 列 = pubDate
            if not pub:
                return False, "pubDate_empty"
            return True, f"ok pubDate={pub}"
        finally:
            try:
                bs.logout()
            except Exception:
                pass
    except Exception as e:
        return False, f"exception={type(e).__name__}: {e}"


def read_b_done():
    """读 B 族断点 done 数；文件不存在/损坏返回 None。"""
    try:
        with open(B_PROGRESS, encoding="utf-8") as f:
            prog = json.load(f)
        return len(prog.get("done", [])), prog.get("stats", {})
    except Exception:
        return None, None


def b_process_running(pid):
    if not pid:
        return False
    if os.name == "nt":
        try:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"if (Get-Process -Id {pid} -ErrorAction SilentlyContinue) {{'alive'}} else {{'dead'}}"],
                capture_output=True, text=True, timeout=30)
            return "alive" in (r.stdout or "")
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return False


def start_b_family():
    """启动 B 族抓取（断点续跑，stdout/stderr 追加到 b_task.log）。"""
    lf = open(B_TASKLOG, "ab")
    kwargs = {"stdout": lf, "stderr": subprocess.STDOUT, "cwd": ROOT}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True   # 独立会话/进程组，供 killpg 回收
    p = subprocess.Popen(
        [PYEXE, "-u", B_SCRIPT],
        **kwargs,
    )
    return p.pid


def kill_b_family(pid):
    try:
        if os.name == "nt":
            subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"Stop-Process -Id {pid} -Force -ErrorAction SilentlyContinue"],
                capture_output=True, text=True, timeout=30)
            return
        os.killpg(os.getpgid(pid), signal.SIGTERM)
    except Exception:
        pass


def run_round(st, frozen, probe=probe_once, done_reader=read_b_done,
              running_probe=b_process_running, starter=start_b_family,
              killer=kill_b_family):
    """执行一轮探测 + 守护动作；返回 True 表示监控应退出（100% 完成确认）。

    frozen=True 时只探测 / 读进度 / 写状态，绝不调用 starter/killer。
    """
    ok, detail = probe()
    st["last_probe_detail"] = detail
    st["last_round_at"] = now_ts()

    if ok:
        st["consec_ok"] += 1
        st["consec_fail"] = 0
    else:
        st["consec_fail"] += 1
        st["consec_ok"] = 0

    # ---- 探测失败路径：连续 FAIL_MARK 次标记异常 ----
    if st["consec_fail"] >= FAIL_MARK and not st["abnormal_marked"]:
        st["abnormal_marked"] = True
        st["abnormal_since"] = now_ts()
        log_write(f"⚠️ 异常标记：连续 {st['consec_fail']} 次探测失败 "
                  f"（{detail}）— baostock 不可达")

    # ---- 探测恢复路径：连续 RECOVER_NEED 次成功 ----
    if st["abnormal_marked"] and st["consec_ok"] >= RECOVER_NEED:
        st["abnormal_marked"] = False
        st["abnormal_since"] = None
        log_write(f"✅ 恢复判定：连续 {st['consec_ok']} 次探测成功（{detail}）")

    # ---- B 族守护逻辑 ----
    done_now, stats_now = done_reader()
    if done_now is not None:
        st["last_done"] = done_now
        pct = done_now / TOTAL_JOBS * 100
    else:
        pct = None

    if st.get("completed"):
        # 已完成：确认 B 族进程退出 + done 稳定即退出监控
        if done_now is not None and done_now >= TOTAL_JOBS:
            log_write(f"🏁 B 族抓取 100% 完成确认：done={done_now}/{TOTAL_JOBS}，"
                      f"监控退出。通知文件已就位，等 PM 派发 DS-DE-046。")
            save_state(st)
            return True

    if not st["completed"]:
        # 完成判定：done 达全量（B 族脚本对失败任务也计入 done，进 err_pending 留待 DS-DE-046 补漏）
        if done_now is not None and done_now >= TOTAL_JOBS:
            st["completed"] = True
            notice = {
                "as_of": now_ts(),
                "task": "DS-DE-024 B 族抓取完成通知",
                "done": done_now,
                "total_jobs": TOTAL_JOBS,
                "pct": 100.0,
                "stats": stats_now,
                "next_action": "由 PM 正式派发 DS-DE-046（B 族补漏 + 灌库）",
                "err_pending": "data/de024/family_b_err_pending.json（重试仍失败项，归 DS-DE-046 补漏）",
            }
            with open(NOTICE, "w", encoding="utf-8") as f:
                json.dump(notice, f, ensure_ascii=False, indent=2)
            log_write(f"🏁 B 族抓取 100% 完成：done={done_now}/{TOTAL_JOBS}。"
                      f"通知文件已写 {NOTICE}，等 PM 派发 DS-DE-046。")
            save_state(st)
            return False

    # ---- 冻结闸：只探测不续跑（DS-DE-090）；不探进程、不 start/kill ----
    if frozen:
        st["last_done_prev"] = done_now
        save_state(st)
        return False

    # 恢复且 B 族未在跑 → 启动（断点续跑）
    running = running_probe(st.get("b_pid"))
    if (not st["completed"] and not running
            and st["consec_ok"] >= RECOVER_NEED):
        pid = starter()
        st["b_pid"] = pid
        st["b_started_at"] = now_ts()
        st["b_restarts"] += 1
        st["stall_rounds"] = 0
        log_write(f"▶️ 重启 B 族抓取：pid={pid}（断点续跑 from done="
                  f"{done_now}，不重头）")
    elif running and done_now is not None:
        # B 族在跑：停滞检测（done 零增长 + 探测失败累计）
        if st.get("last_done_prev") is not None and done_now == st["last_done_prev"]:
            st["stall_rounds"] += 1
            if st["stall_rounds"] >= STALL_ROUNDS and st["consec_fail"] >= FAIL_MARK:
                log_write(f"⚠️ B 族停滞 {st['stall_rounds']} 轮且探测连续失败 "
                          f"{st['consec_fail']} 次 → 杀进程 pid={st['b_pid']}，回等待恢复")
                killer(st["b_pid"])
                st["b_pid"] = None
                st["stall_rounds"] = 0
            else:
                log_write(f"B 族运行中：done={done_now} "
                          f"({pct:.2f}%)（本轮零增长，stall={st['stall_rounds']}）")
        else:
            st["stall_rounds"] = 0
            log_write(f"B 族运行中：done={done_now} ({pct:.2f}%) pid={st['b_pid']}")
    elif not running and st.get("b_pid") and not st["completed"]:
        # B 族进程自己退了（崩了/被外部杀）：回等待，恢复条件满足后再拉起
        log_write(f"B 族进程 pid={st['b_pid']} 已退出（done={done_now}, {pct:.2f}%），"
                  f"等待下轮探测后按恢复条件重新拉起")
        st["b_pid"] = None

    st["last_done_prev"] = done_now
    save_state(st)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="单轮探测后退出（手动验证）")
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    # [DE-275 锁层+磁盘层] 常驻守护互斥 + 日志落盘前空间门槛
    _proc_lock.startup_guard("de065_bmonitor")
    _disk_guard.abort_if_low_space("de065 baostock 监控落盘前")
    frozen, reason, source = resolve_freeze()

    st = {
        "started_at": now_ts(),
        "mode": "monitor-only" if frozen else "probe",
        "frozen": frozen,
        "freeze_reason": reason,
        "freeze_source": source,
        "consec_fail": 0,
        "consec_ok": 0,
        "abnormal_marked": False,
        "abnormal_since": None,
        "b_pid": None,
        "b_started_at": None,
        "b_restarts": 0,
        "last_probe_detail": None,
        "last_done": None,
        "stall_rounds": 0,
        "last_round_at": now_ts(),
        "completed": False,
    }
    save_state(st)
    log_write(f"DS-DE-065 监控启动：interval={INTERVAL}s fail_mark={FAIL_MARK} "
              f"recover_need={RECOVER_NEED} total_jobs={TOTAL_JOBS}")
    if frozen:
        log_write(f"B 族已冻结（{reason}），monitor-only：只探测不续跑（来源={source}）")
    else:
        log_write(f"⚠️ B 族未冻结（解冻来源={source}），守护启用：探测恢复后将拉起 B 族")

    done0, _ = read_b_done()
    if done0 is not None:
        log_write(f"启动时 B 族进度：done={done0}/{TOTAL_JOBS} "
                  f"({done0 / TOTAL_JOBS * 100:.2f}%)")
        st["last_done"] = done0

    while True:
        if run_round(st, frozen):
            break
        if args.once:
            break
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
