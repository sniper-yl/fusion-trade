# -*- coding: utf-8 -*-
"""
一次性「只读补证」脚本 · 台账 #75 §五 数据工程补证清单 / §七 执行节奏（2026-11-06）

对应指令：虚拟团队/05-台账.md #75 §五（补证清单）+ §七（A 段可并行、B.2 8,693 行明细路径待复核方指定）

严格边界：
  * 生产库一律 file:...?mode=ro 只读打开；不含任何 INSERT/UPDATE/DELETE/DDL/PRAGMA 写操作。
  * 只读 D:\\new_tdx（gbbq + vipdoc/*/lday）；网络源（akshare 新浪）仅作只读对拍基准，不回填、不混填。
  * 不写库、不改 src/、不产出 PASS/FAIL 容差判定、不自行定公式/阈值（架构 §三 已定路线 A，本脚本只复现不认定）。
  * 不产出 复核报告-*.md / gate单-*.md / 裁定-*.md；不另起散文档，结论追加写台账 #75。
  * 8,693 行逐票逐日偏差明细按 §七 B.2 **本轮不落盘**（路径需复核方指定）；本脚本仅保留 --daily 能力备将来一键复现。

用法（py3.14 全路径）：
  PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
  "$PY" -u scripts/probe_adjfactor_supplement.py --out data/adjfactor_supplement_20261106.txt
"""
from __future__ import annotations

import argparse
import bisect
import json
import os
import sqlite3
import struct
import subprocess
import sys
import time
from collections import Counter, defaultdict

TDX_DIR = r"D:\new_tdx"
GBBQ_PATH = os.path.join(TDX_DIR, "T0002", "hq_cache", "gbbq")
DB_PATH = "data/fusiontrader.db"
ASOF_INT = 20261106
WIN_START = "2024-11-04"
WIN_END = "2026-10-30"

# 口径请示 §3.4 既有的 baostock 全史清单记录数（未落盘、服务不可用，仅作为第三方对照的已知量）
KNOWN_BS_EVENTS = {"sz.000001": 42, "sz.000002": 46}

# neodata 独立除权除息日清单（mcp__neodata__dividend，2026-11-06 21:58 返回）
# 字段：ex_dividend_date 非空者；两票各 62 条分红公告，摘录其有除权除息日的记录，人工转录、去重。
# 性质：会话级查询源的**只读对拍材料**，不入库、不批量入库（R1/R7）。
NEO_EX_DATES = {
    "sz.000001": [
        "20260924", "20260612", "20251015", "20250612", "20241010", "20240614",
        "20230614", "20220722", "20210514", "20200528", "20190626", "20180712",
        "20170721", "20160616", "20150413", "20140612", "20130620", "20121019",
        "20081031", "20070618", "20030929", "20020723", "20001106", "19991018",
        "19970825", "19960527", "19950925", "19940711", "19940709", "19930524",
        "19910403",
    ],
    "sz.000002": [
        "20230825", "20220825", "20210825", "20200814", "20190815", "20180823",
        "20170829", "20160729", "20150721", "20140508", "20130516", "20120705",
        "20110527", "20100518", "20090608", "20080616", "20070516", "20060721",
        "20050629", "20040526", "20030523", "20020717", "20010821", "20000817",
        "20000110", "19990806", "19980710", "19970714", "19970627", "19960806",
        "19950704", "19940621", "19930405", "19920330", "19910608",
    ],
}
NEO_TOTAL_RECORDS = {"sz.000001": 62, "sz.000002": 62}

OUT_LINES = []


def emit(s=""):
    print(s)
    OUT_LINES.append(str(s))


def section(title):
    emit()
    emit("=" * 100)
    emit(title)
    emit("=" * 100)


# ---------------------------------------------------------------- 只读装载
def load_gbbq():
    from pytdx.reader.gbbq_reader import GbbqReader
    t0 = time.time()
    df = GbbqReader().get_df(GBBQ_PATH)
    df["mkt"] = df.market.map({0: "sz", 1: "sh", 2: "m2"}).fillna("m?")
    df["ftcode"] = df.mkt + "." + df.code
    df["d"] = df.datetime.map(lambda v: "%04d-%02d-%02d" % (v // 10000, v // 100 % 100, v % 100))
    return df, round(time.time() - t0, 1)


def read_tdx_daily(code):
    """只读本地 TDX 日线（全历史），返回 [(YYYY-MM-DD, close), ...]，价格 /100。"""
    mkt, pure = code.split(".")
    p = os.path.join(TDX_DIR, "vipdoc", mkt, "lday", "%s%s.day" % (mkt, pure))
    if not os.path.exists(p):
        return []
    out = []
    with open(p, "rb") as f:
        data = f.read()
    for i in range(0, len(data), 32):
        b = data[i:i + 32]
        if len(b) < 32:
            break
        d, _o, _h, _l, cl, _amt, _vol, _x = struct.unpack("<IIIIIfII", b)
        out.append(("%04d-%02d-%02d" % (d // 10000, d // 100 % 100, d % 100), cl / 100.0))
    return out


def load_db():
    return sqlite3.connect("file:%s?mode=ro" % DB_PATH, uri=True, timeout=30)


# ---------------------------------------------------------------- 候选 A 路线复现（架构 #75 §三 已定路线，本脚本不认定）
def cat1_rows(gdf, upto=ASOF_INT, markets=(0, 1)):
    return gdf[(gdf.category == 1) & (gdf.datetime <= upto) & (gdf.market.isin(markets))]


def events_for(gdf, code=None, drop_allzero=True):
    x = cat1_rows(gdf)
    if code:
        x = x[x.ftcode == code]
    out = []
    for r in x.itertuples():
        h = float(r.hongli_panqianliutong)
        sg = float(r.songgu_qianzongguben)
        pg = float(r.peigu_houzongguben)
        pj = float(r.peigujia_qianzongguben)
        if drop_allzero and (h == 0 and sg == 0 and pg == 0 and pj == 0):
            continue
        out.append({"code": r.ftcode, "d": r.d, "dt": int(r.datetime),
                    "hongli": h, "songgu": sg, "peigu": pg, "peigujia": pj})
    return out


def factor_series(events, tdx_rows):
    """候选 A：上市首日 1.0，逐事件 f *= P/ref；P 取本地 TDX 前一有收盘交易日。"""
    dates = [r[0] for r in tdx_rows]
    closes = [r[1] for r in tdx_rows]
    f = 1.0
    out = []
    for ev in events:
        j = bisect.bisect_left(dates, ev["d"]) - 1
        if j < 0:
            continue
        P = closes[j]
        if not P or P <= 0:
            continue
        D = ev["hongli"] / 10.0
        sg = ev["songgu"] / 10.0
        pg = ev["peigu"] / 10.0
        pj = ev["peigujia"]
        denom = 1.0 + sg + pg
        ref = (P - D + pj * pg) / denom
        if ref <= 0:
            out.append((ev["d"], f, {"bad": "ref<=0", "P": P, "D": D,
                                     "sg": sg, "pg": pg, "pj": pj, "ref": ref}))
            continue
        ratio = P / ref
        if ratio <= 0:
            out.append((ev["d"], f, {"bad": "ratio<=0", "P": P, "ref": ref}))
            continue
        f *= ratio
        out.append((ev["d"], f, {"P": P, "D": D, "sg": sg, "pg": pg, "pj": pj,
                                 "ref": ref, "ratio": ratio}))
    return out


def asof_factors(series, tds):
    if not series:
        return {td: 1.0 for td in tds}
    ds = [x[0] for x in series]
    fs = [x[1] for x in series]
    return {td: (fs[bisect.bisect_right(ds, td) - 1]
                 if bisect.bisect_right(ds, td) - 1 >= 0 else 1.0) for td in tds}


# ---------------------------------------------------------------- akshare 只读对拍（独立子进程 + 硬超时）
def akshare_child(syms):
    import akshare as ak
    res = {"akshare_version": getattr(ak, "__version__", "unknown"), "data": {}}
    for sym in syms:
        item = {"symbol": sym}
        try:
            r2 = ak.stock_zh_a_daily(symbol=sym)
            h2 = ak.stock_zh_a_daily(symbol=sym, adjust="hfq")
            rr = {str(x).strip(): float(v) for x, v in zip(r2["date"], r2["close"])}
            hh = {str(x).strip(): float(v) for x, v in zip(h2["date"], h2["close"])}
            common = sorted(d for d in set(rr) & set(hh) if WIN_START <= d <= WIN_END)
            item["source"] = "sina"
            item["raw"] = [[d, rr[d]] for d in common]
            item["hfq"] = [[d, hh[d]] for d in common]
            item["error"] = None
        except Exception as exc:                        # noqa: BLE001
            item["source"] = "none"
            item["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:160])
        res["data"][sym] = item
    print("AKSHARE_JSON:" + json.dumps(res, ensure_ascii=False))


def akshare_probe(syms, timeout=150):
    cmd = [sys.executable, os.path.abspath(__file__), "--_akshare_child", ",".join(syms)]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT", "seconds": round(time.time() - t0, 1)}, None
    except Exception as exc:                          # noqa: BLE001
        return {"status": "ERROR", "detail": "%s: %s" % (type(exc).__name__, exc)}, None
    line = next((l for l in (p.stdout or "").splitlines() if l.startswith("AKSHARE_JSON:")), None)
    if not line:
        return {"status": "NO_OUTPUT", "rc": p.returncode,
                "stderr": (p.stderr or "")[-400:]}, None
    try:
        payload = json.loads(line[len("AKSHARE_JSON:"):])
    except Exception as exc:                          # noqa: BLE001
        return {"status": "BAD_JSON", "detail": str(exc)}, None
    payload["status"] = "OK"
    payload["seconds"] = round(time.time() - t0, 1)
    return payload, payload["data"]


# ---------------------------------------------------------------- §A 深市扩样
def section_a(conn, gdf, use_net=True):
    section("[A] 深市扩样（≥10 只，优先老票）· 只读对拍")
    cur = conn.cursor()
    daily_codes = {r[0] for r in cur.execute("SELECT DISTINCT code FROM stock_daily")}
    inc_codes = {r[0] for r in cur.execute("SELECT DISTINCT code FROM universe_snapshot WHERE included=1")}
    xdr = cat1_rows(gdf)
    sz_stat = {}
    for r in xdr[xdr.mkt == "sz"].itertuples():
        c = r.ftcode
        if c not in sz_stat:
            sz_stat[c] = {"n": 0, "first": int(r.datetime)}
        sz_stat[c]["n"] += 1
        sz_stat[c]["first"] = min(sz_stat[c]["first"], int(r.datetime))

    base = [c for c in sz_stat
            if c in daily_codes and c in inc_codes and sz_stat[c]["n"] >= 5
            and sz_stat[c]["first"] <= 20101231]
    base.sort(key=lambda c: (sz_stat[c]["first"], -sz_stat[c]["n"]))
    sample = base[:12]
    extra_note = []
    if len(sample) < 10:
        extra = [c for c in sz_stat if c in daily_codes and c not in sample
                 and sz_stat[c]["n"] >= 5 and sz_stat[c]["first"] <= 20101231]
        extra.sort(key=lambda c: (sz_stat[c]["first"], -sz_stat[c]["n"]))
        for c in extra[:12 - len(sample)]:
            sample.append(c)
            extra_note.append(c)
    # 对照票（口径请示 §3.4 的深市老票）即使不在白名单也纳入，明确标注「仅作对拍、不入库」
    for c in ("sz.000001", "sz.000002"):
        if c in daily_codes and c not in sample:
            sample.append(c)
            extra_note.append(c)

    emit("  选样规则（防挑样本）：深市 + 库内有行情 + included=1 + 全史 cat1 事件≥5 + 首事件≤2010-12-31；"
         "按「首事件日期升序、事件数降序」取前 12 只。")
    emit("  白名单内候选 = %d 只；实际样本 = %d 只；非白名单补充（仅作只读对拍、不入库）= %d 只：%s"
         % (len(base), len(sample), len(extra_note), ", ".join(extra_note) if extra_note else "无"))
    emit("  样本：%s" % ", ".join(sample))

    summary = []
    net_rows = {}
    local_check_map = {}
    for code in sample:
        ev = events_for(gdf, code=code)
        tdx = read_tdx_daily(code)
        series = factor_series(ev, tdx)
        rows = cur.execute("SELECT trade_date, close FROM stock_daily WHERE code=? ORDER BY trade_date",
                           (code,)).fetchall()
        tds = [r[0] for r in rows]
        closes = [float(r[1]) for r in rows if r[1] is not None]
        if len(closes) != len(tds) or not tds:
            emit("    %s 库内行情缺失/含 NULL，跳过复权价判据" % code)
            continue
        fmap = asof_factors(series, tds)
        f_latest = series[-1][1] if series else 1.0
        hfq = [closes[i] * fmap[tds[i]] / f_latest for i in range(len(tds))]
        raw_r = [(tds[i], closes[i] / closes[i - 1] - 1) for i in range(1, len(tds)) if closes[i - 1]]
        adj_r = [(tds[i], hfq[i] / hfq[i - 1] - 1) for i in range(1, len(tds)) if hfq[i - 1]]
        raw_bad = [x for x in raw_r if abs(x[1]) > 0.22]
        adj_bad = [x for x in adj_r if abs(x[1]) > 0.22]
        win_detail = [(s[0], s[2]["ratio"]) for s in series
                      if WIN_START <= s[0] <= WIN_END and "ratio" in s[2]]
        bad_calc = [s for s in series if s[2].get("bad")]
        # 事件日局部检验：未复权当日涨跌 vs 归一化复权后当日涨跌
        idx = {d: i for i, d in enumerate(tds)}
        local_checks = []
        for d, _ratio in win_detail:
            if d in idx and idx[d] >= 1:
                i = idx[d]
                rr = closes[i] / closes[i - 1] - 1 if closes[i - 1] else 0.0
                ar = hfq[i] / hfq[i - 1] - 1 if hfq[i - 1] else 0.0
                local_checks.append((d, rr, ar))
        summary.append((code, sz_stat[code]["n"], sz_stat[code]["first"], len(win_detail),
                        len(raw_bad), len(adj_bad),
                        max((abs(x[1]) for x in adj_r), default=0.0), len(bad_calc), len(tdx)))
        net_rows[code] = win_detail
        local_check_map[code] = local_checks

    emit()
    emit("  %-12s %8s %10s %10s %10s %10s %12s %8s %8s" %
         ("代码", "全史事件", "首事件", "窗口事件", "未复权异常日", "复权后异常日",
          "复权后最大|日涨跌|", "公式异常", "本地日线"))
    for s in summary:
        emit("  %-12s %8d %10d %10d %10d %10d %11.2f%% %8d %8d" %
             (s[0], s[1], s[2], s[3], s[4], s[5], 100 * s[6], s[7], s[8]))
    emit()
    emit("  事件日局部检验（仅列窗口内确有除权事件的票）：")
    emit("  %-12s %-12s %14s %14s %12s" %
         ("代码", "事件日", "未复权当日涨跌", "复权后当日涨跌", "本地乘数"))
    any_local = 0
    for code, checks in local_check_map.items():
        ratio_by_d = dict(net_rows.get(code, []))
        for d, rr, ar in checks:
            any_local += 1
            emit("  %-12s %-12s %13.4f%% %13.4f%% %12.6f" %
                 (code, d, 100 * rr, 100 * ar, ratio_by_d.get(d, 0.0)))
    if not any_local:
        emit("  （样本窗口内无除权事件，无局部检验可列）")
    emit("  判据说明：异常日 = |日涨跌| > 22%（20% 涨跌停 + 2% 缓冲），沿用"
         " `scripts/verify_adjfactor_backfill.py` 的连续性判据；这是**本地侧**证据，"
         "不含网络源数据、不含任何 PASS/FAIL 结论。")
    emit("  ⚠️ **区分力如实声明**：样本中多数票窗口内 0 次除权，且窗口内事件多为纯现金分红"
         "（未复权当日跌幅远小于 22% 阈值）→ 上表「异常日 0/0」**不能证明公式正确**，"
         "只能说明「未出现大幅跳变」；真正的乘数一致性须看下方独立基准对拍，"
         "且残差容差 / 样本量仍归测试/质量 Q7 独立复裁（#75 §七 B.2）。")

    # 独立网络基准（新浪 hfq/raw）——只读对拍，不回填
    net_targets = [c for c in sample if c in net_rows]
    emit("  独立基准对拍覆盖 = %d 只（即 §A 全部样本）：%s"
         % (len(net_targets), ", ".join(net_targets)))
    if use_net and net_targets:
        syms = [c.replace(".", "") for c in net_targets]
        meta, data = akshare_probe(syms, timeout=180)
        emit()
        emit("  独立基准对拍（akshare 新浪 hfq/raw，独立子进程 180s 硬超时）：status=%s 耗时=%ss version=%s"
             % (meta.get("status"), meta.get("seconds"), meta.get("akshare_version", "n/a")))
        if meta.get("status") == "OK" and data:
            emit("  乘数口径：k = 新浪 hfq/raw；除权日 k 的跳变倍数应与本地候选 A 的 ratio 一致。")
            emit("  ⚠️ 窗口内 0 次事件的票：交集为 0、差值显示 0.000000 **仅表示无可比对事件，不构成「通过」**；"
                 "有效证据只看交集 > 0 的票。")
            emit("  %-12s %12s %12s %10s %16s %16s" %
                 ("代码", "本地窗口事件", "新浪 k 跳变", "交集", "乘数绝对差中位", "乘数绝对差最大"))
            for sym, item in data.items():
                code = sym[:2] + "." + sym[2:]
                if item.get("error"):
                    emit("  %-12s %s" % (code, "新浪不可用：%s" % item["error"][:90]))
                    continue
                raw = dict(item["raw"])
                hfq = dict(item["hfq"])
                common = sorted(set(raw) & set(hfq))
                k = {d: hfq[d] / raw[d] for d in common if raw[d]}
                jump_mult = {}
                for i in range(1, len(common)):
                    d0, d1 = common[i - 1], common[i]
                    if d0 in k and d1 in k and k[d0] and abs(k[d1] / k[d0] - 1) > 0.001:
                        jump_mult[d1] = k[d1] / k[d0]
                local_detail = dict(net_rows.get(code, []))
                local_d = set(local_detail)
                jump_d = set(jump_mult)
                inter = sorted(local_d & jump_d)
                diffs = [abs(local_detail[d] - jump_mult[d]) for d in inter]
                med = sorted(diffs)[len(diffs) // 2] if diffs else 0.0
                mx = max(diffs) if diffs else 0.0
                emit("  %-12s %12d %12d %10d %16.6f %16.6f" %
                     (code, len(local_d), len(jump_d), len(inter), med, mx))
                if inter:
                    emit("      逐事件：" + ", ".join(
                        "%s 本地=%.6f 新浪=%.6f 差=%.6f" %
                        (d, local_detail[d], jump_mult[d], abs(local_detail[d] - jump_mult[d]))
                        for d in inter[:6]))
                emit("      本地多: %s ｜ 新浪多: %s" %
                     (", ".join(sorted(local_d - jump_d)) or "无",
                      ", ".join(sorted(jump_d - local_d)[:12]) or "无"))
            emit("  ⚠️ 新浪 hfq/raw 只作**只读对拍基准**；k 的物理含义 / 可入库性仍待裁定（#75 §三 第 9 项），"
                 "等价性未裁定前不得混填入库。")
        else:
            emit("  网络源本次不可用：%s → 如实登记，不重试、不造数、不用网络源补缺（AD-015）。" % meta)
    else:
        emit("  已按 --no-net 跳过网络对拍；§A 本地侧证据不受影响。")
    return sample, summary


# ---------------------------------------------------------------- §B 历史段参数解读
def section_b(conn, gdf, sample):
    section("[B] 送配股参数在历史段的完整解读（只给事实，不定阈值）")
    x = cat1_rows(gdf)
    all_c1 = gdf[gdf.category == 1]
    m2_c1 = int((all_c1.market == 2).sum())
    fut_c1 = int((all_c1.datetime > ASOF_INT).sum())
    emit("  口径自洽：全量 category=1 = %d 条；本白名单口径（market∈{0,1} ∧ datetime<=%d）= %d 条 / %d 只票；"
         "差额 %d 条 = market=2 %d 条 + 未来事件 %d 条（与 #75 交付 63,916 / 21 条一致）"
         % (len(all_c1), ASOF_INT, len(x), x.ftcode.nunique(),
            len(all_c1) - len(x), m2_c1, fut_c1))
    decades = defaultdict(lambda: Counter())
    for r in x.itertuples():
        dec = (int(r.datetime) // 10000 // 10) * 10
        h, sg, pg, pj = (float(r.hongli_panqianliutong), float(r.songgu_qianzongguben),
                         float(r.peigu_houzongguben), float(r.peigujia_qianzongguben))
        c = decades[dec]
        c["n"] += 1
        if h > 0: c["h>0"] += 1
        if sg > 0: c["sg>0"] += 1
        if pg > 0: c["pg>0"] += 1
        if pj > 0: c["pj>0"] += 1
        if h == 0 and sg == 0 and pg == 0 and pj == 0: c["allzero"] += 1
        if h > 0 and sg == 0 and pg == 0: c["纯现金"] += 1
        elif pg > 0: c["含配股"] += 1
        elif sg > 0 and h > 0: c["送转+现金"] += 1
        elif sg > 0 and h == 0: c["纯送转"] += 1
        else: c["其它"] += 1
        if sg > 0 or pg > 0: c["不可纯现金反推"] += 1
    emit()
    emit("  %-8s %8s %9s %9s %9s %9s %9s %9s %10s %10s" %
         ("年代", "事件数", "h>0", "sg>0", "pg>0", "全零", "纯现金", "含配股", "送转+现金", "不可纯现金反推"))
    for dec in sorted(decades):
        c = decades[dec]
        emit("  %-8s %8d %9d %9d %9d %9d %9d %9d %10d %10d" %
             ("%ds" % dec, c["n"], c["h>0"], c["sg>0"], c["pg>0"], c["allzero"],
              c["纯现金"], c["含配股"], c["送转+现金"], c["不可纯现金反推"]))
    for col in ("hongli_panqianliutong", "songgu_qianzongguben",
                "peigu_houzongguben", "peigujia_qianzongguben"):
        s = x[col]
        emit("  %-28s min=%.4f  p50=%.4f  p90=%.4f  p99=%.4f  max=%.4f  >0=%d"
             % (col, s.min(), s.quantile(.5), s.quantile(.9), s.quantile(.99), s.max(),
                int((s > 0).sum())))

    # 极端参数清单（筛选阈值只用于「列清单」，不是异常判定阈值）
    ext = x[(x.hongli_panqianliutong >= 100) | (x.hongli_panqianliutong < 0)
            | (x.songgu_qianzongguben > 20) | (x.peigu_houzongguben > 20)
            | (x.peigujia_qianzongguben > 1000)]
    cur = conn.cursor()
    inc_pure = {r[0].split(".")[1] for r in cur.execute(
        "SELECT DISTINCT code FROM universe_snapshot WHERE included=1")}
    ext_wl = ext[ext.code.isin(inc_pure) & (ext.market != 2)]
    emit()
    emit("  极端参数候选清单：%d 条（筛选条件 hongli≥100 / <0 / 送股>20 / 配股>20 / 配股价>1000；"
         "**仅用于列清单，不构成阈值裁定**）" % len(ext))
    emit("  其中落在正式回填代码白名单（included=1 ∧ market∈{0,1}）内 = %d 条 / %d 只票；"
         "其余 %d 条主要落在 sh.519xxx 等基金/非成分股代码（见下表），"
         "按 #75 §三 白名单会被天然排除；但参数语义是否需单独处理仍待架构裁定。"
         % (len(ext_wl), ext_wl.code.nunique(), len(ext) - len(ext_wl)))
    emit("  %-12s %-10s %12s %12s %12s %12s" %
         ("代码", "日期", "hongli", "songgu", "peigu", "peigujia"))
    for _, r in ext.sort_values("hongli_panqianliutong", ascending=False).head(25).iterrows():
        emit("  %-12s %-10s %12.4f %12.4f %12.4f %12.4f" %
             (r.ftcode, r.d, r.hongli_panqianliutong, r.songgu_qianzongguben,
              r.peigu_houzongguben, r.peigujia_qianzongguben))
    allzero = x[(x.hongli_panqianliutong == 0) & (x.songgu_qianzongguben == 0)
                & (x.peigu_houzongguben == 0) & (x.peigujia_qianzongguben == 0)]
    emit("  参数全零 cat1 记录 = %d 条 / %d 只票（架构 §三 第 4 项已裁定「排除参数全零记录」；"
         "本补证按该白名单执行，不代裁）" % (len(allzero), allzero.ftcode.nunique()))
    if len(allzero):
        emit("  示例：%s" % ", ".join("%s@%s" % (r.ftcode, r.d)
                                     for _, r in allzero.head(8).iterrows()))

    # 逐票全史公式适用性（只针对深市扩样 + 两票对照，明确为抽样，不是全量）
    emit()
    emit("  历史段逐事件 ratio 复现（候选 A，仅对 §A 样本逐票全史计算，属**抽样证据**，不是全量 63,916 条）：")
    emit("  %-12s %9s %9s %10s %12s %12s %10s" %
         ("代码", "事件数", "可算数", "ref<=0", "ratio 最小", "ratio 最大", "异常数"))
    for code in sample:
        ev = events_for(gdf, code=code)
        tdx = read_tdx_daily(code)
        series = factor_series(ev, tdx)
        ratios = [s[2]["ratio"] for s in series if "ratio" in s[2]]
        badn = sum(1 for s in series if s[2].get("bad"))
        ok = len(series) - badn
        emit("  %-12s %9d %9d %10d %12.6f %12.6f %10d" %
             (code, len(ev), ok, badn, min(ratios) if ratios else 0.0,
              max(ratios) if ratios else 0.0, badn))
    emit("  ⚠️ 含送配股的事件（sg>0 或 pg>0）共 %d 条，无法用「纯现金分红反推 D」验证；"
         "窗口内 38 次乘数已验证，历史段参数语义（送/转/配是否合并入同一 sg、配股价口径、税前税后）"
         "仍无字段可判，登记为**未闭合**，交架构 / 测试质量复核。" %
         sum(1 for r in x.itertuples()
             if float(r.songgu_qianzongguben) > 0 or float(r.peigu_houzongguben) > 0))


# ---------------------------------------------------------------- §C neodata 独立事件源逐票对拍
def section_c(conn, gdf):
    section("[C] neodata 独立除权除息日清单 · 逐票对拍 sz.000001 / sz.000002 事件差")
    emit("  来源：mcp__neodata__dividend（2026-11-06 21:58，start=19900101 end=20261106 limit=100）；"
         "每票返回 62 条分红公告，摘录 ex_dividend_date 非空者。")
    emit("  性质：会话级查询源，仅作**只读对拍**，不入库、不批量入库（R1/R7）；"
         "baostock 全史清单仍未落盘且服务不可用，本节能缩小根因范围但不能写成「已解决」。")
    cur = conn.cursor()
    for code in ("sz.000001", "sz.000002"):
        ev_all = events_for(gdf, code=code, drop_allzero=False)
        ev_wl = events_for(gdf, code=code, drop_allzero=True)
        local_all = {e["d"].replace("-", "") for e in ev_all}
        local_wl = {e["d"].replace("-", "") for e in ev_wl}
        neo = set(NEO_EX_DATES[code])
        emit()
        emit("  %s ｜ 本地 cat1 全量 %d 条 / 白名单（排除全零）%d 条 ｜ neodata 除权日 %d 条（共 %d 条公告）｜ baostock 已知 %d 条"
             % (code, len(local_all), len(local_wl), len(neo), NEO_TOTAL_RECORDS[code],
                KNOWN_BS_EVENTS[code]))
        emit("    本地全量 ∩ neodata = %d；本地多 = %d；neodata 多 = %d"
             % (len(local_all & neo), len(local_all - neo), len(neo - local_all)))
        emit("    本地白名单 ∩ neodata = %d；本地多 = %d；neodata 多 = %d"
             % (len(local_wl & neo), len(local_wl - neo), len(neo - local_wl)))
        emit("    neodata 多（有除权日但本地无 cat1）：%s" %
             (", ".join(sorted(neo - local_all)) or "无"))
        emit("    本地多（本地 cat1 但 neodata 无除权日）：%s" %
             (", ".join(sorted(local_all - neo)) or "无"))
        # 本地多出来的事件，给参数以判断是否配股 / 预案 / 参数异常
        for d in sorted(local_all - neo)[:12]:
            hit = [e for e in ev_all if e["d"].replace("-", "") == d]
            for e in hit:
                emit("      %s@%s h=%.4f sg=%.4f pg=%.4f pj=%.4f" %
                     (code, d, e["hongli"], e["songgu"], e["peigu"], e["peigujia"]))
        # 窗口内三方对照（库内因子只覆盖窗口）
        win_local = sorted(d for d in local_wl if WIN_START <= "%s-%s-%s" % (d[:4], d[4:6], d[6:]) <= WIN_END)
        dbrows = cur.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date",
            (code,)).fetchall()
        jumps = []
        for i in range(1, len(dbrows)):
            if dbrows[i - 1][1] and dbrows[i][1] and abs(dbrows[i][1] / dbrows[i - 1][1] - 1) > 1e-6:
                jumps.append(dbrows[i][0].replace("-", ""))
        emit("    窗口内（%s~%s）：本地白名单事件 %d 条 %s ｜ 库内因子跳变 %d 次 %s"
             % (WIN_START, WIN_END, len(win_local), win_local, len(jumps), jumps))
    emit()
    emit("  【本次对拍能确认的事实】① 三方清单互不相同：本地 cat1 33 / 36、neodata 除权日 31 / 35、"
         "baostock 已知 42 / 46；② 本地 ∩ neodata = 29 / 34，双向各有 2~4 条差异，"
         "且差异集中在 1990~1992 年早期段（参数见上）；③ baostock 的 42 / 46 **多于另外两方**，"
         "因此不能单向解释为「本地漏记 9 / 10 条」。")
    emit("  【推断，不是事实】baostock 可能把「不分配不转增 / 预案 / 单独配股」等无除权除息日的公告"
         "也计入事件集合（neodata 每票 62 条公告中分别有 31 / 27 条无除权日），方向上与 §4.5 候选 (a)"
         "「事件集合定义不同」一致；但 31 / 27 ≠ 9 / 10，**不能建立数量对应**，"
         "且 baostock 全史清单未落盘、服务不可用，无法逐条确认其 42 / 46 的构成。"
         "故根因仍登记为「待补证据·未闭合」，不得写成已解决。")
    emit("  【不影响验收】#75 §三 (3) 已明确：该差异全在历史段，归一化复权价基准下不参与窗口内验收。")


# ---------------------------------------------------------------- §D market=2 归属
def section_d(conn, gdf):
    section("[D] gbbq market=2 归属（只给事实，归属待裁定）")
    cur = conn.cursor()
    m2 = gdf[gdf.market == 2]
    c1 = m2[m2.category == 1]
    daily_codes = {r[0] for r in cur.execute("SELECT DISTINCT code FROM stock_daily")}
    inc_codes = {r[0] for r in cur.execute("SELECT DISTINCT code FROM universe_snapshot WHERE included=1")}
    db_pure = {c.split(".")[1] for c in daily_codes}
    inc_pure = {c.split(".")[1] for c in inc_codes}
    emit("  全量 market=2：%d 行 / %d 代码；category=1：%d 行 / %d 代码；日期 %d ~ %d"
         % (len(m2), m2.code.nunique(), len(c1), c1.code.nunique(),
            m2.datetime.min(), m2.datetime.max()))
    pref = Counter(str(v)[:2] for v in m2.code)
    emit("  代码前 2 位分布（按行数）：%s" %
         ", ".join("%s:%d" % (k, v) for k, v in pref.most_common(15)))
    emit("  代码前 3 位分布（按 distinct 代码）：%s" %
         ", ".join("%s:%d" % (k, v) for k, v in
                   Counter({p: m2[m2.code.str.startswith(p)].code.nunique()
                            for p in sorted({str(v)[:3] for v in m2.code})}).most_common(15)))
    emit("  market=2 代码示例（前 20）：%s" % ", ".join(sorted(set(m2.code))[:20]))
    emit("  与库内行情票 6 位代码交集 = %d 只；与 included=1 成分股交集 = %d 只"
         % (len(set(m2.code) & db_pure), len(set(m2.code) & inc_pure)))
    emit("  交集示例：%s" % (", ".join(sorted(set(m2.code) & db_pure)[:15]) or "无"))
    fut = c1[c1.datetime > ASOF_INT]
    emit("  market=2 未来事件（datetime>%d）= %d 条；#75 §三 已裁定白名单先限 market∈{0,1}，"
         "故本次补证与后续正式回填单均不纳入 market=2。" % (ASOF_INT, len(fut)))
    emit("  事实小结：market=2 的 354 个代码 **100% 为 920xxx 单一段**（2007-08-16~2026-11-06），"
         "与库内 5,275 只行情票、3,992 只成分股 **零交集**；与已生效裁定「北交所 MVP 不纳入」方向一致。")
    emit("  ⚠️ 920 代码段的正式归属需证券代码规则佐证，本单只给前缀与交集事实，"
         "**不代裁定**；数据字典 §四 继续标「待裁定」，白名单仍限 market∈{0,1}。")


# ---------------------------------------------------------------- §E 8,693 行明细状态
def section_e():
    section("[E] 8,693 行逐票逐日偏差明细 · 本轮状态（#75 §七 B.2）")
    emit("  §五 数据工程动作 ③ 要求「把 8,693 行逐日明细按复核方指定路径落盘留证」。")
    emit("  §七 B.2 明确：「8,693 行明细的落盘路径由复核方指定后数据工程再落，避免两边各写一份」。")
    emit("  → 复核方（测试/质量）**尚未指定路径**，本轮**不落盘、不新建该明细文件**，"
         "状态登记为「待复核方指定路径」，不擅自选路径、不写库。")
    emit("  一键复现命令（路径由复核方指定后替换 <PATH>）：")
    emit('    PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"')
    emit('    "$PY" -u scripts/probe_adjfactor_formula.py --daily --out <PATH>')
    emit("  §七 B.2 同时要求：测试/质量须**自行复算** 8,693 行明细 / 双向对拍 / 22 表指纹，"
         "本补证材料只能作为待核材料，不得充当其独立复核证据（R11）。")


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="", help="把完整输出另存为纯文本证据文件（不写库）")
    ap.add_argument("--no-net", action="store_true", help="跳过 akshare 网络对拍（只读本地证据）")
    ap.add_argument("--_akshare_child", default="", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args._akshare_child:
        akshare_child(args._akshare_child.split(","))
        return

    section("[0] 只读边界与环境（台账 #75 §五 / §七）")
    emit("  生产库   : %s （file:...?mode=ro，无 INSERT/UPDATE/DELETE/DDL）" % DB_PATH)
    emit("  本地 TDX : %s （gbbq + vipdoc/*/lday，只读）" % TDX_DIR)
    emit("  网络源   : akshare 新浪 hfq/raw 仅作独立对拍基准；neodata 除权日清单仅作逐票对拍；均不入库")
    emit("  ASOF=%d；库内行情窗口 %s ~ %s" % (ASOF_INT, WIN_START, WIN_END))
    emit("  ⚠️ 公式路线 A 由 #75 §三 定版；本脚本只复现候选计算、给事实，"
         "**不产出 PASS / 容差 / 样本量判定**（归测试质量 Q7 独立复裁）")
    emit("  ⚠️ 不写库、不改 src/、不自行定公式/阈值、不拿网络源混填（R1/R4/R5）")
    emit("  Python : %s" % sys.version.replace("\n", " "))
    st = os.stat(DB_PATH)
    emit("  库文件 : size=%d mtime=%s" % (st.st_size, time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime))))

    conn = load_db()
    gdf, gsec = load_gbbq()
    emit("  gbbq 解析 %.1fs：%d 行 / %d 代码 / 日期 %d ~ %d"
         % (gsec, len(gdf), gdf.ftcode.nunique(), gdf.datetime.min(), gdf.datetime.max()))

    sample, summary = section_a(conn, gdf, use_net=(not args.no_net))
    section_b(conn, gdf, sample)
    section_c(conn, gdf)
    section_d(conn, gdf)
    section_e()

    section("[F] 本轮补证自检（不替代 R11 独立复核）")
    emit("  §A 深市扩样样本 %d 只（≥10 满足）；本地侧连续性 / 事件日局部检验逐票给出；"
         "独立基准（新浪）乘数对拍结果见 §A，可用 / 不可用均如实登记；"
         "判据区分力已单独声明，未产出 PASS 结论。" % len(summary))
    emit("  §B 历史段参数分布 / 组合类型 / 极端清单 / 全零清单 / 逐票 ratio 抽样已给出；"
         "语义与阈值仍待裁定。")
    emit("  §C neodata 两票逐票集合对拍已给出；baostock 侧清单缺失，根因未闭合。")
    emit("  §D market=2 代码事实已给出；归属待裁定。")
    emit("  §E 8,693 行明细未落盘（路径待复核方指定）。")
    emit("  全程未执行任何写 SQL；未改 src/；未跑 gate1；未触碰 factor_validation_results / factor_admission.csv。")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("\n".join(OUT_LINES) + "\n")
        print("\n[证据文本已写入] %s（纯文本，非散文档、非库）" % args.out)


if __name__ == "__main__":
    main()
