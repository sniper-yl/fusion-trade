# -*- coding: utf-8 -*-
"""
DS-DE-023 阶段3 · 入库与验证（baostock 5m 暂存 → 新库 + 四项验证）

设计（对齐派单阶段3 验证口径）：
- 入库只取「tdx 5m 起点之前的缺口段」：INSERT INTO new.min_bar SELECT * FROM staging
  WHERE trade_date < (SELECT MIN(trade_date) FROM new.min_bar WHERE freq='5m')。
  重叠日（=tdx 5m 起点）不重复插入，单独对拍。
- 验证：① 5m 覆盖 = 2024-11-12~2026-11-09（≈480 交易日/≈2 年）；② 0 损坏（bar 时段/每日根数/开<=0）；
  ③ 重叠区对拍（2025-01-02 baostock vs tdx 收盘价一致，1~2 跳内跨源舍入正常）；
  ④ 指纹重取 fingerprint_after_de023.json（旧锚点声明失效）。
- 声明口径由交付报告落实：只写「5m 已达 2 年 · 1m 未达 · 族待补」，不写「DA-STR-06 已达标」。

用法（用 3.14 python）：
  python scripts/de023_ingest_verify.py            # 入库 + 全验证
  python scripts/de023_ingest_verify.py --no-ingest  # 仅验证（已入库后复跑）
"""
import sqlite3
import json
import sys
import hashlib
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

NEW = PROJECT_ROOT / "data" / "store_str_minute_history.db"
PARSED = PROJECT_ROOT / "data" / "tdx_parsed"
STAGE = PARSED / "baostock_5m_staging.db"
EVID = PROJECT_ROOT / "data" / "de023"
EVID.mkdir(parents=True, exist_ok=True)
FINGERPRINT = PROJECT_ROOT / "data" / "fingerprint_after_de023.json"


def _conn(p):
    c = sqlite3.connect(str(p))
    c.execute("PRAGMA busy_timeout=60000")
    return c


def ingest():
    if not STAGE.exists():
        return {"ok": False, "error": "暂存库不存在，先跑阶段2"}
    cn = _conn(NEW)
    cs = _conn(STAGE)
    gap_start = cn.execute("SELECT MIN(trade_date) FROM min_bar WHERE freq='5m'").fetchone()[0]
    # 缺口头：staging 中 trade_date < gap_start 的行插入新库
    n_before = cn.execute("SELECT COUNT(*) FROM min_bar WHERE freq='5m'").fetchone()[0]
    cur = cn.cursor()
    inserted = 0
    for row in cs.execute(
        "SELECT code,market,freq,trade_date,bar_time,open,high,low,close,amount,volume,"
        "ingested_at,source_file,vendor,source,level_tag FROM min_bar "
        "WHERE freq='5m' AND trade_date < ?", (gap_start,)
    ):
        cur.execute(
            """INSERT OR IGNORE INTO min_bar
               (code,market,freq,trade_date,bar_time,open,high,low,close,amount,volume,
                ingested_at,source_file,vendor,source,level_tag)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", row)
        inserted += 1
    cn.commit()
    n_after = cn.execute("SELECT COUNT(*) FROM min_bar WHERE freq='5m'").fetchone()[0]
    cn.close(); cs.close()
    return {
        "ok": True,
        "gap_start_tdx_5m": gap_start,
        "staging_rows_scanned": inserted,
        "new_5m_before": n_before,
        "new_5m_after": n_after,
        "delta": n_after - n_before,
    }


def verify_coverage(cn):
    r5 = cn.execute(
        "SELECT MIN(trade_date), MAX(trade_date), COUNT(DISTINCT trade_date), COUNT(*) "
        "FROM min_bar WHERE freq='5m'").fetchone()
    r1 = cn.execute(
        "SELECT MIN(trade_date), MAX(trade_date), COUNT(DISTINCT trade_date), COUNT(*) "
        "FROM min_bar WHERE freq='1m'").fetchone()
    return {
        "5m_min": r5[0], "5m_max": r5[1], "5m_trading_days": r5[2], "5m_rows": r5[3],
        "1m_min": r1[0], "1m_max": r1[1], "1m_trading_days": r1[2], "1m_rows": r1[3],
        "fivem_meets_2y": (r5[2] >= 460),  # ≈2 年 ≈480 交易日，给 460 容差
    }


def verify_integrity(cn):
    # 每日根数分布（5m）
    per_day = cn.execute(
        "SELECT cnt, COUNT(*) FROM ("
        "SELECT trade_date, COUNT(*) cnt FROM min_bar WHERE freq='5m' GROUP BY trade_date) "
        "GROUP BY cnt ORDER BY cnt").fetchall()
    open_zero = cn.execute("SELECT COUNT(*) FROM min_bar WHERE freq='5m' AND open<=0").fetchone()[0]
    bad_time = cn.execute(
        "SELECT COUNT(*) FROM min_bar WHERE freq='5m' AND bar_time < '0930' OR bar_time > '1500' "
        "OR (bar_time > '1130' AND bar_time < '1305')").fetchone()[0]
    # bar_time 格式校验（应为 4 位）
    bad_fmt = cn.execute(
        "SELECT COUNT(*) FROM min_bar WHERE freq='5m' AND length(bar_time)!=4").fetchone()[0]
    return {
        "fivem_bars_per_day_distribution": {str(k): v for k, v in per_day},
        "fivem_open_le0": open_zero,
        "fivem_bad_time_window": bad_time,
        "fivem_bad_barfmt": bad_fmt,
        "integrity_ok": (open_zero == 0 and bad_time == 0 and bad_fmt == 0),
    }


def verify_overlap(cn):
    # 重叠日 = 新库 5m 起点（tdx 已有）
    gap_start = cn.execute("SELECT MIN(trade_date) FROM min_bar WHERE freq='5m'").fetchone()[0]
    # staging 中该日的 baostock 收盘价 vs 新库 tdx 收盘价
    cs = _conn(STAGE)
    bs = {f"{c}|{t}": c2 for (c, t, c2) in cs.execute(
        "SELECT code, bar_time, close FROM min_bar WHERE freq='5m' AND trade_date=?", (gap_start,))}
    cs.close()
    if not bs:
        return {"overlap_day": gap_start, "checked": 0, "max_diff": None,
                "note": "staging 无该日数据，跳过对拍"}
    rows = cn.execute(
        "SELECT code, bar_time, close FROM min_bar WHERE freq='5m' AND trade_date=?", (gap_start,)).fetchall()
    diffs = []
    matched = 0
    for (c, t, c2) in rows:
        k = f"{c}|{t}"
        if k in bs:
            matched += 1
            diffs.append(abs(float(c2) - float(bs[k])))
    max_diff = max(diffs) if diffs else None
    within = sum(1 for d in diffs if d <= 0.02)
    return {
        "overlap_day": gap_start,
        "tdx_rows": len(rows), "baostock_matched": matched,
        "max_close_diff": round(max_diff, 6) if max_diff is not None else None,
        "within_2tick": within,
        "overlap_ok": (max_diff is not None and max_diff <= 0.02),
    }


def fingerprint(cn):
    # 分块哈希，避免对 2 亿行 min_bar 逐行 repr 拖慢（fetchmany 降低 Python↔C 往返）。
    tables = [r[0] for r in cn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
        "ORDER BY name").fetchall()]
    out = {}
    for t in tables:
        cur = cn.execute(f'SELECT * FROM "{t}"')
        h = hashlib.md5()
        n = 0
        while True:
            chunk = cur.fetchmany(200000)
            if not chunk:
                break
            for row in chunk:
                h.update(repr(row).encode("utf-8", errors="replace"))
                h.update(b"\n")
            n += len(chunk)
        out[t] = {"rows": n, "md5": h.hexdigest()}
    FINGERPRINT.write_text(json.dumps(out, indent=2, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    return {"fingerprint_file": str(FINGERPRINT), "tables": out}


def main():
    no_ingest = "--no-ingest" in sys.argv
    cn = _conn(NEW)
    ingest_res = None
    if not no_ingest:
        ingest_res = ingest()
        print("INGEST:", json.dumps(ingest_res, ensure_ascii=False))
    cov = verify_coverage(cn)
    integ = verify_integrity(cn)
    ov = verify_overlap(cn)
    fp = fingerprint(cn)
    cn.close()
    result = {
        "ok": True,
        "ingest": ingest_res,
        "coverage": cov,
        "integrity": integ,
        "overlap": ov,
        "fingerprint": {k: v for k, v in fp.items() if k != "tables"},
        "fivem_meets_2y": cov["fivem_meets_2y"],
        "note_family_not_ok": "1m 仅 %s 交易日，DA-STR-06 族仍未达标；仅 5m 达标" % cov["1m_trading_days"],
    }
    (EVID / "ingest_verify.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
