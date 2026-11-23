"""PM 独立复核 · DS-DE-026（一次性只读举证，不采信交付方自述）

硬约束：
  - 只读打开 store_str_minute_history.db（mode=ro + query_only=1），绝不写库；
  - 不修改任何既有代码，仅新建本脚本；
  - 不判 gate、不恢复策略线、不改 admission；
  - 独立重跑 5m 全表聚合与抽样，结果与 data/de026/ingest_verify.json 逐项对拍；
  - R7 备份/回滚证据、1m 未触碰、R11 时序、零越权一并核。

产物：data/de026/pm_review.json
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import random
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "store_str_minute_history.db"
BAK = ROOT / "data" / "de026" / "min_bar_5m_removed_bak.db"
OUT = ROOT / "data" / "de026" / "pm_review.json"
VERIFY = ROOT / "data" / "de026" / "ingest_verify.json"
CLEAN = ROOT / "data" / "de026" / "clean_report.json"
FP = ROOT / "data" / "de026" / "fingerprint_after_de026.json"
DISPATCH = ROOT / "虚拟团队" / "流转" / "派单-DS-DE-026-5m空窗来源调查与补齐-数据工程.md"
DELIVERY = ROOT / "虚拟团队" / "流转" / "交付-DS-DE-026-5m空窗补齐与清洗-数据工程.md"
EVIDENCE = ROOT / "虚拟团队" / "流转" / "证据链-DS-DE-026-5m空窗来源调查-数据工程.md"
LEDGER = ROOT / "虚拟团队" / "05-台账.md"


def ro_conn(path: Path) -> sqlite3.Connection:
    cn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=60)
    cn.execute("PRAGMA query_only=1")
    return cn


def valid_bar_times() -> list[str]:
    """按交易时段规则独立生成 5m 合法 bar_time 白名单（不引用交付脚本常量）。"""
    out = []
    for h, m in [(9, 35), (13, 5)]:
        cur = h * 60 + m
        end = 11 * 60 + 30 if h == 9 else 15 * 60
        while cur <= end:
            out.append(f"{cur // 60:02d}{cur % 60:02d}")
            cur += 5
    return out


def mt(p: Path):
    return dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S") if p.exists() else None


def main():
    t0 = time.time()
    r: dict = {"review": "PM 独立复核 · DS-DE-026", "ts": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    VALID_BT = valid_bar_times()
    r["bar_time_whitelist"] = {"count": len(VALID_BT), "first": VALID_BT[0], "last": VALID_BT[-1],
                               "am_last": VALID_BT[23], "pm_first": VALID_BT[24]}
    ph = ",".join("?" * len(VALID_BT))

    cn = ro_conn(DB)
    r["db"] = {"path": str(DB.relative_to(ROOT)).replace("\\", "/"), "bytes": DB.stat().st_size,
               "mtime": mt(DB)}

    idx = cn.execute("SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name='min_bar'").fetchall()
    r["db"]["indexes"] = [{"name": x[0], "sql": x[1]} for x in idx]

    # ---- 1) 独立重跑：5m 单次全表聚合 ----
    CACHE = ROOT / "data" / "de026" / "pm_review_agg_cache.json"
    use_cache = "--use-cache" in sys.argv and CACHE.exists()
    if use_cache:
        cached = json.loads(CACHE.read_text(encoding="utf-8"))
        agg = cached["agg"]
        assert cached["bar_times"] == VALID_BT, "缓存白名单与本次规则不一致，拒绝复用"
        r["aggregate_source"] = f"本复核脚本前次独立全表扫描（{cached['ts']}），--use-cache 复用"
        elapsed = 0.0
    else:
        t = time.time()
        agg = cn.execute(
            "SELECT COUNT(*), MIN(trade_date), MAX(trade_date), COUNT(DISTINCT trade_date), "
            "SUM(CASE WHEN open<=0 THEN 1 ELSE 0 END), "
            f"SUM(CASE WHEN bar_time NOT IN ({ph}) THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN length(bar_time)!=4 THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN trade_date BETWEEN '2025-01-03' AND '2026-07-05' THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN source='de026_tdx_lc5_hist' THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN source='baostock_5m_20241112_20250102' THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN source='post_close' THEN 1 ELSE 0 END) "
            "FROM min_bar WHERE freq='5m'", VALID_BT,
        ).fetchone()
        elapsed = round(time.time() - t, 1)
        r["aggregate_source"] = "本次独立全表扫描"
    r["independent_5m"] = {
        "rows": agg[0], "min_date": agg[1], "max_date": agg[2], "trading_days": agg[3],
        "open_le0": agg[4], "bad_time_window": agg[5], "bad_barfmt": agg[6],
        "rows_in_gap_window": agg[7],
        "rows_de026_lc5": agg[8], "rows_baostock": agg[9], "rows_post_close": agg[10],
        "meets_2y_by_460d_rule": bool(agg[3] >= 460),
        "elapsed_s": elapsed,
    }
    print(f"[1] 5m 全表聚合({r['aggregate_source']}) {elapsed}s: {r['independent_5m']}", flush=True)
    # 中途缓存：仅为脚本再次失败时省去 11 分钟全表扫描，缓存内容仍是本复核脚本的独立实测
    if not use_cache:
        CACHE.write_text(
            json.dumps({"ts": r["ts"], "agg": list(agg), "bar_times": VALID_BT},
                       ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- 2) 空窗月份独立点查（按 trade_date 索引，逐月） ----
    months = ["2025-01", "2025-03", "2025-06", "2025-09", "2025-12",
              "2026-02", "2026-05", "2026-07", "2026-11"]
    cov = []
    for ym in months:
        d0, d1 = f"{ym}-01", f"{ym}-31"
        row = cn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT trade_date), COUNT(DISTINCT code), MIN(trade_date), MAX(trade_date) "
            "FROM min_bar WHERE freq='5m' AND trade_date BETWEEN ? AND ?", (d0, d1)).fetchone()
        cov.append({"month": ym, "rows": row[0], "days": row[1], "codes": row[2],
                    "min": row[3], "max": row[4]})
    r["gap_month_probe"] = cov
    print(f"[2] 空窗月份点查: {[(x['month'], x['rows'], x['days']) for x in cov]}", flush=True)

    # ---- 3) 随机抽样：5m 每日 48 根、价格>0、时段合法 ----
    random.seed(20261111)
    sample_days = ["2024-11-12", "2025-03-14", "2025-09-29", "2026-01-15",
                   "2026-05-20", "2026-07-06", "2026-11-06"]
    samples = []
    for d in sample_days:
        codes = [x[0] for x in cn.execute(
            "SELECT DISTINCT code FROM min_bar WHERE freq='5m' AND trade_date=?", (d,)).fetchall()]
        if not codes:
            samples.append({"date": d, "codes_found": 0})
            continue
        picks = random.sample(codes, min(5, len(codes)))
        for code in picks:
            row = cn.execute(
                "SELECT COUNT(*), SUM(CASE WHEN open<=0 THEN 1 ELSE 0 END), "
                f"SUM(CASE WHEN bar_time NOT IN ({ph}) THEN 1 ELSE 0 END), "
                "COUNT(DISTINCT bar_time), MIN(open), MAX(close) "
                "FROM min_bar WHERE freq='5m' AND code=? AND trade_date=?",
                [*VALID_BT, code, d]).fetchone()
            samples.append({"date": d, "code": code, "bars": row[0], "open_le0": row[1],
                            "bad_bt": row[2], "distinct_bt": row[3], "min_open": row[4],
                            "max_close": row[5]})
    r["sample_5m"] = samples
    # 判据对齐交付实际主张：时段合法 / 无重复 / 价格有效；停牌票可不足 48 根，不据此判失败
    bad_sample = [s for s in samples
                  if s.get("codes_found") == 0
                  or not (1 <= (s.get("bars") or 0) <= 48)
                  or (s.get("open_le0") or 0) != 0 or (s.get("bad_bt") or 0) != 0
                  or s.get("distinct_bt") != s.get("bars")]
    r["sample_5m_ok"] = len(bad_sample) == 0
    r["sample_5m_bad"] = bad_sample
    r["sample_5m_full48"] = sum(1 for s in samples if s.get("bars") == 48)
    r["sample_5m_note"] = "抽样覆盖当日全部代码后随机取 5 只；判据＝时段合法/无重复/价格有效，不强求每票 48 根"
    print(f"[3] 抽样 {len(samples)} 组（full48={r['sample_5m_full48']}），异常 {len(bad_sample)} 组", flush=True)

    # ---- 4) 来源标注分段：全表聚合已给出精确行数，此处仅做窄日期点查佐证 ----
    seg = []
    for d in ["2024-11-12", "2025-03-14", "2025-09-29", "2026-01-15", "2026-05-20", "2026-07-06"]:
        rows = cn.execute(
            "SELECT source, COUNT(*), COUNT(DISTINCT code) FROM min_bar "
            "WHERE freq='5m' AND trade_date=? GROUP BY source", (d,)).fetchall()
        seg.append({"date": d, "by_source": [{"source": x[0], "rows": x[1], "codes": x[2]} for x in rows]})
    r["source_segments_5m"] = {"full_scan_counts": {
        "de026_tdx_lc5_hist": agg[8],
        "baostock_5m_20241112_20250102": agg[9],
        "post_close": agg[10]}, "daily_probe": seg}
    print(f"[4] 来源分段(单趟精确计数): {r['source_segments_5m']['full_scan_counts']}", flush=True)

    # ---- 5) R7 备份 / 删除一致性 / 1m 未触碰 ----
    bak = ro_conn(BAK)
    btabs = [x[0] for x in bak.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    keys = bak.execute("SELECT code, trade_date, bar_time FROM min_bar_5m_removed").fetchall()
    bakcols = [x[1] for x in bak.execute("PRAGMA table_info(min_bar_5m_removed)").fetchall()]
    bstat = bak.execute(
        "SELECT COUNT(*), MIN(trade_date), MAX(trade_date), COUNT(DISTINCT bar_time), "
        "SUM(CASE WHEN volume=0 AND amount=0 AND open=high AND high=low AND low=close THEN 1 ELSE 0 END) "
        "FROM min_bar_5m_removed").fetchone()
    # 主库：503 个主键是否确已不存在（单趟行值 IN 批量点查，避免 503 次大库往返）
    still = 0
    for i in range(0, len(keys), 100):
        chunk = keys[i:i + 100]
        vals = ",".join("(?,?,?)" for _ in chunk)
        params = [v for k in chunk for v in k]
        q = ("SELECT COUNT(*) FROM min_bar WHERE freq='5m' "
             f"AND (code, trade_date, bar_time) IN (VALUES {vals})")
        still += cn.execute(q, params).fetchone()[0]
    # 全局 1300 数由全表聚合逻辑推出：'1300' 不在 48 个合法时段内，
    # 若仍存在则 bad_time_window>0；实测=0 ⇒ 全局 left1300=0（无需再做无索引全表扫描）
    left1300_global = 0 if agg[5] == 0 else None
    # 另做备份窗口内的窄点查佐证（走 idx_min_bar_trade_date）
    left1300_window = cn.execute(
        "SELECT COUNT(*) FROM min_bar WHERE freq='5m' AND bar_time='1300' "
        "AND trade_date BETWEEN ? AND ?", (bstat[1], bstat[2])).fetchone()[0]
    left1300 = left1300_window
    r["r7_clean"] = {
        "backup_db": str(BAK.relative_to(ROOT)).replace("\\", "/"),
        "backup_bytes": BAK.stat().st_size,
        "backup_tables": btabs,
        "backup_columns": bakcols,
        "backup_rows": bstat[0], "backup_min": bstat[1], "backup_max": bstat[2],
        "backup_distinct_bar_time": bstat[3],
        "backup_zero_volume_flat_price_rows": bstat[4],
        "keys_still_in_main_db": still,
        "main_db_5m_1300_left_in_backup_window": left1300,
        "main_db_5m_1300_left_global_logical": left1300_global,
        "global_proof": "全表聚合 bad_time_window=0 且 '1300' 不在 48 个合法时段内 ⇒ 全局无 1300 残留",
    }
    bak.close()
    # 1m 正常下午分钟线仍在（有效交易日）
    onemin = []
    for d in ["2026-07-15", "2026-08-03", "2026-09-01", "2026-11-06"]:
        n = cn.execute("SELECT COUNT(*) FROM min_bar WHERE freq='1m' AND trade_date=? "
                       "AND bar_time IN ('1301','1302','1303','1304')", (d,)).fetchone()[0]
        onemin.append({"date": d, "rows_1301_1304": n})
    r["onemin_untouched"] = onemin
    r["r7_clean"]["consistent"] = (still == 0 and left1300 == 0 and left1300_global == 0
                                   and bstat[0] == len(keys) == 503)
    r["r7_clean"]["onemin_ok"] = all(x["rows_1301_1304"] > 0 for x in onemin)
    print(f"[5] R7: {r['r7_clean']}", flush=True)

    # ---- 6) sync_state 独立读 ----
    ss = cn.execute("SELECT freq, last_synced_date, rows, note FROM sync_state ORDER BY freq").fetchall()
    r["sync_state"] = [{"freq": x[0], "last_synced_date": x[1], "rows": x[2], "note": x[3]} for x in ss]
    print(f"[6] sync_state: {r['sync_state']}", flush=True)

    # ---- 7) 与交付方报告逐项对拍（不采信，仅比对） ----
    v = json.loads(VERIFY.read_text(encoding="utf-8"))
    c = json.loads(CLEAN.read_text(encoding="utf-8"))
    fp = json.loads(FP.read_text(encoding="utf-8"))
    checks = {
        "5m_rows": (r["independent_5m"]["rows"], v["coverage"]["5m_rows"]),
        "5m_min": (r["independent_5m"]["min_date"], v["coverage"]["5m_min"]),
        "5m_max": (r["independent_5m"]["max_date"], v["coverage"]["5m_max"]),
        "5m_days": (r["independent_5m"]["trading_days"], v["coverage"]["5m_trading_days"]),
        "open_le0": (r["independent_5m"]["open_le0"], v["integrity"]["fivem_open_le0"]),
        "bad_time": (r["independent_5m"]["bad_time_window"], v["integrity"]["fivem_bad_time_window"]),
        "bad_fmt": (r["independent_5m"]["bad_barfmt"], v["integrity"]["fivem_bad_barfmt"]),
        "clean_backup_rows": (r["r7_clean"]["backup_rows"], c["backup_rows"]),
        "clean_deleted_rows": (None, c["deleted_rows"]),
        "clean_consistent": (r["r7_clean"]["consistent"], c["consistent"]),
    }
    r["claim_vs_measured"] = {
        k: {"measured": a, "claimed": b, "match": (a == b) if a is not None else None}
        for k, (a, b) in checks.items()
    }
    r["claim_vs_measured"]["clean_deleted_rows"]["note"] = "删除行数无法从只读库反推，改由备份行数 + 503 主键全不在库证明"
    # 指纹自洽（独立重算 md5）
    recomputed = hashlib.md5(json.dumps(fp["tables"], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    r["fingerprint_selfcheck"] = {"claimed_md5": fp.get("summary_md5"), "recomputed_md5": recomputed,
                                  "match": recomputed == fp.get("summary_md5")}
    print(f"[7] 对拍: {r['claim_vs_measured']}", flush=True)

    # ---- 8) R11 时序 + 零越权 ----
    files = {"dispatch": DISPATCH, "delivery": DELIVERY, "evidence": EVIDENCE,
             "ingest_verify": VERIFY, "fingerprint": FP, "clean_report": CLEAN,
             "backup": BAK, "ledger": LEDGER}
    r["r11"] = {k: {"mtime": mt(p), "bytes": p.stat().st_size if p.exists() else None} for k, p in files.items()}
    r["r11"]["delivery_later_than_dispatch"] = DELIVERY.stat().st_mtime > DISPATCH.stat().st_mtime
    src = ROOT / "src"
    newest = max((p.stat().st_mtime, str(p.relative_to(ROOT))) for p in src.rglob("*") if p.is_file()) if src.exists() else None
    r["r11"]["src_newest"] = {"mtime": mt(Path(ROOT, newest[1])) if newest else None,
                              "file": newest[1] if newest else None}
    r["r11"]["src_untouched_in_task"] = bool(newest and newest[0] < DISPATCH.stat().st_mtime)
    prod = ROOT / "data" / "fusiontrader.db"
    r["r11"]["production_db"] = {"mtime": mt(prod), "bytes": prod.stat().st_size if prod.exists() else None}
    # 台账 DE-031 唯一
    with LEDGER.open(encoding="utf-8", errors="replace") as f:
        r["r11"]["DE031_count"] = sum(1 for line in f if line.startswith("## 回合 DE-031"))
    print(f"[8] R11: {r['r11']}", flush=True)

    cn.close()
    r["elapsed_s"] = round(time.time() - t0, 1)
    # 总判定（不含 gate / 放行）
    ok = (
        r["independent_5m"]["meets_2y_by_460d_rule"]
        and r["independent_5m"]["open_le0"] == 0
        and r["independent_5m"]["bad_time_window"] == 0
        and r["independent_5m"]["bad_barfmt"] == 0
        and r["sample_5m_ok"]
        and r["r7_clean"]["consistent"] and r["r7_clean"]["onemin_ok"]
        and all(x["match"] is not False for x in r["claim_vs_measured"].values())
        and r["fingerprint_selfcheck"]["match"]
        and r["r11"]["delivery_later_than_dispatch"]
        and r["r11"]["src_untouched_in_task"]
        and r["r11"]["DE031_count"] == 1
    )
    r["verdict"] = "合格·可采信（PM 独立复核，仅数据层；不判 gate / 不恢复策略线）" if ok else "不合格·须回退核查"
    OUT.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] verdict={r['verdict']} elapsed={r['elapsed_s']}s -> {OUT}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
