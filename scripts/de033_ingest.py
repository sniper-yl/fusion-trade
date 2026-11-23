# -*- coding: utf-8 -*-
"""DS-DE-033 DATA-036 实时融资融券系统线接入：建表 + 取数 + 落库 + 标注。

独立系统线库 data/store_sys_margin.db（生产库零变化，最强边界证明）。
性质：系统线展示层（T+1 日度），不碰策略线/验证层/gate/样本外；不改 src/。
标注（PM-088）：每表含 source_tag + level_tag='advice' + validation='blocked_pending_resume'；
              禁写「双源交叉验证通过」——本单单源（akshare 东财接口），标「单源/派生」。
范围：T+1 日度，最近 5 个正常交易日（2026-11-05~2026-11-11）。
失败留痕：data/de033/ JSON（禁静默跳过）。
"""
import os, sys, json, sqlite3, time, traceback
from datetime import datetime

OUT = "data/de033"
DB = "data/store_sys_margin.db"
PROD = "data/fusiontrader.db"
TRADE_DATES = ["2026-11-05", "2026-11-06", "2026-11-09", "2026-11-10", "2026-11-11"]
L_TAG, V_TAG = "advice", "blocked_pending_resume"
os.makedirs(OUT, exist_ok=True)

DDL = [
    # 1. 市场汇总（上交所 sse + 深交所 szse），PK(trade_date, market)
    """CREATE TABLE IF NOT EXISTS sys_margin_market_daily (
        trade_date TEXT NOT NULL,
        market     TEXT NOT NULL,          -- 'SH'/'SZ'
        source_tag TEXT NOT NULL,
        level_tag  TEXT NOT NULL DEFAULT 'advice',
        validation TEXT NOT NULL DEFAULT 'blocked_pending_resume',
        rzye       REAL,   -- 融资余额
        rzmre      REAL,   -- 融资买入额
        rqyl       REAL,   -- 融券余量
        rqylje     REAL,   -- 融券余量金额
        rqmc       REAL,   -- 融券卖出量
        rqye       REAL,   -- 融券余额
        rzrqye     REAL,   -- 融资融券余额
        ingest_ts  TEXT NOT NULL,
        PRIMARY KEY (trade_date, market)
    )""",
    # 2. 深市个股明细（detail_szse），PK(trade_date, code)
    """CREATE TABLE IF NOT EXISTS sys_margin_stock_daily (
        trade_date TEXT NOT NULL,
        code       TEXT NOT NULL,          -- sz.XXXXXX
        source_tag TEXT NOT NULL,
        level_tag  TEXT NOT NULL DEFAULT 'advice',
        validation TEXT NOT NULL DEFAULT 'blocked_pending_resume',
        rzmre      REAL,   -- 融资买入额
        rzye       REAL,   -- 融资余额
        rqmc       REAL,   -- 融券卖出量
        rqyl       REAL,   -- 融券余量
        rqye       REAL,   -- 融券余额
        rzrqye     REAL,   -- 融资融券余额
        ingest_ts  TEXT NOT NULL,
        PRIMARY KEY (trade_date, code)
    )""",
    # 3. 深市标的池（underlying_info_szse），PK(trade_date, code)
    """CREATE TABLE IF NOT EXISTS sys_margin_stock_pool_daily (
        trade_date TEXT NOT NULL,
        code       TEXT NOT NULL,          -- sz.XXXXXX
        name       TEXT,
        source_tag TEXT NOT NULL,
        level_tag  TEXT NOT NULL DEFAULT 'advice',
        validation TEXT NOT NULL DEFAULT 'blocked_pending_resume',
        rzbz       TEXT,   -- 融资标的
        rqbz       TEXT,   -- 融券标的
        drkrz      TEXT,   -- 当日可融资
        drkrq      TEXT,   -- 当日可融券
        rqjgxz     TEXT,   -- 融券卖出价格限制
        zdfxz      TEXT,   -- 涨跌幅限制
        ingest_ts  TEXT NOT NULL,
        PRIMARY KEY (trade_date, code)
    )""",
    # 4. 账户信息（account_info，按返回日期），PK(account_date)
    """CREATE TABLE IF NOT EXISTS sys_margin_account_daily (
        account_date TEXT NOT NULL,
        source_tag   TEXT NOT NULL,
        level_tag    TEXT NOT NULL DEFAULT 'advice',
        validation   TEXT NOT NULL DEFAULT 'blocked_pending_resume',
        rzye         REAL,   -- 融资余额
        rqye         REAL,   -- 融券余额
        rzmre        REAL,   -- 融资买入额
        rqmce        REAL,   -- 融券卖出额
        zqgs         REAL,   -- 证券公司数量
        yyb          REAL,   -- 营业部数量
        grtz         REAL,   -- 个人投资者数量
        jgtz         REAL,   -- 机构投资者数量
        cyjytz       REAL,   -- 参与交易的投资者数量
        yrzrqftz     REAL,   -- 有融资融券负债的投资者数量
        dbwjz        REAL,   -- 担保物总价值
        ingest_ts    TEXT NOT NULL,
        PRIMARY KEY (account_date)
    )""",
]


def now_ts():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def s2(s):
    return s if s is not None else None


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def mul(v, factor):
    """数值乘系数；None 安全（单位统一换算用）。"""
    x = num(v)
    return x * factor if x is not None else None


def main():
    import akshare as ak

    # ---- 六步①：建库建表（幂等） ----
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute("PRAGMA journal_mode=WAL")
    for ddl in DDL:
        conn.execute(ddl)
    conn.commit()
    print("库/表就绪:", DB, "tables:", [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")])

    # ---- 六步③：取数 + 落库（T+1 日度，5 交易日） ----
    fails = []
    ts = now_ts()
    n_mkt = n_stk = n_pool = n_acct = 0

    # 1) 市场汇总：sse 区间一次取 + szse 逐日
    try:
        df_sse = ak.stock_margin_sse(start_date=TRADE_DATES[0].replace("-", ""),
                                     end_date=TRADE_DATES[-1].replace("-", ""))
        for _, r in df_sse.iterrows():
            d = str(r.get("信用交易日期", "")).replace("-", "")
            d = "%s-%s-%s" % (d[:4], d[4:6], d[6:]) if len(d) == 8 else d
            conn.execute(
                "INSERT OR REPLACE INTO sys_margin_market_daily"
                "(trade_date,market,source_tag,level_tag,validation,rzye,rzmre,rqyl,rqylje,rqmc,rqye,rzrqye,ingest_ts)"
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (d, "SH", "stock_margin_sse", L_TAG, V_TAG,
                 num(r.get("融资余额")), num(r.get("融资买入额")), num(r.get("融券余量")),
                 num(r.get("融券余量金额")), num(r.get("融券卖出量")), None,
                 num(r.get("融资融券余额")), ts))
            n_mkt += 1
    except Exception as e:
        fails.append({"iface": "stock_margin_sse", "err": str(e)[:200], "trace": traceback.format_exc()[:400]})
        print("FAIL sse:", e)
    for d in TRADE_DATES:
        try:
            df = ak.stock_margin_szse(date=d.replace("-", ""))
            if len(df):
                r = df.iloc[0]
                # 单位统一（口径漂移红线）：SH 接口=元/股，SZ 接口=亿元/亿股。
                # 同列必须同单位——SZ 金额×1e8(亿元→元)、融券余量/卖出量×1e8(亿股→股)。
                # 该接口无「融券余量金额」列 → rqylje 留 None。
                SZ = 1e8
                conn.execute(
                    "INSERT OR REPLACE INTO sys_margin_market_daily"
                    "(trade_date,market,source_tag,level_tag,validation,rzye,rzmre,rqyl,rqylje,rqmc,rqye,rzrqye,ingest_ts)"
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (d, "SZ", "stock_margin_szse", L_TAG, V_TAG,
                     mul(r.get("融资余额"), SZ), mul(r.get("融资买入额"), SZ),
                     mul(r.get("融券余量"), SZ), None,
                     mul(r.get("融券卖出量"), SZ), mul(r.get("融券余额"), SZ),
                     mul(r.get("融资融券余额"), SZ), ts))
                n_mkt += 1
            else:
                fails.append({"iface": "stock_margin_szse", "date": d, "err": "empty"})
        except Exception as e:
            fails.append({"iface": "stock_margin_szse", "date": d, "err": str(e)[:200]})
            print("FAIL szse", d, e)

    # 2) 深市个股明细 detail_szse 逐日
    for d in TRADE_DATES:
        try:
            df = ak.stock_margin_detail_szse(date=d.replace("-", ""))
            for _, r in df.iterrows():
                code = "sz.%s" % str(r.get("证券代码", "")).zfill(6)
                conn.execute(
                    "INSERT OR REPLACE INTO sys_margin_stock_daily"
                    "(trade_date,code,source_tag,level_tag,validation,rzmre,rzye,rqmc,rqyl,rqye,rzrqye,ingest_ts)"
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (d, code, "stock_margin_detail_szse", L_TAG, V_TAG,
                     num(r.get("融资买入额")), num(r.get("融资余额")), num(r.get("融券卖出量")),
                     num(r.get("融券余量")), num(r.get("融券余额")), num(r.get("融资融券余额")), ts))
                n_stk += 1
        except Exception as e:
            fails.append({"iface": "stock_margin_detail_szse", "date": d, "err": str(e)[:200]})
            print("FAIL detail", d, e)

    # 3) 深市标的池 underlying_info_szse 逐日
    for d in TRADE_DATES:
        try:
            df = ak.stock_margin_underlying_info_szse(date=d.replace("-", ""))
            for _, r in df.iterrows():
                code = "sz.%s" % str(r.get("证券代码", "")).zfill(6)
                conn.execute(
                    "INSERT OR REPLACE INTO sys_margin_stock_pool_daily"
                    "(trade_date,code,name,source_tag,level_tag,validation,rzbz,rqbz,drkrz,drkrq,rqjgxz,zdfxz,ingest_ts)"
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (d, code, s2(r.get("证券简称")), "stock_margin_underlying_info_szse", L_TAG, V_TAG,
                     s2(r.get("融资标的")), s2(r.get("融券标的")), s2(r.get("当日可融资")),
                     s2(r.get("当日可融券")), s2(r.get("融券卖出价格限制")), s2(r.get("涨跌幅限制")), ts))
                n_pool += 1
        except Exception as e:
            fails.append({"iface": "stock_margin_underlying_info_szse", "date": d, "err": str(e)[:200]})
            print("FAIL underlying", d, e)

    # 4) 账户信息 account_info（无 date 参数，返回序列；取返回日期列最近的 5 行）
    try:
        df = ak.stock_margin_account_info()
        df = df.sort_values("日期", ascending=False).head(5)
        for _, r in df.iterrows():
            d = str(r.get("日期", "")).replace("-", "")
            d = "%s-%s-%s" % (d[:4], d[4:6], d[6:]) if len(d) == 8 else str(r.get("日期"))
            conn.execute(
                "INSERT OR REPLACE INTO sys_margin_account_daily"
                "(account_date,source_tag,level_tag,validation,rzye,rqye,rzmre,rqmce,zqgs,yyb,grtz,jgtz,cyjytz,yrzrqftz,dbwjz,ingest_ts)"
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (d, "stock_margin_account_info", L_TAG, V_TAG,
                 num(r.get("融资余额")), num(r.get("融券余额")), num(r.get("融资买入额")),
                 num(r.get("融券卖出额")), num(r.get("证券公司数量")), num(r.get("营业部数量")),
                 num(r.get("个人投资者数量")), num(r.get("机构投资者数量")),
                 num(r.get("参与交易的投资者数量")), num(r.get("有融资融券负债的投资者数量")),
                 num(r.get("担保物总价值")), ts))
            n_acct += 1
    except Exception as e:
        fails.append({"iface": "stock_margin_account_info", "err": str(e)[:200], "trace": traceback.format_exc()[:400]})
        print("FAIL account:", e)

    conn.commit()

    # ---- 六步④：落库后核验 ----
    print("=== 落库行数 ===")
    for t in ["sys_margin_market_daily", "sys_margin_stock_daily",
              "sys_margin_stock_pool_daily", "sys_margin_account_daily"]:
        c = conn.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
        print("  %s = %d" % (t, c))
    print("  市场汇总行=%d 个股明细=%d 标的池=%d 账户=%d" % (n_mkt, n_stk, n_pool, n_acct))

    # ---- 失败留痕（禁静默跳过） ----
    with open(os.path.join(OUT, "ingest_fails_de033.json"), "w", encoding="utf-8") as f:
        json.dump({"asof": now_ts(), "trade_dates": TRADE_DATES, "fails": fails}, f, ensure_ascii=False, indent=1)
    print("失败留痕:", os.path.join(OUT, "ingest_fails_de033.json"), "fails=", len(fails))

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
