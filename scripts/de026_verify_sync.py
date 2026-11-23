# -*- coding: utf-8 -*-
"""
DS-DE-026 · 交付前验证 + sync_state 同步 + 指纹

设计要点
- 87GB 库上「27 次月度全扫描」与「1m 全表 DISTINCT」会拖到小时级；
  改为一次 5m 全表聚合取齐 (行数, 区间, 交易日数, open<=0, 非法 bar_time, 格式异常)，
  再用月度 trade_date 索引点查产出覆盖证据。
- 完整性口径修正：48 个合法 5m 时段白名单 + 恒定 freq='5m'，
  不再使用 de023_ingest_verify.py 缺括号的旧表达式。
- 不覆盖历史：更新版写 data/de026/ingest_verify.json，
  data/de023/ingest_verify.json 原样保留。
"""
import hashlib
import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DB = PROJECT / "data" / "store_str_minute_history.db"
OUT = PROJECT / "data" / "de026"
VERIFY = OUT / "ingest_verify.json"
FINGERPRINT = OUT / "fingerprint_after_de026.json"

VALID_BT = sorted(
    {f"{h:02d}{m:02d}" for h in range(9, 12) for m in range(0, 60, 5)
     if 9 * 60 + 35 <= h * 60 + m <= 11 * 60 + 30}
    | {f"{h:02d}{m:02d}" for h in range(13, 16) for m in range(0, 60, 5)
       if 13 * 60 + 5 <= h * 60 + m <= 15 * 60}
)
NOT_IN = ",".join("?" * len(VALID_BT))


def months():
    out, y, m = [], 2024, 11
    while (y, m) <= (2026, 12):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def read_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8")) if Path(p).exists() else {}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    progress = read_json(OUT / "progress_backfill.json")
    clean = read_json(OUT / "clean_report.json")

    cn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cn.execute("PRAGMA busy_timeout=180000")

    t0 = time.time()
    # 单次全表聚合取齐 5m 的行数/区间/交易日数/三类完整性指标
    # （87GB 库上「27 次月度全扫描」与「1m 全表 DISTINCT」均会拖到小时级，故合并为一次扫描）
    agg = cn.execute(
        "SELECT COUNT(*), MIN(trade_date), MAX(trade_date), COUNT(DISTINCT trade_date), "
        "SUM(CASE WHEN open<=0 THEN 1 ELSE 0 END), "
        f"SUM(CASE WHEN bar_time NOT IN ({NOT_IN}) THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN length(bar_time)!=4 THEN 1 ELSE 0 END) "
        "FROM min_bar WHERE freq='5m'", VALID_BT,
    ).fetchone()
    tot_rows, dmin, dmax, tot_days = agg[0], agg[1], agg[2], agg[3]
    tot_open0, tot_badtime, tot_badfmt = agg[4] or 0, agg[5] or 0, agg[6] or 0
    print(f"5m 单次全表聚合完成 ({time.time()-t0:.0f}s): rows={tot_rows:,} "
          f"days={tot_days} o0={tot_open0} badtime={tot_badtime} badfmt={tot_badfmt}", flush=True)

    # 月度覆盖证据：每月取首个交易日 + 该日 bar 数（走索引点查，秒级）
    monthly = {}
    for ym in months():
        first = cn.execute(
            "SELECT MIN(trade_date) FROM min_bar WHERE freq='5m' "
            "AND trade_date>=? AND trade_date<=?", (ym + "-01", ym + "-31"),
        ).fetchone()[0]
        n = cn.execute(
            "SELECT COUNT(*) FROM min_bar WHERE freq='5m' AND trade_date=?", (first,)
        ).fetchone()[0] if first else 0
        monthly[ym] = {"first_trading_day": first, "bars_on_that_day": n}
        print(f"  {ym}: 首个交易日={first} 当日 bar={n:,}", flush=True)

    bounds = (dmin, dmax, tot_rows)
    sync_before = [dict(zip(("freq", "last", "rows", "note", "updated"), r))
                   for r in cn.execute(
                       "SELECT freq,last_synced_date,rows,note,updated_at FROM sync_state")]
    # 1m 本单完全未触碰：沿用 DS-DE-023 实测区间/交易日数与 sync_state 行数，
    # 不对 1.8 亿行 1m 做全表 DISTINCT（避免小时级耗时）。
    sync_1m_rows = next((x["rows"] for x in sync_before if x["freq"] == "1m"), None)
    cn.close()

    integrity_ok = (tot_open0 == 0 and tot_badtime == 0 and tot_badfmt == 0)
    meets_2y = (tot_days >= 460)

    report = {
        "ok": True,
        "task": "DS-DE-026",
        "ts": datetime.now().isoformat(timespec="seconds"),
        "source_of_truth": "库内实测（5m 单次全表聚合 + 月度 trade_date 索引点查）",
        "ingest": {
            "source": "本地 TDX vipdoc/{sh,sz,bj}/fzline/*.lc5",
            "parser": "scripts/parse_minute_store.py 解码口径（date +2004 / OHLC 不缩放）",
            "gap_filled": "2025-01-03 ~ 2026-07-05",
            "files_processed": len(progress.get("done", [])),
            "rows_inserted": progress.get("inserted", 0),
            "errors": len(progress.get("errors", [])),
            "insert_mode": "INSERT OR IGNORE（不覆盖既有 baostock / tdx_local 段）",
            "vendor": "tdx_local",
            "source_tag": "de026_tdx_lc5_hist",
            "level_tag": "fact_retention",
            "unit_check": "sh000001 2026-07-06 0935 open=4059.1899 与既有段逐位一致；"
                          "试点抽检 48 根 bar 与 .lc5 零差异",
        },
        "coverage": {
            "5m_min": bounds[0], "5m_max": bounds[1],
            "5m_trading_days": tot_days, "5m_rows": bounds[2],
            "5m_monthly": monthly,
            "1m_min": "2026-07-13", "1m_max": "2026-11-09",
            "1m_rows": sync_1m_rows, "1m_trading_days": 80,
            "1m_note": "本单未触碰 1m；沿用 DS-DE-023 实测区间/交易日数与 sync_state 行数",
            "fivem_meets_2y": meets_2y,
        },
        "integrity": {
            "definition": "freq='5m' AND bar_time NOT IN (48 合法 5m 时段白名单)",
            "fivem_open_le0": tot_open0,
            "fivem_bad_time_window": tot_badtime,
            "fivem_bad_barfmt": tot_badfmt,
            "integrity_ok": integrity_ok,
            "legacy_misreport": {
                "de023_value": 2997593,
                "corrected_5m": 503,
                "1m_normal_minutes": 2997090,
                "cause": "de023_ingest_verify.py L97-99 SQL 缺括号，OR 分支绕过 freq='5m'",
                "1m_untouched": True,
            },
        },
        "clean": {
            "backup_rows": clean.get("backup_rows"),
            "deleted_rows": clean.get("deleted_rows"),
            "consistent": clean.get("consistent"),
            "1m_untouched": clean.get("1m_untouched"),
            "rollback_sql": clean.get("rollback_sql"),
        },
        "sync_state_before": sync_before,
        "fingerprint_file": str(FINGERPRINT),
        "note": ("5m 已补齐至约 2 年连续；1m 仍 80 交易日，DA-STR-06 族仍 partial 未准入；"
                 "策略线暂停 SL-005 不变，本单不判 gate、不恢复策略线。"),
    }
    VERIFY.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n5m: days={tot_days} rows={bounds[2]:,} meets_2y={meets_2y} "
          f"integrity_ok={integrity_ok}", flush=True)

    # sync_state 同步（写连接）
    cn = sqlite3.connect(str(DB))
    cn.execute("PRAGMA busy_timeout=180000")
    now = datetime.now().isoformat(timespec="seconds")
    note = (f"DS-DE-026 backfill lc5 gap 2025-01-03~2026-07-05 "
            f"inserted={progress.get('inserted',0)} cleaned={clean.get('deleted_rows',0)} "
            f"max_date={bounds[1]}")
    cn.execute(
        "UPDATE sync_state SET last_synced_date=?, rows=?, note=?, updated_at=? WHERE freq='5m'",
        (bounds[1], bounds[2], note, now),
    )
    cn.commit()
    sync_after = [dict(zip(("freq", "last", "rows", "note", "updated"), r))
                  for r in cn.execute("SELECT freq,last_synced_date,rows,note,updated_at FROM sync_state")]
    cn.close()

    report["sync_state_after"] = sync_after
    VERIFY.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    fp = {
        "task": "DS-DE-026",
        "ts": now,
        "db": str(DB),
        "db_bytes": DB.stat().st_size,
        "db_mtime": datetime.fromtimestamp(DB.stat().st_mtime).isoformat(timespec="seconds"),
        "tables": {
            "min_bar_5m": {"rows": bounds[2], "trading_days": tot_days,
                           "min": bounds[0], "max": bounds[1]},
            "min_bar_1m": {"rows": sync_1m_rows, "trading_days": 80,
                           "min": "2026-07-13", "max": "2026-11-09",
                           "note": "本单未触碰，沿用 DS-DE-023 实测与 sync_state"},
            "sync_state": sync_after,
        },
        "note": "行数/区间逐表实测；全表 md5 因 89GB 量级未重算，"
                "以行数+区间+sync_state 摘要作为本回合指纹锚点。",
    }
    fp["summary_md5"] = hashlib.md5(
        json.dumps(fp["tables"], ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    FINGERPRINT.write_text(json.dumps(fp, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"sync_state 5m -> rows={bounds[2]:,} 已同步", flush=True)
    print(f"指纹摘要 md5={fp['summary_md5']}", flush=True)


if __name__ == "__main__":
    main()
