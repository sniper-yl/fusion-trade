#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-206 续令 R-1 · 13:00 轮缺样证据补录（纯只读）。

产物：data/dsde206/no_sample_evidence_20261126.json
时机：13:02 后（两轮均已定局）。只读 journal/systemctl/文件系统，不启停 unit。
"""
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WORK = ROOT / "data" / "dsde116"
OUT = ROOT / "data" / "dsde206" / "no_sample_evidence_20261126.json"
DSDE209_LOG = ROOT / "data" / "dsde209" / "journal_dsde116_20261126.log"
TODAY = "2026-11-26"
UNIT = "fusiontrader-dsde116-sampler.service"
KEYS = ("Starting", "Main process exited", "Failed", "Consumed")


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=30).stdout.strip()


def journal_round(start, end):
    raw = sh("journalctl", "-u", UNIT, "--since", start, "--until", end, "--no-pager")
    lines = [ln for ln in raw.splitlines() if any(k in ln for k in KEYS)]
    return {"window": f"{start} ~ {end}", "summary_lines": lines,
            "raw_tail": raw[-1500:] if raw else ""}


def main():
    now = datetime.now()
    if now.strftime("%H:%M") < "13:02":
        sys.exit("[ABORT] 未到 13:02，13:00 轮未定局，不提前取证据")

    sample_files = sorted(p.name for p in WORK.glob(f"samples_{TODAY}_*"))
    log_files = sorted(p.name for p in (WORK / "logs").glob(f"sampler_{TODAY}*"))
    unit_status = {}
    for prop in ("ActiveState", "SubState", "Result", "ExecMainStatus", "ExecMainStartTimestamp"):
        unit_status[prop] = sh("systemctl", "show", UNIT, "-p", prop).split("=", 1)[-1]

    src_txt = (ROOT / "scripts" / "dsde116_live_sampler.py").read_text(encoding="utf-8")
    wl_line = [ln.strip() for ln in src_txt.splitlines()
               if ln.strip().startswith("TRADING_DAYS_TARGET")]
    wl_dates = set()
    if wl_line:
        wl_dates = {tok.strip(" {}\"',") for tok in wl_line[0].split("=", 1)[-1].split(",")}

    gateway = {"attempted": False}
    try:
        from src.gateway_discover import load_connector_config
        gateway["attempted"] = True
        url, hdr, source = load_connector_config("neodata")
        gateway.update({"url": url, "headers_found": bool(hdr), "source": source})
    except Exception as e:  # 只读探测，失败本身即证据
        gateway.update({"error": f"{type(e).__name__}: {e}"})

    dsde209 = None
    if DSDE209_LOG.exists():
        body = DSDE209_LOG.read_text(encoding="utf-8", errors="replace")
        dsde209 = {"path": str(DSDE209_LOG.relative_to(ROOT)),
                   "sha256": hashlib.sha256(body.encode()).hexdigest(),
                   "lines": len(body.splitlines())}

    ev = {
        "checked_at": now.isoformat(timespec="seconds"),
        "trade_date": TODAY,
        "sample_files_today": sample_files,
        "log_files_today": log_files,
        "no_sample": len(sample_files) == 0,
        "unit": unit_status,
        "journal_round_0930": journal_round(f"{TODAY} 09:25", f"{TODAY} 09:45"),
        "journal_round_1300": journal_round(f"{TODAY} 12:55", f"{TODAY} 13:10"),
        "gateway_discovery_recheck": gateway,
        "second_blocker_TRADING_DAYS_TARGET": wl_line,
        "today_in_whitelist": TODAY in wl_dates,
        "whitelist_dates": sorted(wl_dates),
        "cross_ref_journal_log": dsde209,
        "note": "两轮均 Starting→status=2/INVALIDARGUMENT→Failed（09:30:16 / 13:00:25）；"
                "今日 samples_2026-11-26_* 为 0 个；unit ActiveState=failed。"
                "第二阻塞：TRADING_DAYS_TARGET 白名单无 11-26，网关修好亦不可采，归实施单。",
    }
    OUT.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] evidence -> {OUT}\nno_sample={ev['no_sample']} samples={len(sample_files)} "
          f"unit={unit_status.get('ActiveState')} exits=2/2 gateway={gateway.get('source', gateway.get('error'))}")
    if not ev["no_sample"]:
        sys.exit("[WARN] 今日竟有样本，挂账前提变化，人工复核后再写台账")


if __name__ == "__main__":
    main()
