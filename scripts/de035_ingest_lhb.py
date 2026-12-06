"""DS-DE-035 · 龙虎榜建表灌库批次（主表灌数 + 席位三表建表零行）。

阶段（每阶段独立执行、幂等可重跑）:
  python scripts/de035_ingest_lhb.py snapshot   # 读 parquet → 三项转换 → A股子集/剔除留痕落 data/de035/
  python scripts/de035_ingest_lhb.py backup     # 生产库文件备份 → data/backup_de035/ + 前指纹
  python scripts/de035_ingest_lhb.py replica    # 备份副本上 4表DDL+灌数+全校验（不碰主库）
  python scripts/de035_ingest_lhb.py main       # 主库写入（副本验证通过后才允许）+ 后指纹 + diff
  python scripts/de035_ingest_lhb.py anchor     # 新锚点 fingerprint_after_de035.json

红线:
  - DDL 照抄 AR-024/AR-025, 不自创列、不 ALTER。
  - 席位三表只建表零行, 不灌任何数据。
  - 非 A 股域剔除逐前缀留痕, 禁静默跳过。
  - source_tag=single_source_vendor_crosscheck; 禁写「双源交叉验证通过」。
"""
import hashlib
import json
import os
import re

import db_snapshot  # DS-DE-277：写库前快照统一助手
import shutil
import sqlite3
import sys
from datetime import datetime, timezone, timedelta

import pandas as pd

ROOT = r"D:/文档/WorkBuddy/FusionTrader"
DB = os.path.join(ROOT, "data", "fusiontrader.db")
PARQUET = os.path.join(ROOT, "data", "de030", "lhb_safe_subset.parquet")
EVID = os.path.join(ROOT, "data", "de035")
BACKUP_DIR = os.path.join(ROOT, "data", "backup_de035")
REPLICA = os.path.join(BACKUP_DIR, "replica_verify_de035.db")
CST = timezone(timedelta(hours=8))
NOW = lambda: datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S %z")

TOTAL_SRC = 270736          # parquet 实测行数（PM 实测同值）
EXPECTED_A = None           # 入库行数 = 270736 − 实测剔除, 快照后确定, 禁止写死

# ---------- 转换口径 ----------
CN2EN = {
    "代码": "code", "名称": "name", "上榜日": "trade_date", "上榜原因": "reason",
    "收盘价": "close", "涨跌幅": "pct_chg",
    "龙虎榜净买额": "net_buy_amt", "龙虎榜买入额": "buy_amt", "龙虎榜卖出额": "sell_amt",
    "龙虎榜成交额": "lhb_amt", "市场总成交额": "market_amt",
    "净买额占总成交比": "net_buy_ratio", "成交额占总成交比": "lhb_amt_ratio",
    "换手率": "turnover_rate", "流通市值": "float_mktcap",
    "as_of": "as_of", "source_tag": "source_tag",
}
DROP_COLS = ["解读", "as_of_ok"]          # AR-024 §3.1 裁定不入表
A_SHARE_PREFIX = ("60", "68", "00", "30")
REAL_COLS = ["close", "pct_chg", "net_buy_amt", "buy_amt", "sell_amt", "lhb_amt",
             "market_amt", "net_buy_ratio", "lhb_amt_ratio", "turnover_rate", "float_mktcap"]

# ---------- DDL: 照抄 交付-DS-AR-024 §四 ----------
DDL_DETAIL = """
CREATE TABLE IF NOT EXISTS stock_lhb_detail (
    code            TEXT NOT NULL,
    trade_date      TEXT NOT NULL,
    reason          TEXT NOT NULL,
    name            TEXT NOT NULL,
    close           REAL,
    pct_chg         REAL,
    net_buy_amt     REAL,
    buy_amt         REAL,
    sell_amt        REAL,
    lhb_amt         REAL,
    market_amt      REAL,
    net_buy_ratio   REAL,
    lhb_amt_ratio   REAL,
    turnover_rate   REAL,
    float_mktcap    REAL,
    as_of           TEXT NOT NULL,
    source_tag      TEXT NOT NULL DEFAULT 'single_source_vendor_crosscheck',
    vendor          TEXT NOT NULL DEFAULT 'eastmoney',
    source          TEXT NOT NULL DEFAULT 'post_close',
    PRIMARY KEY (code, trade_date, reason),
    CHECK (as_of > trade_date),
    CHECK (trade_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (as_of      GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (code GLOB 'sh.6[0-9][0-9][0-9][0-9][0-9]'
        OR code GLOB 'sz.[03][0-9][0-9][0-9][0-9][0-9]')
);
"""
DDL_DETAIL_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_lhb_date ON stock_lhb_detail (trade_date);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_date_netbuy ON stock_lhb_detail (trade_date, net_buy_amt DESC);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_as_of ON stock_lhb_detail (as_of);",
]

# ---------- DDL: 照抄 交付-DS-AR-025 §四 ----------
DDL_SEAT = """
CREATE TABLE IF NOT EXISTS stock_lhb_seat (
    code        TEXT    NOT NULL,
    trade_date  TEXT    NOT NULL,
    reason      TEXT    NOT NULL,
    direction   TEXT    NOT NULL,
    rank        INTEGER NOT NULL,
    seat_name   TEXT    NOT NULL,
    seat_type   TEXT    NOT NULL,
    buy_amt     REAL,
    sell_amt    REAL,
    net_amt     REAL    NOT NULL,
    buy_ratio   REAL,
    sell_ratio  REAL,
    vendor_seq  INTEGER,
    as_of       TEXT    NOT NULL,
    source      TEXT    NOT NULL DEFAULT 'post_close',
    source_tag  TEXT    NOT NULL DEFAULT 'single_source_official',
    PRIMARY KEY (code, trade_date, reason, direction, rank),
    CHECK (direction IN ('buy','sell')),
    CHECK (rank BETWEEN 1 AND 5),
    CHECK (as_of > trade_date),
    CHECK (seat_type IN ('institution','brokerage','other')),
    CHECK ((seat_name =  '机构专用' AND seat_type =  'institution')
        OR (seat_name <> '机构专用' AND seat_type <> 'institution')),
    CHECK (code GLOB 'sh.6[0-9][0-9][0-9][0-9][0-9]'
        OR code GLOB 'sz.[03][0-9][0-9][0-9][0-9][0-9]'),
    CHECK (length(trade_date) = 10
       AND trade_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (length(as_of) = 10
       AND as_of GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (source_tag IN ('single_source_official',
                          'single_source_official_vendor_crosscheck'))
);
"""
DDL_SEAT_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_lhb_seat_date ON stock_lhb_seat(trade_date);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_seat_date_net ON stock_lhb_seat(trade_date, direction, net_amt DESC);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_seat_name ON stock_lhb_seat(seat_name, trade_date);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_seat_type ON stock_lhb_seat(seat_type, trade_date);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_seat_asof ON stock_lhb_seat(as_of);",
]
DDL_ALIAS = """
CREATE TABLE IF NOT EXISTS stock_lhb_seat_alias (
    seat_uid       TEXT NOT NULL,
    alias_name     TEXT NOT NULL,
    canonical_name TEXT NOT NULL,
    valid_from     TEXT NOT NULL,
    valid_to       TEXT,
    alias_type     TEXT NOT NULL,
    evidence       TEXT,
    confidence     TEXT NOT NULL,
    note           TEXT,
    PRIMARY KEY (alias_name, valid_from),
    CHECK (alias_type IN ('identity','normalize','entity_change',
                          'rename','relocate','merger','manual')),
    CHECK (confidence IN ('high','medium','low')),
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (length(valid_from) = 10
       AND valid_from GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (valid_to IS NULL OR (length(valid_to) = 10
       AND valid_to GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]')),
    CHECK (seat_uid <> '' AND canonical_name <> '' AND alias_name <> '')
);
"""
DDL_ALIAS_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_lhb_alias_uid ON stock_lhb_seat_alias(seat_uid);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_alias_canon ON stock_lhb_seat_alias(canonical_name);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_alias_window ON stock_lhb_seat_alias(alias_name, valid_from, valid_to);",
]
DDL_HM = """
CREATE TABLE IF NOT EXISTS stock_lhb_hm_map (
    hm_name    TEXT NOT NULL,
    seat_name  TEXT NOT NULL,
    seat_uid   TEXT,
    hm_tag     TEXT,
    source     TEXT NOT NULL,
    source_ver TEXT,
    valid_from TEXT NOT NULL,
    valid_to   TEXT,
    confidence TEXT NOT NULL,
    as_of      TEXT NOT NULL,
    note       TEXT,
    PRIMARY KEY (hm_name, seat_name, source, valid_from),
    CHECK (source IN ('tushare_hm_list','tushare_hm_detail','ths','manual')),
    CHECK (confidence IN ('high','medium','low')),
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (as_of >= valid_from),
    CHECK (length(valid_from) = 10
       AND valid_from GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (valid_to IS NULL OR (length(valid_to) = 10
       AND valid_to GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]')),
    CHECK (length(as_of) = 10
       AND as_of GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]')
);
"""
DDL_HM_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_lhb_hm_name ON stock_lhb_hm_map(hm_name);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_hm_seat ON stock_lhb_hm_map(seat_name);",
    "CREATE INDEX IF NOT EXISTS idx_lhb_hm_asof ON stock_lhb_hm_map(as_of);",
]

ALL_DDL = [("stock_lhb_detail", DDL_DETAIL, DDL_DETAIL_INDEXES),
           ("stock_lhb_seat", DDL_SEAT, DDL_SEAT_INDEXES),
           ("stock_lhb_seat_alias", DDL_ALIAS, DDL_ALIAS_INDEXES),
           ("stock_lhb_hm_map", DDL_HM, DDL_HM_INDEXES)]
NEW_TABLES = [t for t, _, _ in ALL_DDL]


def md5_file(p, retries=5, delay=2.0):
    import time
    last = None
    for _ in range(retries):
        try:
            h = hashlib.md5()
            with open(p, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 22), b""):
                    h.update(chunk)
            return h.hexdigest()
        except PermissionError as e:
            last = e
            time.sleep(delay)
    raise last


def fingerprint(db_path):
    """流式逐表行数+md5（与 scripts/db_fingerprint.py 口径一致, 大表不 fetchall）。"""
    conn = sqlite3.connect("file:%s?mode=ro" % db_path.replace("\\", "/"), uri=True)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    out = {}
    for t in tables:
        h = hashlib.md5()
        n = 0
        for row in conn.execute('SELECT * FROM "%s"' % t):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
    conn.close()
    return out


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)


def add_prefix(code6):
    """6 位裸码 → 带前缀代码（仅对 A 股域调用, AR-024 §6.3）。"""
    p2 = code6[:2]
    if p2 in ("60", "68"):
        return "sh." + code6
    if p2 in ("00", "30"):
        return "sz." + code6
    raise ValueError("非 A 股域代码进入前缀映射: %s" % code6)


# ---------------- snapshot ----------------
def stage_snapshot():
    os.makedirs(EVID, exist_ok=True)
    df = pd.read_parquet(PARQUET)
    assert len(df) == TOTAL_SRC, "源行数 %d != 派单实测 %d" % (len(df), TOTAL_SRC)
    df["代码"] = df["代码"].astype(str)
    mask_a = df["代码"].str[:2].isin(A_SHARE_PREFIX)
    # 与 DDL CHECK 同构的域正则（双保险: 前缀命中还须全 6 位数字域内）
    a_re = re.compile(r"^(60|68)\d{4}$|^(00|30)\d{4}$")
    mask_a = mask_a & df["代码"].str.match(a_re)
    dropped = df[~mask_a]
    per_prefix = dropped["代码"].str[:2].value_counts().sort_index()
    drop_ledger = {
        "stage": "DS-DE-035 snapshot", "as_of": NOW(),
        "source_parquet": PARQUET, "source_rows": int(len(df)),
        "a_share_rows": int(mask_a.sum()),
        "dropped_rows": int((~mask_a).sum()),
        "additivity_check": "%d + %d == %d -> %s" % (
            mask_a.sum(), (~mask_a).sum(), len(df),
            mask_a.sum() + (~mask_a).sum() == len(df)),
        "dropped_by_prefix": {k: int(v) for k, v in per_prefix.items()},
        "dropped_prefix_note": {
            "92": "北交所(P1-3 不纳入)", "20": "深B股", "90": "沪B股",
            "12": "可转债", "11": "可转债(上界)", "83": "其他非A域"},
        "as_of_ok_filter": "AR-024 §3.1: 入库前强制过滤 as_of_ok=true",
    }
    asof_ok_false = int((~df["as_of_ok"].astype(bool)).sum())
    drop_ledger["as_of_ok_false_excluded"] = asof_ok_false
    save_json(os.path.join(EVID, "lhb_domain_filter_ledger_de035.json"), drop_ledger)

    a = df[mask_a & df["as_of_ok"].astype(bool)].copy()
    n_ingest = len(a)
    a = a.rename(columns=CN2EN)
    a["code"] = a["code"].map(add_prefix)
    a["vendor"] = "eastmoney"
    a["source"] = "post_close"
    cols = ["code", "trade_date", "reason", "name", "close", "pct_chg", "net_buy_amt",
            "buy_amt", "sell_amt", "lhb_amt", "market_amt", "net_buy_ratio",
            "lhb_amt_ratio", "turnover_rate", "float_mktcap", "as_of",
            "source_tag", "vendor", "source"]
    a = a[cols]
    assert list(a.columns) == cols, a.columns.tolist()
    records = []
    for row in a.itertuples(index=False, name=None):
        rec = []
        for i, v in enumerate(row):
            c = cols[i]
            if c in REAL_COLS:
                rec.append(None if pd.isna(v) else float(v))
            else:
                assert not pd.isna(v), "NOT NULL 列 %s 行为空" % c
                rec.append(str(v))
        records.append(tuple(rec))
    save_parquet = os.path.join(EVID, "lhb_a_share_transformed_de035.parquet")
    a.to_parquet(save_parquet, index=False)
    save_json(os.path.join(EVID, "snapshot_de035.json"), {
        "stage": "DS-DE-035 snapshot", "as_of": NOW(),
        "source_rows": TOTAL_SRC, "dropped_non_a": int((~mask_a).sum()),
        "dropped_as_of_ok_false": asof_ok_false,
        "ingest_rows": n_ingest,
        "additivity": "%d - %d - %d = %d" % (TOTAL_SRC, int((~mask_a).sum()),
                                              asof_ok_false, n_ingest),
        "transformed_parquet": save_parquet,
        "future_cols_in_source": [c for c in df.columns if "上榜后" in c],
        "triple_pk_dup": int(df.duplicated(["代码", "上榜日", "上榜原因"]).sum()),
    })
    print("[snapshot] 入库行数 = %d (源 %d − 非A %d − as_of_ok假 %d)" % (
        n_ingest, TOTAL_SRC, int((~mask_a).sum()), asof_ok_false))
    return n_ingest


def load_ingest_rows():
    p = os.path.join(EVID, "lhb_a_share_transformed_de035.parquet")
    a = pd.read_parquet(p)
    cols = ["code", "trade_date", "reason", "name", "close", "pct_chg", "net_buy_amt",
            "buy_amt", "sell_amt", "lhb_amt", "market_amt", "net_buy_ratio",
            "lhb_amt_ratio", "turnover_rate", "float_mktcap", "as_of",
            "source_tag", "vendor", "source"]
    recs = []
    for row in a[cols].itertuples(index=False, name=None):
        rec = []
        for i, v in enumerate(row):
            if cols[i] in REAL_COLS:
                rec.append(None if pd.isna(v) else float(v))
            else:
                rec.append(str(v))
        recs.append(tuple(rec))
    return recs


def build_db(conn, rows):
    cur = conn.cursor()
    cur.execute("PRAGMA busy_timeout = 30000;")
    for _, ddl, indexes in ALL_DDL:
        cur.executescript(ddl)
        for ix in indexes:
            cur.execute(ix)
    sql = ("INSERT INTO stock_lhb_detail (code,trade_date,reason,name,close,pct_chg,"
           "net_buy_amt,buy_amt,sell_amt,lhb_amt,market_amt,net_buy_ratio,lhb_amt_ratio,"
           "turnover_rate,float_mktcap,as_of,source_tag,vendor,source) "
           "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")
    CH = 50000
    for i in range(0, len(rows), CH):
        cur.executemany(sql, rows[i:i + CH])
    conn.commit()


def validate_db(db_path, expect_rows):
    """对目标库跑全部 T4 校验, 返回 dict; 任一 FAIL 即抛错。"""
    conn = sqlite3.connect("file:%s?mode=ro" % db_path.replace("\\", "/"), uri=True)
    v = {"db": db_path, "expect_rows": expect_rows, "checks": {}}
    ok = True
    def chk(name, actual, expect, desc=None):
        nonlocal ok
        passed = (actual == expect)
        v["checks"][name] = {"actual": actual, "expect": expect, "PASS": passed}
        if not passed:
            ok = False
    n = conn.execute("SELECT COUNT(*) FROM stock_lhb_detail").fetchone()[0]
    chk("main_rows", n, expect_rows)
    ncols = len(conn.execute("PRAGMA table_info(stock_lhb_detail)").fetchall())
    chk("main_cols", ncols, 19)
    dup = conn.execute("SELECT COUNT(*) FROM (SELECT 1 FROM stock_lhb_detail "
                       "GROUP BY code,trade_date,reason HAVING COUNT(*)>1)").fetchone()[0]
    chk("pk_dup_groups", dup, 0)
    vio = conn.execute("SELECT COUNT(*) FROM stock_lhb_detail WHERE as_of <= trade_date").fetchone()[0]
    chk("check_asof_gt_trade_violation", vio, 0)
    future = [r[1] for r in conn.execute("PRAGMA table_info(stock_lhb_detail)") if "上榜后" in r[1]]
    chk("future_cols_residual", len(future), 0)
    bad_dom = conn.execute("SELECT COUNT(*) FROM stock_lhb_detail WHERE NOT ("
                           "code GLOB 'sh.6[0-9][0-9][0-9][0-9][0-9]' OR code GLOB 'sz.[03][0-9][0-9][0-9][0-9][0-9]')").fetchone()[0]
    chk("non_a_domain_rows", bad_dom, 0)
    prefixes = {}
    for r in conn.execute("SELECT substr(code,1,2)||'.', COUNT(*) FROM stock_lhb_detail GROUP BY 1"):
        prefixes[r[0]] = r[1]
    v["code_prefix_dist"] = prefixes
    for t in ("stock_lhb_seat", "stock_lhb_seat_alias", "stock_lhb_hm_map"):
        chk(t + "_rows", conn.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0], 0)
        assert conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone(), t + " 表不存在"
    for t, expect_cols in (("stock_lhb_seat", 16), ("stock_lhb_seat_alias", 9), ("stock_lhb_hm_map", 11)):
        chk(t + "_cols", len(conn.execute("PRAGMA table_info(%s)" % t).fetchall()), expect_cols)
    tags = [r[0] for r in conn.execute("SELECT DISTINCT source_tag FROM stock_lhb_detail")]
    chk("source_tag_unique", "|".join(tags), "single_source_vendor_crosscheck")
    nulls = conn.execute("SELECT COUNT(*) FROM stock_lhb_detail WHERE code IS NULL OR "
                         "trade_date IS NULL OR reason IS NULL OR name IS NULL OR as_of IS NULL").fetchone()[0]
    chk("not_null_violation", nulls, 0)
    tabs = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    # 派单口径: 25 物理表(含 sqlite_sequence) + 4 新表 = 29
    chk("table_count", len(tabs), 29)
    conn.close()
    v["all_pass"] = ok
    if not ok:
        save_json(os.path.join(EVID, "validation_FAILED.json"), v)
        raise SystemExit("校验未通过, 详见 data/de035/validation_FAILED.json")
    return v


# ---------------- backup ----------------
def stage_backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    before_fp = fingerprint(DB)
    save_json(os.path.join(EVID, "fingerprint_before_de035.json"),
              {"as_of": NOW(), "db": DB, "size": os.path.getsize(DB),
               "md5": md5_file(DB), "tables": before_fp})
    dst = os.path.join(BACKUP_DIR, "fusiontrader.db")
    if os.path.exists(dst):
        os.remove(dst)
    db_snapshot.snapshot(DB, BACKUP_DIR, "fusiontrader", keep=2, dest=dst)
    m_src, m_dst = md5_file(DB), md5_file(dst)
    manifest = {"as_of": NOW(), "src": DB, "dst": dst,
                "src_size": os.path.getsize(DB), "dst_size": os.path.getsize(dst),
                "src_md5": m_src, "dst_md5": m_dst, "identical": m_src == m_dst}
    save_json(os.path.join(BACKUP_DIR, "backup_manifest_de035.json"), manifest)
    assert m_src == m_dst, "备份 md5 与主库不一致!"
    print("[backup] OK", json.dumps(manifest, ensure_ascii=False)[:200])


# ---------------- replica ----------------
def stage_replica():
    if os.path.exists(REPLICA):
        os.remove(REPLICA)
    db_snapshot.replica(os.path.join(BACKUP_DIR, "fusiontrader.db"), REPLICA)
    assert md5_file(REPLICA) == md5_file(os.path.join(BACKUP_DIR, "fusiontrader.db"))
    rows = load_ingest_rows()
    conn = sqlite3.connect(REPLICA.replace("\\", "/"))
    build_db(conn, rows)
    conn.close()
    v = validate_db(REPLICA, len(rows))
    save_json(os.path.join(EVID, "replica_validation_de035.json"),
              {"as_of": NOW(), "replica": REPLICA, **v})
    os.remove(REPLICA)  # 验证副本用完即删, 主库指纹不受影响
    print("[replica] 全流程 + %d 项校验 PASS, 副本已删除" % len(v["checks"]))


# ---------------- main ----------------
def stage_main():
    rep_val = os.path.join(EVID, "replica_validation_de035.json")
    assert os.path.exists(rep_val), "必须先通过 replica 阶段(禁直写主库)"
    rows = load_ingest_rows()
    conn = sqlite3.connect(DB.replace("\\", "/"))
    conn.execute("PRAGMA busy_timeout = 30000;")
    existed = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name IN (%s)" %
        ",".join("?" * 4), NEW_TABLES)]
    assert not existed, "新表已存在(重跑?): %s" % existed
    build_db(conn, rows)
    conn.close()
    print("[main] 主库写入完成, 开始校验+指纹(耗时数分钟)…")
    v = validate_db(DB, len(rows))
    save_json(os.path.join(EVID, "main_validation_de035.json"), {"as_of": NOW(), **v})
    after_fp = fingerprint(DB)
    save_json(os.path.join(EVID, "fingerprint_after_de035.json.tmp_tables"), after_fp)
    before = json.load(open(os.path.join(EVID, "fingerprint_before_de035.json"), encoding="utf-8"))["tables"]
    diff = {"changed": {}, "new": {}, "removed": [], "unchanged_count": 0}
    for t, a in after_fp.items():
        if t not in before:
            diff["new"][t] = a
        elif a != before[t]:
            diff["changed"][t] = {"before": before[t], "after": a}
        else:
            diff["unchanged_count"] += 1
    for t in before:
        if t not in after_fp:
            diff["removed"].append(t)
    expected_new = set(NEW_TABLES)
    assert set(diff["new"]) == expected_new and not diff["changed"] and not diff["removed"], \
        "非预期指纹差异! diff=%s" % json.dumps(diff, ensure_ascii=False)
    diff["verdict"] = "仅 4 张新表出现, 其余 %d 表逐表 rows+md5 零变化" % diff["unchanged_count"]
    save_json(os.path.join(EVID, "fingerprint_diff_de035.json"),
              {"as_of": NOW(), **diff})
    print("[main] 21 表零变化 diff 核验 PASS")


# ---------------- anchor ----------------
def stage_anchor():
    after = json.load(open(os.path.join(EVID, "fingerprint_after_de035.json.tmp_tables"), encoding="utf-8"))
    snap = json.load(open(os.path.join(EVID, "snapshot_de035.json"), encoding="utf-8"))
    mv = json.load(open(os.path.join(EVID, "main_validation_de035.json"), encoding="utf-8"))
    anchor = {
        "anchor": "data/fingerprint_after_de035.json",
        "created_by": "DS-DE-035 龙虎榜建表灌库批次(数据工程)",
        "as_of": NOW(),
        "db": "data/fusiontrader.db",
        "db_md5": md5_file(DB), "db_size": os.path.getsize(DB),
        "table_count": {"before": 25, "after": 29},
        "new_tables": {t: {"rows": after[t]["rows"], "md5": after[t]["md5"],
                           "cols": len(sqlite3.connect("file:%s?mode=ro" % DB.replace("\\","/"), uri=True)
                                        .execute("PRAGMA table_info(%s)" % t).fetchall())}
                       for t in NEW_TABLES},
        "ingest_rows": snap["ingest_rows"],
        "source_rows": TOTAL_SRC,
        "dropped_non_a": snap["dropped_non_a"],
        "dropped_as_of_ok_false": snap["dropped_as_of_ok_false"],
        "seat_tables_note": "席位三表建表零行(取数/别名/名录均另派单, AR-025)",
        "line_annotations": {
            "level_tag": "advice",
            "validation": "blocked_pending_resume",
            "source_tag": "single_source_vendor_crosscheck",
            "note": "主表 DDL 定案 19 列无 level_tag/validation 列且本单禁自创列/ALTER, "
                    "两标注落本锚点+交付件+台账, 未入表(如实登记)"},
        "close_column_restriction": "表内 close 仅供展示参考, 收益/回测一律用 stock_daily.close (AR-024 §一.9, R5)",
        "previous_anchor_invalidated": "data/fingerprint_after_de034.json 等旧锚点对本库的行数声明自本写入起失效",
        "fingerprint_full": after,
        "main_validation_all_pass": mv.get("all_pass"),
    }
    save_json(os.path.join(ROOT, "data", "fingerprint_after_de035.json"), anchor)
    print("[anchor] 新锚点落 data/fingerprint_after_de035.json, db_md5=%s" % anchor["db_md5"])


STAGES = {"snapshot": stage_snapshot, "backup": stage_backup,
          "replica": stage_replica, "main": stage_main, "anchor": stage_anchor}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in STAGES:
        print(__doc__)
        raise SystemExit(2)
    STAGES[sys.argv[1]]()
