#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-206 任务A·前置补证 —— 13:00 轮跑完后核验「今日仍无样本」（纯只读）。

产物：data/dsde206/no_sample_evidence.json
时机：13:05 后（13:00 轮触发→load_cfg 失败约 15s 内退出，13:05 已定局）。
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WORK = ROOT / "data" / "dsde116"
OUT = ROOT / "data" / "dsde206" / "no_sample_evidence.json"
TODAY = datetime.now().strftime("%Y-%m-%d")


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=30).stdout.strip()


def main():
    if datetime.now().strftime("%H:%M") < "13:02":
        sys.exit("[ABORT] 未到 13:02，13:00 轮未定局，不提前挂账证据")
    sample_files = sorted(p.name for p in WORK.glob(f"samples_{TODAY}_*"))
    log_files = sorted(p.name for p in (WORK / "logs").glob(f"sampler_{TODAY}*"))
    syslog = ROOT / "data" / "systemd" / "dsde116-sampler.log"
    syslog_stat = ({"mtime": datetime.fromtimestamp(syslog.stat().st_mtime).isoformat(timespec="seconds"),
                    "size": syslog.stat().st_size,
                    "fatal_lines": sum(1 for ln in syslog.read_text(encoding="utf-8", errors="replace").splitlines()
                                       if "FATAL" in ln)} if syslog.exists() else None)
    unit_status = sh("systemctl", "show", "fusiontrader-dsde116-sampler.service",
                     "-p", "ExecMainStatus", "-p", "Result", "-p", "ExecMainStartTimestamp")
    journal_tail = sh("journalctl", "-u", "fusiontrader-dsde116-sampler.service",
                      "--since", f"{TODAY} 12:55", "--no-pager")[-800:]
    # 网关发现只读复测（与 PM-588 同法）
    from src.gateway_discover import load_connector_config
    url, hdr, source = load_connector_config("neodata")
    # 第二阻塞因子白名单（11-26 不在 TRADING_DAYS_TARGET，网关修好也采不到）
    src_txt = (ROOT / "scripts" / "dsde116_live_sampler.py").read_text(encoding="utf-8")
    wl_line = [ln.strip() for ln in src_txt.splitlines()
               if ln.strip().startswith("TRADING_DAYS_TARGET")]
    ev = {
        "checked_at": datetime.now().isoformat(timespec="seconds"),
        "trade_date": TODAY,
        "sample_files_today": sample_files,
        "log_files_today": log_files,
        "systemd_log": syslog_stat,
        "no_sample": len(sample_files) == 0,
        "unit": unit_status,
        "journal_since_1255": journal_tail,
        "gateway_discovery_recheck": {"url": url, "headers_found": bool(hdr), "source": source},
        "second_blocker_TRADING_DAYS_TARGET": wl_line,
        "today_in_whitelist": TODAY in src_txt,
        "note": "09:30 轮：ExecMainStatus=2（load_cfg 网关发现失败 sys.exit(2) 路径，"
                "journal 见 09:30:16 记录）；13:00 轮同路径。PM-588 两处口径修正（不改变结论）："
                "①记 exit=0 实为 exit=2；②记『日志未生成』实为 data/systemd/dsde116-sampler.log "
                "09:30:16 新建、仅 1 行 FATAL（stderr append）。第二阻塞：TRADING_DAYS_TARGET "
                "白名单无 11-26，即使网关在产亦 NOT_TRADING_DAY 退出——根治实施单必须同步改白名单。",
    }
    OUT.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] evidence -> {OUT}\nno_sample={ev['no_sample']} "
          f"samples={len(sample_files)} logs={len(log_files)} gateway={source}")
    if not ev["no_sample"]:
        sys.exit("[WARN] 今日竟有样本，挂账前提变化，人工复核后再写台账")


if __name__ == "__main__":
    main()
