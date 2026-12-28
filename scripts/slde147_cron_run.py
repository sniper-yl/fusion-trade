#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-147 每周快照 cron 运行器（PM-1697 判据 3 上线，宿主 crontab 调用）。

职责（仅编排，不含任何业务逻辑）：
  1. 用 scripts/db_snapshot.py 的 snapshot() 对生产库做写前在线一致快照（R7 硬规矩，
     禁 cp/copy 活跃库文件），keep=2 自动轮转，quick_check；
  2. 以该快照为 --snapshot-db，调用 slde147_weekly_snapshot.py --write（脚本自带
     锚点=上一交易日、白名单写语句自检、完整性闸门、幂等跳过、源件新鲜度前视防护）。

用法：
  .venv/bin/python scripts/slde147_cron_run.py            # cron 实际执行（--write）
  .venv/bin/python scripts/slde147_cron_run.py --dry-run  # 仅 dry-run 验证命令链，不写库

只读性：db_snapshot.snapshot 为在线只读备份 API；不改动生产库、不删任何文件。
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_SNAPSHOT = ROOT / "scripts" / "db_snapshot.py"
WRITER = ROOT / "scripts" / "slde147_weekly_snapshot.py"
SNAPSHOT_DIR = ROOT / "data" / "slde147_snapshot"
LOG_DIR = ROOT / "logs"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="仅跑 dry-run 验证命令链，不写库")
    a = ap.parse_args()

    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = LOG_DIR / "slde147_weekly_snapshot.log"

    def _log(msg: str) -> None:
        with log.open("a", encoding="utf-8") as f:
            f.write(msg + "\n")
        print(msg, flush=True)

    py = str(ROOT / ".venv" / "bin" / "python")
    sys.path.insert(0, str(ROOT / "scripts"))
    import db_snapshot  # noqa: E402

    if a.dry_run:
        _log("[dry-run] 跳过写前快照与 --write，仅校验 writer 存在与参数")
        if not WRITER.exists():
            _log("ERROR: writer 缺失")
            return 2
        r = subprocess.run(
            [py, str(WRITER), "--dry-run", "--json-out", str(SNAPSHOT_DIR / "dry_run.json")],
            cwd=ROOT, capture_output=True, text=True)
        _log(r.stdout or r.stderr)
        return r.returncode

    # 1) 写前安全快照
    _log("== 写前快照 ==")
    snap_path = db_snapshot.snapshot(
        db_path=ROOT / "data/fusiontrader.db",
        out_dir=SNAPSHOT_DIR,
        prefix="slde147_weekly",
        keep=2,
        verify=True,
        log_path=log,
    )
    _log(f"写前快照产物: {snap_path}")
    if not snap_path.exists():
        _log("ERROR: 写前快照未产出，中止（fail-closed）")
        return 2

    # 2) 执行写入（writer 自带锚点=上一交易日、幂等、完整性闸门）
    _log("== 执行 --write ==")
    r = subprocess.run(
        [py, str(WRITER), "--write", "--snapshot-db", str(snap_path)],
        cwd=ROOT, capture_output=True, text=True)
    _log((r.stdout or r.stderr).strip())
    _log(f"writer exit={r.returncode}")
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
