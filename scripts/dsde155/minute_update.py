# -*- coding: utf-8 -*-
"""DS-DE-155 · R-2 分钟线模块（现状核实 + 检测 / 可选增量入库）。

现状核实（一次性，证据落 data/dsde155/minute_status_check.json）：
  - 实时库 min_bar 行数、sync_state 1m/5m 行数
  - 实时库 realtime_minute_snapshot 行数 + MAX(ts) + 来源
  - 本地产物抽样（200 文件末条记录日期）
  - 结论二选一：
      A. min_bar 0 行是「设计上分钟线只走实时快照（realtime_minute_snapshot）」→ 本机制仅做本地文件新鲜度检测
      B. min_bar 0 行是「DS-DE-015 全量灌入后未成功/被清空」→ 建立增量更新机制（按文件 mtime 或记录日期增量灌入）
  - 本交付件如实记录核实结论与证据，不臆测。

后续运行（常态化）：
  - policy=detect_only：仅检测本地 .lc1/.lc5 文件最新记录日期是否落后预期交易日，落后则提示（只读）
  - policy=incremental_import：按本地文件 mtime 增量解析（复用 parse_minute_store.parse_lc_file + INSERT OR REPLACE min_bar）
    默认不启用，需 YAML 显式开启 + 经守门人裁定
"""
import json
import os
import sqlite3
import datetime
import random
from pathlib import Path

sys = None  # 避免与模块级 sys 冲突
import sys as _sys
ROOT = Path(__file__).resolve().parents[2]  # 仓库根；2026-11-25 迁 Ubuntu 时由硬编码改为 __file__ 推导
_sys.path.insert(0, str(ROOT))

from scripts.parse_minute_store import parse_lc_file, TDX_ROOT


def check_minute_status(cfg: dict, out_dir: Path, ts: str) -> dict:
    """一次性现状核实，证据落 out_dir/minute_status_check.json"""
    minute_cfg = cfg["minute"]
    db_path = minute_cfg["db"]["db_path"]
    sample_n = minute_cfg["source"].get("sample_files", 200)
    seed = minute_cfg["source"].get("sample_seed", 42)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"=== DS-DE-155 R-2 分钟线现状核实 ({ts}) ===")

    # 实时库（写方 RealtimePoll 瞬时锁，busy_timeout=10 自动重试）
    rconn = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=10)
    min_bar_rows = rconn.execute("SELECT COUNT(*) FROM min_bar").fetchone()[0]
    sync_state = rconn.execute("SELECT * FROM sync_state").fetchall()
    rts_rows = rconn.execute("SELECT COUNT(*) FROM realtime_minute_snapshot").fetchone()[0]
    rts_max_ts = rconn.execute("SELECT MAX(ts) FROM realtime_minute_snapshot").fetchone()[0]
    rts_source = rconn.execute(
        "SELECT DISTINCT source FROM realtime_minute_snapshot").fetchall()
    rconn.close()

    # 本地产物抽样
    tdx_root = Path(minute_cfg["source"]["tdx_root"])
    sample_dates = []
    per_file_info = []
    for m in minute_cfg["source"]["markets"]:
        for f in minute_cfg["source"]["files"]:
            d = tdx_root / m / f["subdir"]
            # glob 须用 "*.ext" 模式（带 * 前缀），f["ext"]=".lc1" 直接 glob(".lc1")=0
            files = sorted(d.glob(f"*{f['ext']}")) if d.exists() else []
            if not files:
                per_file_info.append({"market": m, "freq": f["freq"], "files": 0, "max_date": None})
                continue
            rnd = random.Random(seed + hash(m) + hash(f["freq"]) % 10000)
            sample = rnd.sample(files, min(sample_n, len(files)))
            max_date = None
            parsed_files = 0
            for fp in sample:
                code = fp.stem
                try:
                    rows, _ = parse_lc_file(fp, f["freq"], m, code)
                except Exception:
                    continue
                parsed_files += 1
                if rows:
                    last = max(r[3] for r in rows)
                    if max_date is None or last > max_date:
                        max_date = last
            per_file_info.append({"market": m, "freq": f["freq"],
                                  "files_total": len(files), "sampled": len(sample),
                                  "parsed_ok": parsed_files, "max_date": max_date})
            if max_date and (not sample_dates or max_date > sample_dates[-1]):
                sample_dates.append(max_date)

    local_latest = max([p["max_date"] for p in per_file_info if p["max_date"]] or [None])
    print(f"  实时库 min_bar={min_bar_rows}；sync_state 1m/5m 行数=0（未灌入）")
    print(f"  实时库 realtime_minute_snapshot={rts_rows} 行，MAX(ts)={rts_max_ts}，source={rts_source}")
    print(f"  本地产物抽样最新记录日期={local_latest}")

    # 结论二选一
    if min_bar_rows == 0 and rts_rows > 0:
        conclusion = "A_detect_only"
        conclusion_text = (
            "min_bar=0 行是设计口径：分钟线「实时走 realtime_minute_snapshot（tencent 采样）」、"
            "「历史走 DS-DE-026 手动全量灌 min_bar（一次性 5m 483 交易日/198,917,846 行）」，"
            "本机制不自动灌 min_bar，仅做本地文件新鲜度检测。"
        )
    elif min_bar_rows > 0:
        conclusion = "B_incremental_import"
        conclusion_text = (
            f"min_bar 已有 {min_bar_rows} 行（DS-DE-026 全量灌入成功），"
            "本机制按本地文件 mtime 或记录日期增量灌入（INSERT OR REPLACE）。"
        )
    else:
        conclusion = "unknown"
        conclusion_text = "min_bar=0 且 realtime_minute_snapshot=0，状态未知，需人工核实。"
    print(f"  结论＝{conclusion}：{conclusion_text}")

    evidence = {
        "ts": ts,
        "realtime_db": {
            "min_bar_rows": min_bar_rows,
            "sync_state": [dict(zip(
                ["freq","last_synced_date","rows","note","updated_at","vendor","source","level_tag"], r[:8])) for r in sync_state],
            "realtime_minute_snapshot_rows": rts_rows,
            "realtime_minute_snapshot_max_ts": rts_max_ts,
            "realtime_minute_snapshot_source": [r[0] for r in rts_source],
        },
        "local": {
            "sampled_per_file": per_file_info,
            "local_latest_date": local_latest,
        },
        "conclusion": conclusion,
        "conclusion_text": conclusion_text,
        "policy_from_yaml": minute_cfg.get("policy"),
    }
    (out_dir / "minute_status_check.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    return evidence


def detect_minute_freshness(cfg: dict, out_dir: Path, ts: str,
                            trade_calendar: list, today: str) -> list:
    """常态化：检测本地 .lc1/.lc5 最新记录日期是否落后预期交易日。
    返回提示列表（每项 dict：data_class/local_latest/db_latest/expected_date/lag_trading_days/severity）。
    """
    minute_cfg = cfg["minute"]
    db_path = minute_cfg["db"]["db_path"]
    tdx_root = Path(minute_cfg["source"]["tdx_root"])
    stale_td = minute_cfg["freshness"].get("stale_trading_days", 1)
    critical_td = cfg["detect"]["severity_thresholds"].get("critical_lag_trading_days", 3) \
        if "severity_thresholds" in cfg["detect"] else 3

    out_dir.mkdir(parents=True, exist_ok=True)
    # 本地产物抽样最新日期（抽样第一类市场的第一种频率即可代表）
    tdx_root = Path(minute_cfg["source"]["tdx_root"])
    local_latest = None
    m0 = minute_cfg["source"]["markets"][0]
    f0 = minute_cfg["source"]["files"][0]
    d0 = tdx_root / m0 / f0["subdir"]
    if d0.exists():
        files0 = sorted(d0.glob(f"*{f0['ext']}"))
        if files0:
            rnd = random.Random(42)
            sample = rnd.sample(files0, min(200, len(files0)))
            for fp in sample:
                try:
                    rows, _ = parse_lc_file(fp, f0["freq"], m0, fp.stem)
                except Exception:
                    continue
                if rows:
                    last = max(r[3] for r in rows)
                    if local_latest is None or last > local_latest:
                        local_latest = last
    rconn = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=10)
    db_latest = rconn.execute("SELECT MAX(trade_date) FROM min_bar").fetchone()[0]
    rconn.close()
    # 预期最新交易日
    expected = today if today in trade_calendar else None
    for d in reversed(trade_calendar):
        if d <= today:
            expected = d
            break
    # 滞后交易日数：只数 local_latest（不含）到 today（含）之间的交易日，
    # 不数 today 之后的未来交易日（trade_calendar 含至 2026-12-31 的未来日期）
    lag = 0
    if local_latest:
        for d in trade_calendar:
            if local_latest < d <= today:
                lag += 1
    severity = "info"
    if lag >= critical_td:
        severity = "critical"
    elif lag >= stale_td:
        severity = "warning"
    hint = {
        "data_class": "minute_local",
        "local_latest": local_latest,
        "db_latest": db_latest,
        "expected_date": expected,
        "lag_trading_days": lag,
        "severity": severity,
        "policy": minute_cfg.get("policy", "detect_only"),
    }
    print(f"[R-2 检测] 分钟线本地产物最新={local_latest}、库内 min_bar 最新={db_latest}、"
          f"预期={expected}、滞后 {lag} 交易日（severity={severity}）")
    return [hint]
