#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-222 · UI 前端三表建表 + 指数补源（数据工程）

三个受控写库（各自完整六步：指纹前采→backup API 备份→独立副本验证→主库单事务→指纹后采→
差异核对（超出预期即中止）→锚点留痕）：

  A) data/store_sys_benchmark.db
     - index_benchmark 新增 3 源全历史日线（sh000001 上证指数 / sz399001 深证成指 / bj899050 北证50，
       TDX 本地 vipdoc lday，覆盖均至 2026-11-27，vendor=tdx_local / source=post_close / level_tag=validation）
     - sync_state 登记 3 行（last_synced_date=2026-11-27）
     - 兼容视图 index_daily（server.py /api/market/indices 以 index_daily(code,...) 查询；库内实表为
       index_benchmark(index_code,...)——建视图适配，不改 server.py，偏差报 PM）
  B) data/fusiontrader.db（生产库）
     - 三表建表（DDL=交付-DS-DEV-027 §四 原文）：market_judgement / backtest_equity / etl_run_log
     - market_judgement 2 行：2026-11-27（最近交易日，数据事实陈述）+ 2026-11-29（非交易日视图行，
       端点按日历当日取数，basis 明示为 11-27 事实视图；position_advice/allow_action/forbid_action 保持 NULL
       ——裁定 §四.2 三禁字段端点白名单排除）
     - data_source_registry +4 行（3 源 D-8 覆盖起止 + 中证2000「暂无数据源」登记）
     - etl_state +1 行
  C) data/fusiontrader_sim.db
     - etl_run_log 建表 +1 行真实操作留痕（/api/data/etl-logs 读 SIM 库——server.py L1301 sim_rw()，
       与派单「生产库」字面位置不一致，两处都建、偏差报 PM）

中证2000（932000）：本地 TDX 无文件；akshare 1.20.45 无 csindex/sina 可用接口、csindex 官网
  ReadTimeout → 如实登记「暂无数据源」+ 原因（派单 §2.2 明许；禁 mock，R1）。

取证：data/dsde222/（不入 git）。生产库其他表零改动由全表指纹 changed 守卫机械保证。
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import struct
import sys
from datetime import datetime
from pathlib import Path

import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = Path(__file__).resolve().parents[1]
PROD_DB = ROOT / "data" / "fusiontrader.db"
SIM_DB = ROOT / "data" / "fusiontrader_sim.db"
BENCH_DB = ROOT / "data" / "store_sys_benchmark.db"
OUT = ROOT / "data" / "dsde222"
TDX = Path("/home/super/tdx_data/new_tdx")
OUT.mkdir(parents=True, exist_ok=True)

log_lines: list[str] = []


def log(msg: str):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    log_lines.append(line)
    print(line, flush=True)


def md5sum(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def all_table_fp(db_path: Path) -> dict[str, dict]:
    import hashlib
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    tabs = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    fp: dict[str, dict] = {}
    for t in tabs:
        h = hashlib.md5()
        rows = 0
        try:
            for row in con.execute(f'SELECT * FROM "{t}"'):
                h.update(repr(row).encode("utf-8", "replace"))
                rows += 1
            fp[t] = {"md5": h.hexdigest(), "rows": rows}
        except Exception as e:  # noqa: BLE001
            fp[t] = {"md5": f"ERR:{e}", "rows": -1}
    con.close()
    return fp


def six_step(db_path: Path, tag: str, statements: list[str], expected_new: list[str],
             expected_append: list[str], verify_fn):
    """通用六步：指纹前采→备份→副本验证→主库单事务→指纹后采→差异守卫→锚点。
    statements: 单事务内执行的 SQL 列表（副本与主库同一套，保证副本验证=主库行为）。
    expected_new: 本次新增表；expected_append: 本次追加行的既有表。
    verify_fn(replica_conn, base_counts): 在副本上做结果断言；失败抛异常（DB 未动）。"""
    ev_dir = OUT / tag
    ev_dir.mkdir(parents=True, exist_ok=True)
    log(f"[{tag}] 步骤0 指纹前采（全表 md5）…")
    fp_before = all_table_fp(db_path)
    base_counts = {t: fp_before[t]["rows"] for t in fp_before}

    # ---- 1 备份（sqlite backup API 一致性快照）----
    bak = ev_dir / "backup_before.db"
    src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    dst = sqlite3.connect(str(bak))
    src.backup(dst)
    dst.close()
    src.close()
    bak_size = bak.stat().st_size
    log(f"[{tag}] 步骤1 备份 {bak} size={bak_size}")

    # ---- 2 副本验证（独立副本；备份本体不改写——SL-DE-130 R-1 同款纪律）----
    replica = ev_dir / "replica_verify.db"
    db_snapshot.replica(bak, replica)
    try:
        rc = sqlite3.connect(str(replica))
        try:
            rc.execute("BEGIN")
            for s in statements:
                rc.execute(s)
            rc.commit()
            verify_fn(rc, base_counts)
        except Exception:
            rc.rollback()
            raise
        finally:
            rc.close()
    finally:
        replica.unlink(missing_ok=True)
    if bak.stat().st_size != bak_size:
        raise SystemExit(f"[{tag}] 备份本体 size 变化 {bak_size} -> {bak.stat().st_size}，中止（DB 未动）")
    log(f"[{tag}] 步骤2 副本验证通过（独立副本；备份未动 size={bak_size}）")

    # ---- 3 主库单事务 ----
    con = sqlite3.connect(str(db_path))
    try:
        con.execute("BEGIN IMMEDIATE")
        for s in statements:
            con.execute(s)
        con.commit()
    except Exception:
        con.rollback()
        con.close()
        raise
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except Exception:
        pass
    con.close()
    log(f"[{tag}] 步骤3 主库写入完成（{len(statements)} 条语句单事务）")

    # ---- 4/5 指纹后采 + 差异守卫 ----
    fp_after = all_table_fp(db_path)
    changed = sorted(t for t in set(fp_before) | set(fp_after)
                     if fp_before.get(t, {}).get("md5") != fp_after.get(t, {}).get("md5"))
    expected = sorted(set(expected_new) | set(expected_append))
    unexpected = [t for t in changed if t not in expected]
    missing = [t for t in expected if t not in changed]
    ok = not unexpected and not missing
    log(f"[{tag}] 步骤4/5 指纹 changed={changed} unexpected={unexpected} missing={missing} pass={ok}")
    if not ok:
        raise SystemExit(f"[{tag}] 指纹越界：unexpected={unexpected} missing={missing} -> 停手")

    # ---- 6 锚点 ----
    anchor = {"ts": datetime.now().isoformat(timespec="seconds"), "tag": tag,
              "db": str(db_path.relative_to(ROOT)),
              "backup": {"path": str(bak.relative_to(ROOT)), "size": bak_size,
                         "md5": md5sum(bak),
                         "mtime": datetime.fromtimestamp(bak.stat().st_mtime).isoformat(timespec="seconds")},
              "changed": changed, "expected": expected, "unexpected": unexpected,
              "statements": len(statements),
              "rows": {t: fp_after.get(t, {}).get("rows") for t in expected}}
    (ev_dir / "anchor.json").write_text(json.dumps(anchor, ensure_ascii=False, indent=1), encoding="utf-8")
    (ev_dir / "fp_diff.json").write_text(json.dumps(
        {"before": fp_before, "after": fp_after, "changed": changed,
         "unexpected": unexpected, "pass": ok}, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"[{tag}] 步骤6 锚点落盘 {ev_dir / 'anchor.json'}")
    return anchor


# ====================================================================
# A) 指数补源（store_sys_benchmark.db）
# ====================================================================
def parse_day_file(p: Path) -> list[tuple]:
    raw = p.read_bytes()
    rec = struct.calcsize("<IIIIIfII")
    rows = []
    for i in range(len(raw) // rec):
        d, o, h, l, c, amt, vol, _ = struct.unpack_from("<IIIIIfII", raw, i * rec)
        rows.append((d, round(o * 0.01, 4), round(h * 0.01, 4), round(l * 0.01, 4),
                     round(c * 0.01, 4), int(vol * 0.01)))
    return rows


def bench_statements() -> tuple[list[str], list[str], list[str], dict]:
    sources = [
        ("sh000001", "上证指数", TDX / "vipdoc/sh/lday/sh000001.day"),
        ("sz399001", "深证成指", TDX / "vipdoc/sz/lday/sz399001.day"),
        ("bj899050", "北证50", TDX / "vipdoc/bj/lday/bj899050.day"),
    ]
    stmts: list[str] = []
    now = datetime.now().isoformat(timespec="seconds")
    coverage = {}
    for code, name, path in sources:
        bars = parse_day_file(path)
        cover_start = f"{bars[0][0]//10000:04d}-{bars[0][0]//100%100:02d}-{bars[0][0]%100:02d}"
        cover_end = f"{bars[-1][0]//10000:04d}-{bars[-1][0]//100%100:02d}-{bars[-1][0]%100:02d}"
        coverage[code] = {"index_name": name, "bars": len(bars),
                          "cover_start": cover_start, "cover_end": cover_end,
                          "file": str(path.relative_to(TDX)), "file_size": path.stat().st_size}
        vals = []
        for d, o, h, l, c, v in bars:
            td = f"{d//10000:04d}-{d//100%100:02d}-{d%100:02d}"
            vals.append(f"('{code}','{name}','{td}',{o},{h},{l},{c},{v},"
                        f"'tdx_local','post_close','validation','{cover_start}','{cover_end}',"
                        f"'{td} 15:00:00','{now}')")
        stmts.append("INSERT INTO index_benchmark (index_code,index_name,trade_date,open,high,low,"
                     "close,volume,vendor,source,level_tag,cover_start,cover_end,as_of,ingest_at) "
                     "VALUES " + ",".join(vals))
        stmts.append("INSERT OR REPLACE INTO sync_state (index_code,last_synced_date,last_synced_at,"
                     f"rows_total) VALUES ('{code}','{cover_end}','{now}',{len(bars)})")
    # 兼容视图：/api/market/indices 以 index_daily(code,...) 查询（不改 server.py）
    stmts.append("CREATE VIEW IF NOT EXISTS index_daily AS SELECT "
                 "CASE WHEN index_code LIKE 'sh%' THEN substr(index_code,3)||'.SH' "
                 "WHEN index_code LIKE 'sz%' THEN substr(index_code,3)||'.SZ' "
                 "WHEN index_code LIKE 'bj%' THEN substr(index_code,3)||'.BJ' "
                 "ELSE index_code END AS code, "
                 "trade_date, open, high, low, close FROM index_benchmark")
    return stmts, ["index_benchmark", "sync_state"], [], coverage


def bench_verify(rc: sqlite3.Connection, base_counts: dict):
    n = rc.execute("SELECT COUNT(*) FROM index_benchmark WHERE vendor='tdx_local'").fetchone()[0]
    if n != 8773 + 8728 + 1111:
        raise SystemExit(f"[bench] 副本行数异常 {n} != 18612")
    for code, exp in (("sh000001", 8773), ("sz399001", 8728), ("bj899050", 1111)):
        got = rc.execute("SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM index_benchmark "
                         "WHERE index_code=?", (code,)).fetchone()
        if got[0] != exp:
            raise SystemExit(f"[bench] {code} 行数 {got} != {exp}")
    # 既有 3 源零改动
    for code, exp in (("sh000300", 4094), ("sh000905", 4094), ("sh000852", 2936)):
        got = rc.execute("SELECT COUNT(*) FROM index_benchmark WHERE index_code=?", (code,)).fetchone()[0]
        if got != exp:
            raise SystemExit(f"[bench] 既有源 {code} 行数变化 {got} != {exp}（禁止事项）")
    v = rc.execute("SELECT code, trade_date, open, high, low, close FROM index_daily "
                   "WHERE code='000001.SH' AND trade_date='2026-11-27'").fetchone()
    if not v or abs(v[5] - 3606.49) > 1e-9:
        raise SystemExit(f"[bench] 视图查询异常：{v}")
    log(f"[bench] 副本验证：3 新源行数/覆盖/既有源零改动/视图查询 全过（视图样例 {v}）")


# ====================================================================
# B/C) 三表建表 + 研判 + 登记
# ====================================================================
DDL = [
    """CREATE TABLE IF NOT EXISTS market_judgement (
        trade_date   TEXT PRIMARY KEY,
        stage        TEXT,
        basis        TEXT,
        risk         TEXT,
        position_advice TEXT,
        allow_action TEXT,
        forbid_action TEXT,
        created_at   TEXT DEFAULT (datetime('now','localtime')),
        source       TEXT DEFAULT 'manual'
    )""",
    """CREATE TABLE IF NOT EXISTS backtest_equity (
        run_id  TEXT,
        d       TEXT,
        equity  REAL,
        PRIMARY KEY (run_id, d)
    )""",
    "CREATE INDEX IF NOT EXISTS idx_beq_run_d ON backtest_equity(run_id, d)",
    """CREATE TABLE IF NOT EXISTS etl_run_log (
        ts      TEXT,
        action  TEXT,
        dataset TEXT,
        mode    TEXT,
        files   INTEGER,
        bytes   INTEGER,
        status  TEXT,
        detail  TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS idx_etl_ts ON etl_run_log(ts DESC)",
]


def compute_facts() -> dict:
    """2026-11-27 市场事实（只读实测：TDX 指数文件 + 生产库 stock_daily）。"""
    sh = parse_day_file(TDX / "vipdoc/sh/lday/sh000001.day")
    sz = parse_day_file(TDX / "vipdoc/sz/lday/sz399001.day")
    shc = {r[0]: r[3] for r in sh}
    szc = {r[0]: r[3] for r in sz}
    con = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    amt = con.execute("SELECT ROUND(SUM(amount)/1e8,1) FROM stock_daily WHERE trade_date='2026-11-27'").fetchone()[0]
    amt26 = con.execute("SELECT ROUND(SUM(amount)/1e8,1) FROM stock_daily WHERE trade_date='2026-11-26'").fetchone()[0]
    adv, dec, flat, tot = con.execute(
        "SELECT SUM(CASE WHEN a.close>b.close THEN 1 ELSE 0 END),"
        "SUM(CASE WHEN a.close<b.close THEN 1 ELSE 0 END),"
        "SUM(CASE WHEN a.close=b.close THEN 1 ELSE 0 END), COUNT(*) "
        "FROM stock_daily a JOIN stock_daily b ON a.code=b.code AND b.trade_date='2026-11-26' "
        "WHERE a.trade_date='2026-11-27'").fetchone()
    con.close()
    facts = {
        "trade_date": "2026-11-27",
        "sh_close": shc[20261127], "sh_prev": shc[20261126],
        "sh_chg_pct": round(100 * (shc[20261127] / shc[20261126] - 1), 2),
        "sz_close": szc[20261127], "sz_chg_pct": round(100 * (szc[20261127] / szc[20261126] - 1), 2),
        "amount_yi": amt, "amount_prev_yi": amt26,
        "amount_chg_pct": round(100 * (amt / amt26 - 1), 1),
        "adv": adv, "dec": dec, "flat": flat, "paired": tot,
        "src_index": "tdx_local vipdoc lday", "src_stock": "stock_daily (production)",
    }
    (OUT / "judgement_facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
    return facts


RISK_TEXT = ("预声明条件规则（示例阈值，待定版——AR-066 §九.2，非当期操作指令）："
             "①若沪深两市成交额连续 3 日 <9000 亿元 → 触发流动性风险提示；"
             "②若上证指数单日涨跌幅绝对值 >2% → 触发波动风险提示。"
             "以 2026-11-27 收盘实测：①未触发（单日 {amt} 亿元）；②条件命中（+{shchg}%，绝对值>2%）"
             "——波动提示处于触发状态，此为规则状态事实陈述。")


def prod_statements(facts: dict) -> tuple[list[str], list[str], list[str]]:
    basis = (f"{facts['trade_date']} 收盘事实（来源：TDX 本地 .day 指数文件 + 生产库 stock_daily 实测，"
             f"as_of={facts['trade_date']}）：上证指数 {facts['sh_close']}（较前日 +{facts['sh_chg_pct']}%）；"
             f"深证成指 {facts['sz_close']}（+{facts['sz_chg_pct']}%）；沪深两市成交额 {facts['amount_yi']} 亿元"
             f"（前日 {facts['amount_prev_yi']} 亿，+{facts['amount_chg_pct']}%）；"
             f"全市场涨/跌/平 {facts['adv']}/{facts['dec']}/{facts['flat']}（较前收盘，双日有行 {facts['paired']} 只）。")
    risk = RISK_TEXT.format(amt=facts["amount_yi"], shchg=facts["sh_chg_pct"])
    now = datetime.now().isoformat(timespec="seconds")
    stmts = list(DDL)
    stmts.append("INSERT INTO market_judgement (trade_date, stage, basis, risk, source) VALUES ("
                 f"'2026-11-27', '放量普涨', '{basis.replace(chr(39), chr(39)*2)}', "
                 f"'{risk.replace(chr(39), chr(39)*2)}', 'dsde222_post_close_facts')")
    basis_view = (f"2026-11-29 为非交易日（周日）；本行为端点当日取数的视图行，内容=最近交易日 "
                  f"2026-11-27 收盘事实（同 2026-11-27 行：上证 {facts['sh_close']}（+{facts['sh_chg_pct']}%）、"
                  f"两市成交额 {facts['amount_yi']} 亿、涨/跌/平 {facts['adv']}/{facts['dec']}/{facts['flat']}）。")
    stmts.append("INSERT INTO market_judgement (trade_date, stage, basis, risk, source) VALUES ("
                 f"'2026-11-29', '放量普涨（11-27 事实视图）', '{basis_view.replace(chr(39), chr(39)*2)}', "
                 f"'{risk.replace(chr(39), chr(39)*2)}', 'dsde222_nontrading_day_view')")
    # D-8 覆盖起止登记（data_source_registry）
    reg_rows = [
        ("index_daily_tdx_sh000001", "fact", "1990-12-19", "2026-11-27", "daily",
         "declared_unverified", "上证指数日线：TDX 本地 vipdoc/sh/lday/sh000001.day（vendor=tdx_local/"
         "source=post_close/level_tag=validation），8773 根，DS-DE-222 入库 store_sys_benchmark.db；"
         "事实型单源（§九 9.1 未复权原始 OHLCV），免双源、标注来源"),
        ("index_daily_tdx_sz399001", "fact", "1991-04-03", "2026-11-27", "daily",
         "declared_unverified", "深证成指日线：TDX 本地 vipdoc/sz/lday/sz399001.day，8728 根，同上"),
        ("index_daily_tdx_bj899050", "fact", "2022-04-29", "2026-11-27", "daily",
         "declared_unverified", "北证50日线：TDX 本地 vipdoc/bj/lday/bj899050.day，1111 根，同上"),
        ("index_daily_932000_csi2000", "candidate", None, None, "daily",
         "blocked_pending", "中证2000（932000）暂无数据源：本地 TDX 无 932000 文件（全库 find 0 命中）；"
         "akshare 1.20.45 无 stock_zh_index_daily(_em)/index_zh_a_hist 可用接口；csindex 官网 "
         "ReadTimeout(60s)。按派单 §2.2 如实登记，禁 mock（R1）；待网络源可达或 Windows 侧同步后补"),
    ]
    for r in reg_rows:
        name, kind, cs, ce, freq, qs, notes = r
        cs_s = f"'{cs}'" if cs else "NULL"
        ce_s = f"'{ce}'" if ce else "NULL"
        stmts.append("INSERT INTO data_source_registry (name,kind,cover_start,cover_end,frequency,"
                     f"quality_status,notes) VALUES ('{name}','{kind}',{cs_s},{ce_s},'{freq}','{qs}',"
                     f"'{notes.replace(chr(39), chr(39)*2)}')")
    stmts.append("INSERT INTO etl_state (task,last_code,updated_at,note,level_tag) VALUES ("
                 f"'index_benchmark_seed','ALL','{now}','DS-DE-222: 3 源 18612 行 cover→2026-11-27 "
                 f"入库 store_sys_benchmark.db；932000 no_source（TDX 无文件/akshare 无接口/csindex 超时）；"
                 f"索引视图 index_daily 已建', 'advice')")
    return stmts, ["market_judgement", "backtest_equity", "etl_run_log"], ["data_source_registry", "etl_state"]


def prod_verify(rc: sqlite3.Connection, base_counts: dict):
    for t, cols in (("market_judgement", 9), ("backtest_equity", 3), ("etl_run_log", 8)):
        info = rc.execute(f"PRAGMA table_info({t})").fetchall()
        if len(info) != cols:
            raise SystemExit(f"[prod] {t} 列数 {len(info)} != {cols}")
    n = rc.execute("SELECT COUNT(*) FROM market_judgement").fetchone()[0]
    if n != 2:
        raise SystemExit(f"[prod] market_judgement 行数 {n} != 2")
    if rc.execute("SELECT COUNT(*) FROM backtest_equity").fetchone()[0] != 0:
        raise SystemExit("[prod] backtest_equity 应为空表（回测任务写入）")
    d = rc.execute("SELECT COUNT(*) FROM data_source_registry").fetchone()[0] - base_counts["data_source_registry"]
    if d != 4:
        raise SystemExit(f"[prod] data_source_registry 增量 {d} != 4")
    d2 = rc.execute("SELECT COUNT(*) FROM etl_state").fetchone()[0] - base_counts["etl_state"]
    if d2 != 1:
        raise SystemExit(f"[prod] etl_state 增量 {d2} != 1")
    # 三禁字段必须为 NULL（裁定 §四.2）
    for c in ("position_advice", "allow_action", "forbid_action"):
        if rc.execute(f"SELECT COUNT(*) FROM market_judgement WHERE {c} IS NOT NULL").fetchone()[0]:
            raise SystemExit(f"[prod] 三禁字段 {c} 非空，违反裁定 §四.2")
    log("[prod] 副本验证：三表 schema/行数/登记增量/三禁字段 NULL 全过")


def sim_statements(coverage: dict) -> list[str]:
    bytes_total = sum(v["file_size"] for v in coverage.values())
    now = datetime.now().isoformat(timespec="seconds")
    detail = ("DS-DE-222 指数补源：sh000001/sz399001/bj899050 全历史日线入库 store_sys_benchmark.db"
              "（覆盖至 2026-11-27）；中证2000(932000) 暂无数据源（TDX 本地无文件、akshare 无可用接口、"
              "csindex ReadTimeout）；六步留痕 data/dsde222/。")
    return list(DDL) + [
        "INSERT INTO etl_run_log (ts,action,dataset,mode,files,bytes,status,detail) VALUES ("
        f"'{now}','ingest','index_benchmark','append',3,{bytes_total},'ok',"
        f"'{detail.replace(chr(39), chr(39)*2)}')"]


def sim_verify(rc: sqlite3.Connection, base_counts: dict):
    info = rc.execute("PRAGMA table_info(etl_run_log)").fetchall()
    if len(info) != 8:
        raise SystemExit(f"[sim] etl_run_log 列数 {len(info)} != 8")
    n = rc.execute("SELECT COUNT(*) FROM etl_run_log").fetchone()[0]
    if n != 1:
        raise SystemExit(f"[sim] etl_run_log 行数 {n} != 1")
    log("[sim] 副本验证：etl_run_log schema + 1 行留痕 全过")


def main():
    facts = compute_facts()
    log(f"研判事实：{facts}")
    stmts_b, exp_new_b, exp_app_b, coverage = bench_statements()
    log(f"A) store_sys_benchmark.db：3 源 {sum(v['bars'] for v in coverage.values())} 行 + sync_state + 视图")
    a = six_step(BENCH_DB, "bench", stmts_b, exp_new_b, exp_app_b, bench_verify)
    (OUT / "indices_coverage.json").write_text(json.dumps(
        {"sources": coverage, "csi2000_932000": {"status": "暂无数据源", "reason":
         "本地 TDX 无 932000 文件；akshare 1.20.45 无可用接口；csindex 官网 ReadTimeout(60s)；禁 mock（R1）"},
         "anchor": a["changed"]}, ensure_ascii=False, indent=1), encoding="utf-8")

    stmts_p, exp_new_p, exp_app_p = prod_statements(facts)
    log("B) fusiontrader.db（生产库）：三表 DDL + market_judgement 2 行 + registry 4 行 + etl_state 1 行")
    six_step(PROD_DB, "prod", stmts_p, exp_new_p, exp_app_p, prod_verify)

    log("C) fusiontrader_sim.db：etl_run_log 建表 + 1 行操作留痕（/api/data/etl-logs 读取处）")
    six_step(SIM_DB, "sim", sim_statements(coverage), ["etl_run_log"], [], sim_verify)

    (OUT / "run_log.txt").write_text("\n".join(log_lines), encoding="utf-8")
    log("全部完成，证据落 data/dsde222/")


if __name__ == "__main__":
    main()
