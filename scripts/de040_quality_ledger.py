# -*- coding: utf-8 -*-
"""DS-DE-040 · 数据质量可核查性补强（T1 registry 覆盖起止实测回填 + T2 质量指标汇总）

六步安全通道（DS-DE-008）：
  0 snapshot → 1 backup(目标表) → 2 replica 验证 → 3 T2 指标计算（只读）
  → 4 main 写 registry → 5 新指纹锚点 → 6 selfcheck

用法：
  python scripts/de040_quality_ledger.py            # 全流程（会写 registry）
  python scripts/de040_quality_ledger.py --stage t2 # 只读复算 T1/T2，不写库
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
MARGIN_DB = ROOT / "data" / "store_sys_margin.db"
EVID = ROOT / "data" / "de040"
BACKUP_DIR = ROOT / "data" / "backup_de040"
ANCHOR = ROOT / "data" / "fingerprint_after_de040.json"

CANDIDATES = ["DATA-033", "DATA-034", "DATA-035", "DATA-036", "DATA-037", "DATA-038"]


def NOW():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def ro(p: Path):
    c = sqlite3.connect("file:%s?mode=ro" % str(p).replace("\\", "/"), uri=True)
    c.execute("PRAGMA query_only=1")
    return c


def q1(c, sql, args=()):
    return c.execute(sql, args).fetchone()


def save_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def md5_file(p: Path):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint(db_path: Path):
    """流式逐表指纹（行数 + 内容 md5），避免大表 fetchall 爆内存。"""
    conn = ro(db_path)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    out = {}
    for t in tables:
        t0 = time.time()
        h = hashlib.md5()
        n = 0
        for row in conn.execute('SELECT * FROM "%s"' % t):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
        if n > 500000:
            print("    fp %-26s %10d rows  %.1fs" % (t, n, time.time() - t0))
    conn.close()
    return out


# ---------------- stage 0 : snapshot ----------------
def stage_snapshot():
    EVID.mkdir(parents=True, exist_ok=True)
    c = ro(DB)
    reg = {}
    for r in c.execute("SELECT name,kind,cover_start,cover_end,frequency,quality_status,notes "
                       "FROM data_source_registry ORDER BY name"):
        reg[r[0]] = {"kind": r[1], "cover_start": r[2], "cover_end": r[3],
                     "frequency": r[4], "quality_status": r[5], "notes": r[6]}
    c.close()
    snap = {"as_of": NOW(), "db": str(DB), "registry_rows": len(reg), "registry": reg,
            "candidates": {k: reg.get(k) for k in CANDIDATES}}
    save_json(EVID / "snapshot_de040.json", snap)
    print("[snapshot] registry %d 行，candidate %d 行" % (len(reg), sum(1 for v in reg.values() if v["kind"] == "candidate")))
    return snap


# ---------------- stage 1 : backup（只备份目标表，可精确回滚） ----------------
def stage_backup():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dst = BACKUP_DIR / "pre_de040_registry.db"
    if dst.exists():
        dst.unlink()
    # 只备份目标表（全库 3.6GB 与单表回滚无关，R7 要求为「写前可精确回滚」）
    con = sqlite3.connect(str(dst))
    ddl = ro(DB).execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='data_source_registry'").fetchone()[0]
    con.execute(ddl)
    rows = ro(DB).execute("SELECT * FROM data_source_registry").fetchall()
    con.executemany("INSERT INTO data_source_registry VALUES (%s)" % ",".join("?" * len(rows[0])), rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM data_source_registry").fetchone()[0]
    con.close()

    (BACKUP_DIR / "rollback.sql").write_text(
        "BEGIN;\n"
        "DELETE FROM data_source_registry;\n"
        "-- 从备份库精确回滚（16 行）\n"
        "ATTACH '%s' AS bak;\n"
        "INSERT INTO data_source_registry SELECT * FROM bak.data_source_registry;\n"
        "DETACH bak;\n"
        "COMMIT;\n" % str(dst).replace("\\", "/"),
        encoding="utf-8")
    save_json(BACKUP_DIR / "backup_manifest_de040.json",
              {"as_of": NOW(), "table": "data_source_registry", "rows": n,
               "dst": str(dst), "rollback": str(BACKUP_DIR / "rollback.sql")})
    print("[backup] data_source_registry %d 行 → %s" % (n, dst.name))
    return n


# ---------------- stage 2 : replica 验证 ----------------
def stage_replica():
    """在只含目标表的副本上试跑 UPDATE，验证 SQL/影响行数，不动生产库。"""
    rep = EVID / "replica_de040.db"
    if rep.exists():
        rep.unlink()
    db_snapshot.replica(BACKUP_DIR / "pre_de040_registry.db", rep)
    con = sqlite3.connect(str(rep))
    upd = REGISTRY_UPDATES["DATA-036"]
    cur = con.execute("UPDATE data_source_registry SET cover_start=?, cover_end=?, notes=notes||? WHERE name=?",
                      (upd["cover_start"], upd["cover_end"], upd["notes_append"], "DATA-036"))
    con.commit()
    changed = cur.rowcount
    row = con.execute("SELECT cover_start,cover_end FROM data_source_registry WHERE name='DATA-036'").fetchone()
    total = con.execute("SELECT COUNT(*) FROM data_source_registry").fetchone()[0]
    con.close()
    ok = (changed == 1 and row == (upd["cover_start"], upd["cover_end"]) and total == 16)
    save_json(EVID / "replica_verify_de040.json",
              {"as_of": NOW(), "affected_rows": changed, "row_after": row,
               "total_rows": total, "ok": ok})
    rep.unlink()
    if not ok:
        raise SystemExit("replica 验证失败：affected=%s row=%s total=%s" % (changed, row, total))
    print("[replica] UPDATE affected=%d row=%s total=%d → 通过" % (changed, row, total))


# ---------------- stage 3 : T1 证据 + T2 指标（纯只读） ----------------
CHECKS = [
    # (id, 检查项, SQL/期望描述, 表)
    ("C01", "stock_daily 主键(code,trade_date)唯一",
     "SELECT COUNT(*) FROM (SELECT code,trade_date FROM stock_daily GROUP BY 1,2 HAVING COUNT(*)>1)", 0),
    ("C02", "stock_daily OHLC 四列无空值",
     "SELECT COUNT(*) FROM stock_daily WHERE open IS NULL OR high IS NULL OR low IS NULL OR close IS NULL", 0),
    ("C03", "stock_daily 价格关系合理(high>=max(o,c) 且 low<=min(o,c))",
     "SELECT COUNT(*) FROM stock_daily WHERE high<low OR high<open OR high<close OR low>open OR low>close", 0),
    ("C04", "stock_daily 收盘价为正",
     "SELECT COUNT(*) FROM stock_daily WHERE close<=0", 0),
    ("C05", "stock_daily 交易日全部落在 trade_calendar 开市日内",
     "SELECT COUNT(*) FROM (SELECT DISTINCT trade_date FROM stock_daily) d "
     "WHERE NOT EXISTS(SELECT 1 FROM trade_calendar c WHERE c.trade_date=d.trade_date AND c.is_open=1)", 0),
    ("C06", "stock_daily 月度覆盖无断月",
     "SELECT COUNT(*) FROM (SELECT DISTINCT substr(trade_date,1,7) m FROM stock_daily)", None),
    ("C07", "daily_market_cap 主键(code,trade_date)唯一",
     "SELECT COUNT(*) FROM (SELECT code,trade_date FROM daily_market_cap GROUP BY 1,2 HAVING COUNT(*)>1)", 0),
    ("C08", "daily_market_cap 流通市值为正",
     "SELECT COUNT(*) FROM daily_market_cap WHERE circulating_mv<=0", 0),
    ("C09", "daily_market_cap 交易日 ⊆ stock_daily 交易日",
     "SELECT COUNT(*) FROM (SELECT DISTINCT trade_date FROM daily_market_cap) d "
     "WHERE NOT EXISTS(SELECT 1 FROM stock_daily s WHERE s.trade_date=d.trade_date)", 0),
    ("C10", "share_capital 主键(code,change_date)唯一",
     "SELECT COUNT(*) FROM (SELECT code,change_date FROM share_capital GROUP BY 1,2 HAVING COUNT(*)>1)", 0),
    ("C11", "share_capital 总股本为正",
     "SELECT COUNT(*) FROM share_capital WHERE total_shares<=0", 0),
    ("C12", "trade_calendar 日期唯一",
     "SELECT COUNT(*) FROM (SELECT trade_date FROM trade_calendar GROUP BY 1 HAVING COUNT(*)>1)", 0),
    ("C13", "trade_calendar 覆盖 stock_daily 全区间(2010-01-01~2026-12-31)",
     "SELECT COUNT(*) FROM trade_calendar WHERE trade_date BETWEEN '2010-01-01' AND '2026-12-31'", None),
    ("C14", "universe_snapshot 主键(rebalance_date,code)唯一",
     "SELECT COUNT(*) FROM (SELECT rebalance_date,code FROM universe_snapshot GROUP BY 1,2 HAVING COUNT(*)>1)", 0),
    ("C15", "universe_snapshot rule_version 唯一",
     "SELECT COUNT(*) FROM (SELECT rule_version FROM universe_snapshot GROUP BY 1)", 1),
    ("C16", "universe_snapshot 入选行不带排除原因",
     "SELECT COUNT(*) FROM universe_snapshot WHERE included=1 AND exclude_reason IS NOT NULL", 0),
    ("C17", "universe_snapshot st_unknown 仅存于已裁定整期不可用的 2010-01-29（该期 1,666 行）",
     "SELECT COUNT(*) FROM universe_snapshot WHERE exclude_reason='st_unknown' AND rebalance_date<>'2010-01-29'", 0),
    ("C18", "stock_st_period 区间合法(end_date>=start_date)",
     "SELECT COUNT(*) FROM stock_st_period WHERE end_date<start_date", 0),
    ("C19", "stock_st_period 同码区间不重叠",
     "SELECT COUNT(*) FROM stock_st_period a JOIN stock_st_period b "
     "ON a.code=b.code AND a.rowid<b.rowid AND a.start_date<=b.end_date AND b.start_date<=a.end_date", 0),
    ("C20", "stock_lhb_detail 主键唯一",
     "SELECT COUNT(*) FROM (SELECT code,trade_date,reason FROM stock_lhb_detail GROUP BY 1,2,3 HAVING COUNT(*)>1)", 0),
    ("C21", "stock_lhb_seat 主键唯一",
     "SELECT COUNT(*) FROM (SELECT code,trade_date,reason,direction,rank,seat_name FROM stock_lhb_seat "
     "GROUP BY 1,2,3,4,5,6 HAVING COUNT(*)>1)", 0),
    ("C22", "stock_meta 代码唯一",
     "SELECT COUNT(*) FROM (SELECT code FROM stock_meta GROUP BY 1 HAVING COUNT(*)>1)", 0),
    ("C23", "stock_daily 代码 ⊆ stock_meta 在册代码",
     "SELECT COUNT(*) FROM (SELECT DISTINCT code FROM stock_daily) d "
     "WHERE NOT EXISTS(SELECT 1 FROM stock_meta m WHERE m.code=d.code)", 0),
]


def stage_t2():
    out = {"generated_at": NOW(), "as_of": NOW(),
           "db": str(DB), "margin_db": str(MARGIN_DB),
           "definitions": {
               "real_rate": ("真实率 = 1 − 被质量台账判定的不合格记录数 ÷ 该口径应检记录总数。"
                             "分子分母均取库内实扫值，明细级以 (code,trade_date) 去重计、证券级以 code 去重计；"
                             "对应 DAMA-DMBOK Accuracy 维度，**不等于完整率**（行数凑齐不代表值正确）。"),
               "check_pass_rate": ("校验通过率 = 通过项数 ÷ 本轮执行检查项总数。"
                                   "检查项清单固定写死在本脚本 CHECKS 常量内（C01~C23），逐项给期望值与实测值，"
                                   "对应 Great Expectations expectation success rate（pass/total）口径。"),
               "open_items": ("未闭环项 = quality_ledger 中 resolved=0 的去重问题数 + dirty_data_ledger 全部记录数"
                              "（dirty_data_ledger 无 resolved 字段，按未闭环计，口径在此写明）。")
           }}

    c = ro(DB)
    # ---- 实扫两本账 ----
    ql_total = q1(c, "SELECT COUNT(*) FROM quality_ledger")[0]
    ql_unres = q1(c, "SELECT COUNT(*) FROM quality_ledger WHERE resolved=0")[0]
    ql_pairs = q1(c, "SELECT COUNT(*) FROM (SELECT DISTINCT code,trade_date FROM quality_ledger)")[0]
    ql_codes = q1(c, "SELECT COUNT(*) FROM (SELECT DISTINCT code FROM quality_ledger)")[0]
    ql_by_type = [{"issue_type": r[0], "rows": r[1], "resolved": r[2]}
                  for r in c.execute("SELECT issue_type,COUNT(*),SUM(resolved) FROM quality_ledger GROUP BY 1 ORDER BY 2 DESC")]
    ql_by_level = [{"level_tag": r[0], "rows": r[1]}
                   for r in c.execute("SELECT level_tag,COUNT(*) FROM quality_ledger GROUP BY 1")]
    dl_total = q1(c, "SELECT COUNT(*) FROM dirty_data_ledger")[0]
    dl_by_issue = [{"issue": r[0], "rows": r[1], "distinct_codes": r[2]}
                   for r in c.execute("SELECT issue,COUNT(*),COUNT(DISTINCT code) FROM dirty_data_ledger GROUP BY 1 ORDER BY 2 DESC")]

    # ---- 对账 ----
    sd_rows = q1(c, "SELECT COUNT(*) FROM stock_daily")[0]
    sd_codes = q1(c, "SELECT COUNT(DISTINCT code) FROM stock_daily")[0]
    ql_pairs_in_sd = q1(c, "SELECT COUNT(*) FROM (SELECT DISTINCT code,trade_date FROM quality_ledger) p "
                           "WHERE EXISTS(SELECT 1 FROM stock_daily s WHERE s.code=p.code AND s.trade_date=p.trade_date)")[0]
    ql_pairs_pre2010 = q1(c, "SELECT COUNT(*) FROM (SELECT DISTINCT code,trade_date FROM quality_ledger) "
                             "WHERE trade_date<'2010-01-04'")[0]
    meta_codes = q1(c, "SELECT COUNT(DISTINCT code) FROM stock_meta")[0]
    sc_codes = q1(c, "SELECT COUNT(DISTINCT code) FROM share_capital")[0]
    nodata_codes = q1(c, "SELECT COUNT(DISTINCT code) FROM dirty_data_ledger WHERE issue='NO_DATA'")[0]
    nodata_filled = q1(c, "SELECT COUNT(*) FROM (SELECT DISTINCT code FROM dirty_data_ledger WHERE issue='NO_DATA') d "
                          "WHERE EXISTS(SELECT 1 FROM stock_daily s WHERE s.code=d.code)")[0]
    nodata_still_missing = nodata_codes - nodata_filled
    noshare_codes = q1(c, "SELECT COUNT(DISTINCT code) FROM dirty_data_ledger WHERE issue='NO_SHARE_HISTORY'")[0]
    noshare_filled = q1(c, "SELECT COUNT(*) FROM (SELECT DISTINCT code FROM dirty_data_ledger WHERE issue='NO_SHARE_HISTORY') d "
                           "WHERE EXISTS(SELECT 1 FROM share_capital s WHERE s.code=d.code)")[0]

    out["ledger_scan"] = {
        "quality_ledger": {"rows": ql_total, "unresolved_rows": ql_unres,
                           "distinct_problem_records": ql_pairs, "distinct_codes": ql_codes,
                           "by_issue_type": ql_by_type, "by_level_tag": ql_by_level},
        "dirty_data_ledger": {"rows": dl_total, "unresolved_rows": dl_total,
                              "note": "无 resolved 字段，按未闭环计", "by_issue": dl_by_issue},
    }

    out["real_rate"] = [
        {"scope": "明细级·复权可算性（quality_ledger 标记的前收盘缺失行，仅计落在 stock_daily 覆盖域内者）",
         "granularity": "code+trade_date 行级",
         "numerator_bad": ql_pairs_in_sd, "denominator_total": sd_rows,
         "real_rate": round(1 - ql_pairs_in_sd / sd_rows, 8),
         "note": ("台账 580 行经 (code,trade_date) 去重后为 %d 条真实问题行（`adjfactor_backfill_hist` 与 `_hist2` 两轮记为同一批 285 对、"
                  "早期 `adjfactor_backfill` 10 行是其子集，去重比 580/285=2.04），故分子取去重值而非台账行数；"
                  "再扣除 %d 条落在 2010-01-04 之前（stock_daily 覆盖域外，库内无对应行）→ 域内分子 %d；"
                  "余 %d 条在库内无对应行情行（停牌/未上市日），不计入分子分母。"
                  "【DS-DE-071·2026-11-17 R7 追加】detail='NO_GBBQ_RECORD'（旧口径 540 行）trade_date 已置 NULL，"
                  "不计入可算性缺口分子（gbbq 全历史零记录、无事件日可锚）；可算性缺口分子现仅含 "
                  "detail='COMPUTABILITY:P_prev_missing@…' 类可计算行。"
                  % (ql_pairs, ql_pairs_pre2010, ql_pairs_in_sd, ql_pairs - ql_pairs_pre2010 - ql_pairs_in_sd))},
        {"scope": "证券级·行情可得性（dirty NO_DATA 中仍无行情的代码）",
         "granularity": "code 级",
         "numerator_bad": nodata_still_missing, "denominator_total": meta_codes,
         "real_rate": round(1 - nodata_still_missing / meta_codes, 8),
         "note": "NO_DATA 登记 %d 只，其中 %d 只后续已入库（台账未回写=未闭环但事实已消除），仍缺 %d 只；"
                 "分母为 stock_meta 在册代码数，与 stock_daily 的 %d 只缺口严格闭合（%d+%d=%d）"
                 % (nodata_codes, nodata_filled, nodata_still_missing, sd_codes,
                    sd_codes, nodata_still_missing, meta_codes)},
        {"scope": "证券级·股本历史可得性（dirty NO_SHARE_HISTORY 中仍无股本记录的代码）",
         "granularity": "code 级",
         "numerator_bad": noshare_codes - noshare_filled, "denominator_total": sd_codes,
         "real_rate": round(1 - (noshare_codes - noshare_filled) / sd_codes, 8),
         "note": "登记 %d 只、补到 %d 只；分母取有行情的 %d 只（share_capital 现有 %d 只覆盖）"
                 % (noshare_codes, noshare_filled, sd_codes, sc_codes)},
    ]

    # ---- 检查清单 ----
    detail, passed = [], 0
    for cid, name, sql, expect in CHECKS:
        t0 = time.time()
        v = q1(c, sql)[0]
        if cid == "C06":
            months = q1(c, "SELECT COUNT(DISTINCT substr(trade_date,1,7)) FROM stock_daily")[0]
            mn, mx = q1(c, "SELECT MIN(trade_date),MAX(trade_date) FROM stock_daily")
            expect = (int(mx[:4]) - int(mn[:4])) * 12 + int(mx[5:7]) - int(mn[5:7]) + 1
            v = months
        if cid == "C13":
            v = q1(c, sql)[0]
            expect = q1(c, "SELECT COUNT(*) FROM trade_calendar")[0]
        ok = (v == expect)
        passed += int(ok)
        detail.append({"id": cid, "check": name, "expected": expect, "actual": v,
                       "pass": ok, "elapsed_s": round(time.time() - t0, 2)})
    out["check_pass_rate"] = {"total": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed,
                              "pass_rate": round(passed / len(CHECKS), 6), "detail": detail}

    out["open_items"] = {
        "quality_ledger_unresolved_rows": ql_unres,
        "quality_ledger_unresolved_distinct": ql_pairs,
        "dirty_data_ledger_rows": dl_total,
        "dirty_fact_resolved_but_not_written_back": nodata_filled,
        "total_open": ql_unres + dl_total,
        "note": "dirty 中 %d 只 NO_DATA 已有行情属「事实已闭环、台账未回写」，回写需另立单（本单禁改历史行）" % nodata_filled,
    }
    out["by_family"] = {
        "stock_daily": {"quality_ledger_rows": ql_total, "dirty_codes": nodata_codes},
        "share_capital": {"dirty_codes": noshare_codes},
    }
    c.close()

    save_json(EVID / "data_quality_ledger.json", out)
    print("[t2] real_rate=%s" % [r["real_rate"] for r in out["real_rate"]])
    print("[t2] check_pass_rate=%d/%d" % (passed, len(CHECKS)))
    return out


# ---------------- stage 4 : 写 registry ----------------
REGISTRY_UPDATES = {
    "DATA-036": {
        "cover_start": "2010-04-20",
        "cover_end": "2026-10-29",
        "notes_append": (" | DS-DE-040(2026-11-13) 覆盖起止=实测值：store_sys_margin.db `sys_margin_stock_daily_hist` "
                         "MIN/MAX(trade_date)=2010-04-20~2026-10-29、932,500 行 / 597 个交易日；"
                         "实时侧 `sys_margin_stock_daily` 2026-11-05~2026-11-11（5 日）、`sys_margin_market_daily` 同区间。"
                         "与 DS-DE-036 交付实测一致。")
    },
    "DATA-033": {"notes_append": (" | DS-DE-040(2026-11-13) 覆盖起止保持 NULL：实时快照类，返回当日截面，"
                                  "无历史覆盖区间概念；本轮探测 push2.eastmoney.com 被本地代理拒绝(ProxyError)，"
                                  "源侧可达性待复测（非源失效证据）。")},
    "DATA-034": {"notes_append": (" | DS-DE-040(2026-11-13) 覆盖起止保持 NULL：按日事件流，源侧仅保留滚动窗口——"
                                  "逐日实测 2026-10-23 及更早返回空池(rc=0,data 非空,pool=0)、2026-10-26 起有数据"
                                  "（10-26=55/10-27=41/10-28=72/10-29=39/10-30=47/11-11=85/11-12=37 行）；"
                                  "窗口不定长（截至 as-of 约 14 个交易日），填固定起止会在窗口滚动后变错值，故留 NULL。"
                                  "结论：历史不可回溯=本来就没有，非该有没有。")},
    "DATA-035": {"notes_append": (" | DS-DE-040(2026-11-13) 覆盖起止保持 NULL：筹码分布源 push2his.eastmoney.com "
                                  "本轮 ProxyError 不可达（与 11-12「7 次全败」同因），待网络恢复后复测。")},
    "DATA-037": {"notes_append": (" | DS-DE-040(2026-11-13) 覆盖起止保持 NULL：与 DATA-033 共享同一实时快照 feed，"
                                  "同属截面类、无历史区间；探测结果见 DATA-033 行。")},
    "DATA-038": {"notes_append": (" | DS-DE-040(2026-11-13) 覆盖起止保持 NULL：截面类（股东户数最新两期 + 基金持股按股票"
                                  "逐只返回），无统一历史区间。实测 as-of 2026-11-13：`stock_zh_a_gdhs` 5,580 行，"
                                  "股东户数统计截止日-本次跨 2013-06-30~2026-11-11（97 个取值；2026Q3=4,224 / 2026Q4=1,209 "
                                  "为主体）；`stock_fund_stock_holder` 单票 000001 样本 993 行、截止日期 "
                                  "2026-06-30~2026-09-30（样本，不外推全市场）。")},
}


def stage_main():
    assert (EVID / "replica_verify_de040.json").exists(), "必须先通过 replica 阶段"
    before = json.loads((EVID / "snapshot_de040.json").read_text(encoding="utf-8"))["registry"]
    con = sqlite3.connect(str(DB).replace("\\", "/"))
    con.execute("PRAGMA busy_timeout = 30000;")
    touched = []
    for fam, upd in REGISTRY_UPDATES.items():
        if fam == "DATA-036":
            cur = con.execute("UPDATE data_source_registry SET cover_start=?,cover_end=?,notes=notes||? WHERE name=?",
                              (upd["cover_start"], upd["cover_end"], upd["notes_append"], fam))
        else:
            cur = con.execute("UPDATE data_source_registry SET notes=notes||? WHERE name=?", (upd["notes_append"], fam))
        assert cur.rowcount == 1, "%s 影响行数=%d" % (fam, cur.rowcount)
        touched.append(fam)
    con.commit()
    con.close()

    c = ro(DB)
    after = {}
    for r in c.execute("SELECT name,kind,cover_start,cover_end,frequency,quality_status,notes FROM data_source_registry ORDER BY name"):
        after[r[0]] = {"kind": r[1], "cover_start": r[2], "cover_end": r[3], "frequency": r[4],
                       "quality_status": r[5], "notes": r[6]}
    c.close()
    diff = {k: {"before": {kk: before[k][kk] for kk in ("cover_start", "cover_end")},
                "after": {kk: after[k][kk] for kk in ("cover_start", "cover_end")},
                "notes_appended": after[k]["notes"][len(before[k]["notes"]):]}
            for k in touched}
    save_json(EVID / "registry_diff_de040.json", {"as_of": NOW(), "touched": touched, "diff": diff,
                                                  "rows_before": len(before), "rows_after": len(after)})
    print("[main] 写入 %d 行 notes、%d 行覆盖起止：DATA-036 → %s~%s"
          % (len(touched), 1, REGISTRY_UPDATES["DATA-036"]["cover_start"], REGISTRY_UPDATES["DATA-036"]["cover_end"]))


# ---------------- stage 5 : 新指纹锚点 ----------------
def stage_anchor():
    t0 = time.time()
    fp = fingerprint(DB)
    save_json(ANCHOR, {"as_of": NOW(), "db": str(DB), "size": DB.stat().st_size,
                       "md5": md5_file(DB), "tables": fp,
                       "note": "DS-DE-040 后锚点（仅 data_source_registry 6 行 notes / 1 行 cover 变更）",
                       "elapsed_s": round(time.time() - t0, 1)})
    save_json(EVID / "fingerprint_after_de040.json", json.loads(ANCHOR.read_text(encoding="utf-8")))
    print("[anchor] db_md5=%s 表数=%d 用时 %.1fs" % (md5_file(DB), len(fp), time.time() - t0))


# ---------------- stage 6 : selfcheck ----------------
def stage_selfcheck(t2):
    c = ro(DB)
    reg = c.execute("SELECT COUNT(*) FROM data_source_registry").fetchone()[0]
    cand = c.execute("SELECT COUNT(*) FROM data_source_registry WHERE kind='candidate'").fetchone()[0]
    filled = c.execute("SELECT COUNT(*) FROM data_source_registry WHERE kind='candidate' "
                       "AND cover_start IS NOT NULL AND cover_end IS NOT NULL").fetchone()[0]
    ql = c.execute("SELECT COUNT(*) FROM quality_ledger").fetchone()[0]
    dl = c.execute("SELECT COUNT(*) FROM dirty_data_ledger").fetchone()[0]
    only_036 = c.execute(
        "SELECT COUNT(*) FROM data_source_registry WHERE kind='candidate' AND cover_start IS NOT NULL "
        "AND name<>'DATA-036'").fetchone()[0] == 0
    c.close()
    sc = {"as_of": NOW(),
          "S1_registry_rows_16": reg == 16,
          "S2_candidate_rows_6": cand == 6,
          "S3_candidate_filled_1": filled == 1,
          "S4_quality_ledger_untouched_580": ql == 580,
          "S5_dirty_ledger_untouched_477": dl == 477,
          "S6_real_rate_defined": all("real_rate" in r and r["denominator_total"] > 0 for r in t2["real_rate"]),
          "S7_check_pass_rate_defined": t2["check_pass_rate"]["total"] == len(CHECKS),
          "S8_json_written": (EVID / "data_quality_ledger.json").exists(),
          "S9_only_data036_has_cover": only_036,
          "counts": {"registry": reg, "candidate": cand, "filled": filled, "ql": ql, "dl": dl}}
    sc["all_pass"] = all(v for k, v in sc.items() if k.startswith("S"))
    save_json(EVID / "selfcheck.json", sc)
    print("[selfcheck] all_pass=%s" % sc["all_pass"])
    return sc


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    if stage == "--stage":
        stage = sys.argv[2]
    if stage in ("all", "snapshot"):
        stage_snapshot()
    if stage in ("all", "t2"):
        t2 = stage_t2()
        if stage == "t2":
            return
    if stage in ("all", "backup"):
        stage_backup()
    if stage in ("all", "replica"):
        stage_replica()
    if stage in ("all", "main"):
        stage_main()
    if stage in ("all", "anchor"):
        stage_anchor()
    if stage in ("all", "selfcheck"):
        t2 = json.loads((EVID / "data_quality_ledger.json").read_text(encoding="utf-8"))
        stage_selfcheck(t2)


if __name__ == "__main__":
    main()
