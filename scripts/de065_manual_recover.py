#!/usr/bin/env python3
"""DS-DE-065 · 手动恢复：先探测 baostock 可达性，可达则重启 B 族"""
import subprocess, sys, os, json
from datetime import datetime

PYEXE = r"C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"
ROOT = r"D:\文档\WorkBuddy\FusionTrader"
MONITOR = os.path.join(ROOT, "scripts", "de065_baostock_monitor.py")
STATE = os.path.join(ROOT, "data", "de065", "monitor_state.json")
LOG = os.path.join(ROOT, "data", "de065", "baostock_monitor.log")

def ts():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def log(msg):
    line = f"[{ts()}] {msg}"
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)

# Step 1: single probe
log(f"=== 手动恢复探测 {ts()} ===")
r = subprocess.run([PYEXE, MONITOR, "--once"], capture_output=True, text=True, timeout=60)
log(f"probe output: {r.stdout[-500:]}")
if r.stderr:
    log(f"probe stderr: {r.stderr[-200:]}")

# Read state to check if probe succeeded
try:
    with open(STATE, "r") as f:
        st = json.load(f)
    log(f"consec_ok={st.get('consec_ok')}, consec_fail={st.get('consec_fail')}, abnormal_marked={st.get('abnormal_marked')}")
    
    # If probe was ok (consec_ok >= 1 and consec_fail == 0), start monitor
    if st.get("consec_ok", 0) >= 1:
        log("✅ baostock 可达，启动监控守护...")
        # Start monitor in background
        proc = subprocess.Popen(
            [PYEXE, MONITOR],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
        )
        log(f"监控守护已启动 pid={proc.pid}")
        # Update state
        st["b_pid"] = None
        st["b_restarts"] = st.get("b_restarts", 0)
        st["abnormal_marked"] = False
        st["abnormal_since"] = None
        with open(STATE, "w") as f:
            json.dump(st, f, ensure_ascii=False, indent=2)
        log("✅ 完成")
    else:
        log(f"❌ baostock 仍不可达（consec_fail={st.get('consec_fail')}），不启动监控。请确认已切换热点后重试。")
except Exception as e:
    log(f"ERROR: {e}")
