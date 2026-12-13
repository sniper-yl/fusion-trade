#!/usr/bin/env python3
"""DS-DEV-313 \u5fc0\u5feb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb\u51fb

Entrypoint script for orchestrator heartbeat.
- Finds repo root relative to this script's location (no hardcoded absolute paths)
- Calls orchestrator.py advance (all tasks, single pass)
- Ensures idempotency via skeleton guards
- Single instance only (exit if can't get lock)
- No notifications, no platform config, no session wakeup
- Only uses bash + python3 stdlib + subprocess
- Works from any working directory (cron default is user home)
"""

import sys
import os
import fcntl
import subprocess
from pathlib import Path

# Find repo root relative to this script's location
SCRIPT_DIR = Path(__file__).resolve().parent  # orchestrator/v1
REPO_ROOT = SCRIPT_DIR.parent.parent  # /home/super/workbuddy/fusion-trade

# Lock file for single instance
LOCK_FILE = REPO_ROOT / ".orchestrator_heartbeat.lock"

try:
    lock_fd = open(LOCK_FILE, "w")
    fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
except (IOError, OSError):
    # Another instance is running; exit silently
    sys.exit(0)

# Set timeout: if lock already held by us from previous run, refresh it
lock_fd.write(str(os.getpid()))
lock_fd.flush()

# Change to repo root to ensure relative paths work
orig_cwd = os.getcwd()
os.chdir(REPO_ROOT)

try:
    # Run orchestrator advance - single pass, all tasks
    # The exit code from orchestrator.py is what we pass through
    result = subprocess.run(
        [sys.executable, "orchestrator.py", "advance"],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT
    )

    # Pass through the exit code
    sys.exit(result.returncode)

finally:
    os.chdir(orig_cwd)
    # Release lock
    fcntl.flock(lock_fd, fcntl.LOCK_UN)
    lock_fd.close()
    # Optionally remove lock file
    try:
        os.unlink(LOCK_FILE)
    except OSError:
        pass
