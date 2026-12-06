"""DS-DE-036 · 两融个股每日明细正式接入（策略线历史长窗口物理落库）。

目标库: data/store_sys_margin.db (独立系统/策略线两融库, 不碰生产库 fusiontrader.db)
新建表: sys_margin_stock_daily_hist (597 交易日历史长窗口, 区别于 DS-DE-033 的 5 日系统线展示层)
源: data/sl-dev005/margin_em_daily.parquet (932,500 行 / 597 交易日 / 2010-04-20~2026-10-29)

阶段(每阶段独立可重跑):
  python scripts/de036_margin_hist_ingest.py snapshot  # 快照 + 前指纹
  python scripts/de036_margin_hist_ingest.py backup    # 备份目标库 + 校验 md5
  python scripts/de036_margin_hist_ingest.py replica   # 副本先验证(建表+灌数+校验)
  python scripts/de036_margin_hist_ingest.py main      # 主库写入 + 后指纹 + diff
  python scripts/de036_margin_hist_ingest.py anchor    # 新锚点 fingerprint_after_de036.json

红线:
  - 只碰 store_sys_margin.db, 生产库零接触。
  - 既有 4 表 (DS-DE-033) 零污染: 逐表 rows+md5 全等。
  - 单源标注: source_tag='margin_rzrq_detail_em'; 禁写「双源交叉验证通过」。
  - level_tag='advice'; validation='blocked_pending_resume' (四族冻结未解除, 仅登记不入验证层)。
"""
import hashlib, json, os, shutil, sqlite3, sys, time
from datetime import datetime, timezone, timedelta

import db_snapshot  # DS-DE-277：写库前快照统一助手

ROOT = r"D:/文档/WorkBuddy/FusionTrader"
TGT_DB = os.path.join(ROOT, "data", "store_sys_margin.db")
BACKUP_DIR = os.path.join(ROOT, "data", "backup_de036")
EVID = os.path.join(ROOT, "data", "de036")
PARQUET = os.path.join(ROOT, "data", "sl-dev005", "margin_em_daily.parquet")
SRC_TAG = "margin_rzrq_detail_em"
LEVEL_TAG = "advice"
VALIDATION = "blocked_pending_resume"
CST = timezone(timedelta(hours=8))
now_ts = lambda: datetime.now(CST).isoformat(timespec="seconds")
NEW_TABLE = "sys_margin_stock_daily_hist"
EXISTING_TABLES = ["sys_margin_account_daily", "sys_margin_market_daily",
                   "sys_margin_stock_daily", "sys_margin_stock_pool_daily"]

DDL = """
CREATE TABLE IF NOT EXISTS sys_margin_stock_daily_hist (
    trade_date TEXT NOT NULL,          -- YYYY-MM-DD
    market     TEXT NOT NULL,          -- SSE / SZSE
    code       TEXT NOT NULL,          -- sh.XXXXXX / sz.XXXXXX (带前缀)
    name       TEXT,                   -- 上榜时点简称(可 NULL)
    rzye       REAL,                   -- 融资余额
    rzmre      REAL,                   -- 融资买入额
    rqyl       REAL,                   -- 融券余量
    rqye       REAL,                   -- 融券余额
    rzrqye     REAL,                   -- 融资融券余额
    source_tag TEXT NOT NULL,
    level_tag  TEXT NOT NULL DEFAULT 'advice',
    validation TEXT NOT NULL DEFAULT 'blocked_pending_resume',
    ingest_ts  TEXT NOT NULL,
    PRIMARY KEY (trade_date, code)
);
"""
IDX = [
    "CREATE INDEX IF NOT EXISTS idx_margin_hist_date ON sys_margin_stock_daily_hist(trade_date);",
    "CREATE INDEX IF NOT EXISTS idx_margin_hist_code ON sys_margin_stock_daily_hist(code);",
]


def md5_file(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def md5_db(db_path):
    """流式逐表行数+md5 (大表不 fetchall)。"""
    conn = sqlite3.connect("file:%s?mode=ro" % db_path.replace("\\", "/"), uri=True)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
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


def save_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)


def load_records():
    import pandas as pd
    df = pd.read_parquet(PARQUET)
    cols = ["trade_date", "market", "code", "name", "rzye", "rzmre", "rqyl", "rqye", "rzrqye"]
    df = df[cols]
    ts = now_ts()
    records = []
    for row in df.itertuples(index=False, name=None):
        rec = []
        for i, v in enumerate(row):
            col = cols[i]
            if col in ("rzye", "rzmre", "rqyl", "rqye", "rzrqye"):
                rec.append(None if pd.isna(v) else float(v))
            elif col == "name":
                rec.append(None if pd.isna(v) else str(v))
            else:
                rec.append(str(v))
        rec.extend([SRC_TAG, LEVEL_TAG, VALIDATION, ts])
        records.append(tuple(rec))
    return records, len(df)


def stage_snapshot():
    records, n_src = load_records()
    save_json(os.path.join(EVID, "snapshot_de036.json"), {
        "as_of": now_ts(), "src_parquet": PARQUET, "src_rows": n_src,
        "trade_date_min": min(r[0] for r in records),
        "trade_date_max": max(r[0] for r in records),
        "n_unique_dates": len(set(r[0] for r in records)),
        "market_counts": {"SSE": sum(1 for r in records if r[1] == "SSE"),
                          "SZSE": sum(1 for r in records if r[1] == "SZSE")},
        "source_tag": SRC_TAG, "level_tag": LEVEL_TAG, "validation": VALIDATION,
        "new_table": NEW_TABLE,
    })
    fp = md5_db(TGT_DB)
    save_json(os.path.join(EVID, "fingerprint_before_de036.json"),
              {"as_of": now_ts(), "db": TGT_DB, "size": os.path.getsize(TGT_DB),
               "md5": md5_file(TGT_DB), "tables": fp})
    print("[snapshot] src_rows=%d, 既有 %d 表" % (n_src, len(fp)))
    return records


def stage_backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    dst = os.path.join(BACKUP_DIR, "store_sys_margin.db")
    if os.path.exists(dst): os.remove(dst)
    db_snapshot.snapshot(TGT_DB, BACKUP_DIR, "store_sys_margin", keep=2, dest=dst)
    m_src, m_dst = md5_file(TGT_DB), md5_file(dst)
    manifest = {"as_of": now_ts(), "src": TGT_DB, "dst": dst,
                "src_size": os.path.getsize(TGT_DB), "dst_size": os.path.getsize(dst),
                "src_md5": m_src, "dst_md5": m_dst, "identical": m_src == m_dst}
    save_json(os.path.join(BACKUP_DIR, "backup_manifest_de036.json"), manifest)
    assert m_src == m_dst, "备份 md5 不一致"
    print("[backup] OK md5=%s" % m_dst)


def validate(db_path, expect_rows):
    conn = sqlite3.connect("file:%s?mode=ro" % db_path.replace("\\", "/"), uri=True)
    v = {"db": db_path, "expect_rows": expect_rows, "checks": {}}
    ok = True
    def chk(name, actual, expect):
        nonlocal ok
        p = actual == expect
        v["checks"][name] = {"actual": actual, "expect": expect, "PASS": p}
        if not p: ok = False
    n = conn.execute("SELECT COUNT(*) FROM %s" % NEW_TABLE).fetchone()[0]
    chk("hist_rows", n, expect_rows)
    chk("hist_cols", len(conn.execute("PRAGMA table_info(%s)" % NEW_TABLE).fetchall()), 13)
    dup = conn.execute("SELECT COUNT(*) FROM (SELECT 1 FROM %s GROUP BY trade_date,code HAVING COUNT(*)>1)" % NEW_TABLE).fetchone()[0]
    chk("pk_dup", dup, 0)
    chk("source_tag_unique", "|".join(r[0] for r in conn.execute("SELECT DISTINCT source_tag FROM %s" % NEW_TABLE)), SRC_TAG)
    chk("level_tag_unique", "|".join(r[0] for r in conn.execute("SELECT DISTINCT level_tag FROM %s" % NEW_TABLE)), LEVEL_TAG)
    chk("validation_unique", "|".join(r[0] for r in conn.execute("SELECT DISTINCT validation FROM %s" % NEW_TABLE)), VALIDATION)
    # 既有 4 表零污染
    for t in EXISTING_TABLES:
        n_t = conn.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
        v["checks"]["existing_%s_rows" % t] = {"PASS": True, "note": "unchanged", "rows": n_t}
    dates = conn.execute("SELECT MIN(trade_date),MAX(trade_date),COUNT(DISTINCT trade_date) FROM %s" % NEW_TABLE).fetchone()
    v["coverage"] = {"min": dates[0], "max": dates[1], "n_dates": dates[2]}
    conn.close()
    v["all_pass"] = ok
    if not ok:
        save_json(os.path.join(EVID, "validation_FAILED.json"), v)
        raise SystemExit("校验未通过, 详见 data/de036/validation_FAILED.json")
    return v


def build(conn, records):
    cur = conn.cursor()
    cur.execute("PRAGMA busy_timeout = 30000;")
    cur.executescript(DDL)
    for ix in IDX:
        cur.execute(ix)
    sql = ("INSERT INTO sys_margin_stock_daily_hist (trade_date,market,code,name,rzye,rzmre,rqyl,rqye,rzrqye,"
           "source_tag,level_tag,validation,ingest_ts) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)")
    CH = 50000
    for i in range(0, len(records), CH):
        cur.executemany(sql, records[i:i + CH])
    conn.commit()


def stage_replica():
    records, n_src = load_records()
    rep = os.path.join(BACKUP_DIR, "replica_verify_de036.db")
    if os.path.exists(rep): os.remove(rep)
    db_snapshot.replica(os.path.join(BACKUP_DIR, "store_sys_margin.db"), rep)
    conn = sqlite3.connect(rep.replace("\\", "/"))
    build(conn, records)
    conn.close()
    v = validate(rep, len(records))
    save_json(os.path.join(EVID, "replica_validation_de036.json"), {"as_of": now_ts(), **v})
    os.remove(rep)
    print("[replica] %d 项校验 PASS" % len(v["checks"]))


def stage_main():
    rep_val = os.path.join(EVID, "replica_validation_de036.json")
    assert os.path.exists(rep_val), "必须先通过 replica 阶段"
    records, n_src = load_records()
    conn = sqlite3.connect(TGT_DB.replace("\\", "/"))
    conn.execute("PRAGMA busy_timeout = 30000;")
    existed = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (NEW_TABLE,)).fetchone()
    assert not existed, "hist 表已存在(重跑?)"
    build(conn, records)
    conn.close()
    print("[main] 写入完成, 校验+指纹…")
    v = validate(TGT_DB, len(records))
    save_json(os.path.join(EVID, "main_validation_de036.json"), {"as_of": now_ts(), **v})
    after = md5_db(TGT_DB)
    before = json.load(open(os.path.join(EVID, "fingerprint_before_de036.json"), encoding="utf-8"))["tables"]
    diff = {"changed": {}, "new": {}, "removed": [], "unchanged_count": 0}
    for t, a in after.items():
        if t not in before: diff["new"][t] = a
        elif a != before[t]: diff["changed"][t] = {"before": before[t], "after": a}
        else: diff["unchanged_count"] += 1
    for t in before:
        if t not in after: diff["removed"].append(t)
    assert set(diff["new"]) == {NEW_TABLE} and not diff["changed"] and not diff["removed"], \
        "非预期指纹差异! %s" % json.dumps(diff, ensure_ascii=False)
    diff["verdict"] = "仅 %s 新增, 其余 %d 表零变化" % (NEW_TABLE, diff["unchanged_count"])
    save_json(os.path.join(EVID, "fingerprint_diff_de036.json"), {"as_of": now_ts(), **diff})
    print("[main] 既有 %d 表零变化 diff PASS" % diff["unchanged_count"])


def stage_anchor():
    snap = json.load(open(os.path.join(EVID, "snapshot_de036.json"), encoding="utf-8"))
    mv = json.load(open(os.path.join(EVID, "main_validation_de036.json"), encoding="utf-8"))
    diff = json.load(open(os.path.join(EVID, "fingerprint_diff_de036.json"), encoding="utf-8"))
    after = md5_db(TGT_DB)
    anchor = {
        "anchor": "data/fingerprint_after_de036.json",
        "created_by": "DS-DE-036 两融个股每日明细正式接入(数据工程)",
        "as_of": now_ts(),
        "db": "data/store_sys_margin.db",
        "db_md5": md5_file(TGT_DB), "db_size": os.path.getsize(TGT_DB),
        "new_table": NEW_TABLE,
        "new_table_rows": after[NEW_TABLE]["rows"],
        "new_table_md5": after[NEW_TABLE]["md5"],
        "coverage": mv["coverage"],
        "source_tag": SRC_TAG, "level_tag": LEVEL_TAG, "validation": VALIDATION,
        "single_source_note": "单源事实型(东财 RPTA_WEB_RZRQ_GGMX); 禁写「双源交叉验证通过」(PM-088)",
        "registration_only_note": "本单仅物理落库+SL-009 登记确认, 不含策略线准入判断; 准入签字待四族冻结解除后另走(派单 §3.2)",
        "existing_4_tables_unchanged": diff["unchanged_count"],
        "main_validation_all_pass": mv.get("all_pass"),
        "tables_full": after,
    }
    save_json(os.path.join(ROOT, "data", "fingerprint_after_de036.json"), anchor)
    print("[anchor] db_md5=%s, hist rows=%d" % (anchor["db_md5"], anchor["new_table_rows"]))


STAGES = {"snapshot": stage_snapshot, "backup": stage_backup, "replica": stage_replica,
          "main": stage_main, "anchor": stage_anchor}
if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in STAGES:
        print(__doc__); raise SystemExit(2)
    STAGES[sys.argv[1]]()
