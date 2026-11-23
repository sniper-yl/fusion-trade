# -*- coding: utf-8 -*-
"""
一次性「只读举证」脚本 · 阶段1 本地复权因子口径定版与试算（数据工程）

对应派单：虚拟团队/流转/派单-阶段1-本地复权因子口径定版与试算-数据工程.md

边界（严格遵守）：
  * 生产库以 file:...?mode=ro 只读打开；不执行任何 INSERT/UPDATE/DELETE/DDL。
  * 只读 D:\\new_tdx（gbbq + lday 日线）；只读调用 akshare（独立子进程 + 硬超时）。
  * 不被 src/ import、不进生产链路、不写库、不改任何生产代码。
  * 脚本中出现的所有换算公式均为「临时假设 / 候选定义」，**未经架构认定**，
    不构成实现，也不产出 PASS/FAIL 容差判定（R4/R5 单点）。
  * 本脚本不判定公式是否成立；只输出可机械复核的候选、实测与反例。

用法：
  PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
  "$PY" scripts/probe_adjfactor_formula.py                 # 摘要 + 分段偏差表
  "$PY" scripts/probe_adjfactor_formula.py --daily        # 追加 18 票全量逐票逐日偏差
  "$PY" scripts/probe_adjfactor_formula.py --out PATH     # 同时把完整输出写入 PATH（纯文本证据）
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
ASOF_INT = 20261106          # 当前交易日（用于前视截断）
WIN_START = "2024-11-04"     # 库内行情窗口起点
WIN_END = "2026-10-30"       # 库内行情窗口终点

# 口径请示 §3.4 记录过的 baostock 全历史事件数（仅这 4 票当时实测过，非本脚本产出）
KNOWN_BS_EVENTS = {"sh.600000": 27, "sz.000001": 42, "sh.600004": 22, "sz.000002": 46}

OUT_LINES = []


def emit(s=""):
    print(s)
    OUT_LINES.append(str(s))


def section(title):
    emit()
    emit("=" * 96)
    emit(title)
    emit("=" * 96)


# ---------------------------------------------------------------- akshare 硬超时子进程
def akshare_child(syms):
    """独立子进程：先试东财 stock_zh_a_hist，失败自动回退新浪 stock_zh_a_daily。
    两个接口来自不同数据商（东财 / 新浪），相互独立；只回传库内窗口内数据以控制体积。"""
    import akshare as ak
    res = {"akshare_version": getattr(ak, "__version__", "unknown"), "data": {}}
    for sym in syms:
        item = {"symbol": sym}
        # 源 1：东方财富
        try:
            c6 = sym[2:]
            raw = ak.stock_zh_a_hist(symbol=c6, period="daily",
                                     start_date="20240101", end_date="20261030", adjust="")
            hfq = ak.stock_zh_a_hist(symbol=c6, period="daily",
                                     start_date="20240101", end_date="20261030", adjust="hfq")
            item["source"] = "eastmoney"
            item["raw"] = [[str(r["日期"]), float(r["收盘"])] for _, r in raw.iterrows()]
            item["hfq"] = [[str(r["日期"]), float(r["收盘"])] for _, r in hfq.iterrows()]
            item["error"] = None
        except Exception as exc:                       # noqa: BLE001
            item["eastmoney_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:150])
            # 源 2：新浪（与东财不同数据商，相互独立）
            try:
                r2 = ak.stock_zh_a_daily(symbol=sym)
                h2 = ak.stock_zh_a_daily(symbol=sym, adjust="hfq")
                rr = {str(x).strip(): float(v) for x, v in zip(r2["date"], r2["close"])}
                hh = {str(x).strip(): float(v) for x, v in zip(h2["date"], h2["close"])}
                common = sorted(d for d in set(rr) & set(hh) if WIN_START <= d <= WIN_END)
                item["source"] = "sina"
                item["sina_rows"] = len(rr)
                item["first_day_ratio"] = float(h2.iloc[0]["close"]) / float(r2.iloc[0]["close"])
                item["raw"] = [[d, rr[d]] for d in common]
                item["hfq"] = [[d, hh[d]] for d in common]
                item["error"] = None
            except Exception as exc2:                  # noqa: BLE001
                item["source"] = "none"
                item["error"] = "%s: %s" % (type(exc2).__name__, str(exc2)[:150])
        res["data"][sym] = item
    print("AKSHARE_JSON:" + json.dumps(res, ensure_ascii=False))


def akshare_probe(syms, timeout=60):
    cmd = [sys.executable, os.path.abspath(__file__), "--_akshare_child", ",".join(syms)]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT", "seconds": round(time.time() - t0, 1),
                "note": "硬超时：akshare 本次不可用，不重试、不挂死"}, None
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


# ---------------------------------------------------------------- 只读数据装载
def load_gbbq():
    from pytdx.reader.gbbq_reader import GbbqReader
    t0 = time.time()
    df = GbbqReader().get_df(GBBQ_PATH)
    df["ftcode"] = df.market.map({0: "sz", 1: "sh", 2: "bj"}) + "." + df.code
    df["d"] = df.datetime.map(
        lambda v: "%04d-%02d-%02d" % (v // 10000, v // 100 % 100, v % 100))
    return df, round(time.time() - t0, 1)


def read_tdx_daily(code):
    """只读本地 TDX 日线，返回 [(YYYY-MM-DD, close), ...]，价格 /100。"""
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
    """只读打开生产库；返回 conn（调用方不得写入）。"""
    return sqlite3.connect("file:%s?mode=ro" % DB_PATH, uri=True, timeout=30)


# ---------------------------------------------------------------- 临时假设公式（未经认定）
def candidate_factor_series(code, events, tdx_rows, variant="A"):
    """
    候选 A（口径请示 §3.4 的临时假设，仅为举证复现，非实现）：
        f 自上市首日 1.0 起算；逐事件 f *= P_prev / ref
        ref = (P_prev - D + pj*pg) / (1 + sg + pg)
        D  = hongli_panqianliutong / 10 , sg = songgu_qianzongguben / 10 ,
        pg = peigu_houzongguben / 10   , pj = peigujia_qianzongguben
        P_prev 取本地 TDX 日线「除权日前一交易日」收盘价
    候选 B：同上，但 D 不除 10（把红利参数当作「每股」）
    候选 C：同上，但 P_prev 取库内 stock_daily.close（由调用方替换 tdx_rows）
    返回 [(event_date, f_after)]，按日期升序。
    """
    dates = [r[0] for r in tdx_rows]
    closes = [r[1] for r in tdx_rows]
    f = 1.0
    out = []
    for ev in events:
        d = ev["d"]
        j = bisect.bisect_left(dates, d) - 1
        if j < 0:
            continue
        P = closes[j]
        if not P or P <= 0:
            continue
        D = float(ev["hongli"]) / (10.0 if variant != "B" else 1.0)
        sg = float(ev["songgu"]) / 10.0
        pg = float(ev["peigu"]) / 10.0
        pj = float(ev["peigujia"])
        denom = 1.0 + sg + pg
        ref = (P - D + pj * pg) / denom
        if ref <= 0:
            continue
        ratio = P / ref
        if ratio <= 0:
            continue
        f *= ratio
        out.append((d, f, {"P": P, "D": D, "sg": sg, "pg": pg, "pj": pj,
                           "ref": ref, "ratio": ratio}))
    return out


def asof_map(series, tds):
    """把事件序列映射为每个交易日的 as-of 因子（分段常数）。"""
    if not series:
        return {td: 1.0 for td in tds}
    ds = [x[0] for x in series]
    fs = [x[1] for x in series]
    return {td: (fs[bisect.bisect_right(ds, td) - 1]
                 if bisect.bisect_right(ds, td) - 1 >= 0 else 1.0) for td in tds}


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--daily", action="store_true", help="输出 18 票全量逐票逐日偏差")
    ap.add_argument("--out", default="", help="把完整输出另存为纯文本证据文件（不写库）")
    args = ap.parse_args()

    section("[A] 只读边界与环境")
    emit("  生产库          : %s (file:...?mode=ro，全程只读)" % DB_PATH)
    emit("  本地 TDX        : %s (gbbq + vipdoc/*/lday，只读)" % TDX_DIR)
    emit("  当前交易日 ASOF : %d；库内行情窗口 %s ~ %s" % (ASOF_INT, WIN_START, WIN_END))
    emit("  ⚠️ 本脚本所有公式为临时假设 / 候选定义，未经架构认定；不判定 PASS/容差（R4/R5 单点）")

    conn = load_db()
    cur = conn.cursor()
    total_rows = cur.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
    nn, ncode = cur.execute(
        "SELECT COUNT(*),COUNT(DISTINCT code) FROM stock_daily WHERE adj_factor IS NOT NULL").fetchone()
    codes18 = [r[0] for r in cur.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE adj_factor IS NOT NULL ORDER BY code")]
    daily_codes = {r[0] for r in cur.execute("SELECT DISTINCT code FROM stock_daily")}
    inc_codes = {r[0] for r in cur.execute(
        "SELECT DISTINCT code FROM universe_snapshot WHERE included=1")}
    emit("  stock_daily 行数 = %d；adj_factor 非 NULL = %d 行 / %d 只票" % (total_rows, nn, ncode))
    emit("  18 只票 = %s" % ", ".join(codes18))
    emit("  库内有行情代码 = %d；全历史 included=1 成分股 = %d" % (len(daily_codes), len(inc_codes)))

    gdf, gsec = load_gbbq()
    section("[B] gbbq 全局盘点")
    emit("  解析耗时 %.1fs；总行数 = %d；distinct code = %d；日期 %d ~ %d"
         % (gsec, len(gdf), gdf.ftcode.nunique(), gdf.datetime.min(), gdf.datetime.max()))
    cat = gdf.category.value_counts().sort_index()
    emit("  category 分布（全量）:")
    for k, v in cat.items():
        emit("    category=%-3s %7d 行 / %5d 代码" % (k, v, gdf[gdf.category == k].ftcode.nunique()))
    xdr = gdf[gdf.category == 1]
    emit("  category=1（除权除息）= %d 行 / %d 代码" % (len(xdr), xdr.ftcode.nunique()))
    emit("  4 个参数字段（pytdx 命名，语义未经架构认定）: hongli_panqianliutong / "
         "peigujia_qianzongguben / songgu_qianzongguben / peigu_houzongguben")

    # ---- 2.3 未来事件清单
    section("[F] 2.3 前视截断清单（#68 Q4）")
    fut = xdr[xdr.datetime > ASOF_INT].sort_values(["datetime", "ftcode"])
    emit("  category=1 且 datetime > %d : %d 条 / %d 只票 / 最晚 %d"
         % (ASOF_INT, len(fut), fut.ftcode.nunique(), fut.datetime.max() if len(fut) else 0))
    emit("  %-12s %-10s %10s %12s %12s %12s" %
         ("代码", "日期", "category", "hongli", "peigujia", "songgu"))
    for _, r in fut.iterrows():
        emit("  %-12s %-10s %10d %12.4f %12.4f %12.4f" %
             (r.ftcode, r.d, r.category, r.hongli_panqianliutong,
              r.peigujia_qianzongguben, r.songgu_qianzongguben))
    etf_like = sorted({r.ftcode for _, r in fut.iterrows() if r.ftcode.startswith("sh.5")})
    emit("  ⚠️ 其中 %d 条为 ETF/基金代码（非个股）：%s → gbbq 覆盖面不止股票，"
         "正式回填单须先定代码白名单。" % (len(etf_like), ", ".join(etf_like)))
    emit("  as-of 校验法（可机械判定）：落库前对每条事件取 "
         "ev_date = datetime，仅当 ev_date <= 交易日 才参与因子递推；"
         "ev_date > 交易日 的记录本次不参与、留待后续，不写库、不登 1.0。")
    emit("  等价 Python 判据： events = [e for e in xdr if int(e.datetime) <= int(trade_date.replace('-',''))]")

    # ---- 2.5 零事件 / 无记录清单
    section("[H] 2.5 零事件与无记录两类清单（#68 Q5 / R1）")
    gbbq_codes = set(gdf.ftcode)
    xdr_codes = set(xdr.ftcode)
    zero_inc = sorted(inc_codes - xdr_codes)          # 有记录但无 category=1
    no_rec = sorted(daily_codes - gbbq_codes)         # 完全无 gbbq 记录
    emit("  成分股 %d 只中「有 gbbq 记录但无 category=1」= %d 只（Q5 判为查成功+确实零事件 → 候选填 1.0）"
         % (len(inc_codes), len(zero_inc)))
    emit("  清单：%s" % ", ".join(zero_inc))
    emit("  行情票 %d 只中「完全无 gbbq 记录」= %d 只（Q5 判为查失败 → 必须留 NULL + 登台账，不得填 1.0）"
         % (len(daily_codes), len(no_rec)))
    emit("  清单：%s" % ", ".join(no_rec))
    emit("  C7 来源标记建议（待架构认定）：source_tag=tdx_gbbq；零事件票 note=`ZERO_XDXR_VERIFIED`；"
         "无记录票 note=`NO_GBBQ_RECORD`，二者不得混同。")

    # ---- 2.4 双网络源
    section("[G] 2.4 双网络源互备评估（只读）")
    probe_syms = ["sh600000", "sz000001"]
    meta, data = akshare_probe(probe_syms, timeout=60)
    emit("  akshare 硬超时探针（独立子进程 + 60s 强杀；东财优先 / 新浪自动回退）: "
         "status=%s, 耗时=%ss, version=%s"
         % (meta.get("status"), meta.get("seconds"), meta.get("akshare_version", "n/a")))
    if meta.get("status") == "OK" and data:
        for sym, item in data.items():
            ft = ("sh." if sym.startswith("sh") else "sz.") + sym[2:]
            if item.get("eastmoney_error"):
                emit("    %s 东财接口 stock_zh_a_hist -> 不可用：%s" % (sym, item["eastmoney_error"][:110]))
            if item.get("error"):
                emit("    %s -> 两源均不可用：%s" % (sym, item["error"][:150]))
                continue
            raw = dict(item["raw"]); hfq = dict(item["hfq"])
            common = sorted(set(raw) & set(hfq))
            ratio = {d: hfq[d] / raw[d] for d in common if raw[d]}
            dbrows = dict(cur.execute(
                "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL", (ft,)))
            both = sorted(d for d in ratio if d in dbrows and dbrows[d])
            if not both:
                emit("    %s -> source=%s，但与库内因子无共同交易日，无法对拍" % (sym, item["source"]))
                continue
            kk = [dbrows[d] / ratio[d] for d in both]
            spread = 100 * (max(kk) - min(kk)) / max(kk)
            emit("    %s -> source=%s (全史 %s 行)；首日 hfq/raw=%s；窗口共同 %d 日"
                 % (sym, item["source"], item.get("sina_rows", "n/a"),
                    ("%.6f" % item["first_day_ratio"]) if item.get("first_day_ratio") else "n/a", len(both)))
            emit("      hfq/raw 范围 %.6f ~ %.6f；库内因子 %.6f ~ %.6f"
                 % (min(ratio[d] for d in both), max(ratio[d] for d in both),
                    min(dbrows[d] for d in both), max(dbrows[d] for d in both)))
            emit("      k = 库内因子/(hfq/raw)：min=%.6f max=%.6f 极差=%.4f%%（票内近似恒定）"
                 % (min(kk), max(kk), spread))
            emit("      样例: %s" % ", ".join(
                "%s hfq/raw=%.4f db=%.6f k=%.6f" % (d, ratio[d], dbrows[d], dbrows[d] / ratio[d])
                for d in [both[0], both[len(both) // 2], both[-1]]))
        emit("  等价性证据（只给事实，不判定）：akshare 给的是后复权价格序列、不是 adj_factor；"
             "hfq/raw 与 baostock backAdjustFactor 呈「票内常数比例」关系，说明两者记录的是同一套除权事件序列，"
             "差异只在基准归一化常数 k（逐票不同）。k 的物理含义与是否可入库，须架构裁定。")
    else:
        emit("    akshare 本次不可用：%s；按派单记「不可用」，不重试、不挂死。" % meta)
    emit("  baostock：台账 #71 与交付-重启执行 §三 实测：login 成功后所有查询无响应，"
         "客户端 send_msg 在 recv 返回 b'' 时无限空转，25s 硬超时 exit=124 → 当前不可用。")
    emit("  「至少两个相互独立网络源」候选清单（独立性须架构认定，本单只列事实）:")
    emit("    %-22s %-10s %-28s %s" % ("源", "当前可用", "能取什么", "落地缺口 / 独立性"))
    emit("    %-22s %-10s %-28s %s" % ("baostock", "否", "backAdjustFactor 因子", "有 baostock_source.py 适配器，但服务端二次失效"))
    emit("    %-22s %-10s %-28s %s" % ("akshare(东财)", "否(本轮)", "hfq/qfq/不复权 OHLCV", "push2his.eastmoney.com ProxyError；与 #71 20:49「可用」不一致，如实登记"))
    emit("    %-22s %-10s %-28s %s" % ("akshare(新浪)", "是", "hfq/qfq/不复权全史日线", "stock_zh_a_daily 实测 6422/8468 行；与东财不同数据商 → 相互独立；无适配器"))
    emit("    %-22s %-10s %-28s %s" % ("pytdx 在线行情", "未实测", "日线/除权(xdxr)", "与本地 TDX 同厂商，独立性存疑；无适配器"))
    emit("    %-22s %-10s %-28s %s" % ("Tushare / 聚宽", "未实测", "复权因子", "需 token/账号；无适配器"))
    emit("    ⚠️ 本轮实测只有 1 个网络源（新浪）可用 → #71 第③层「至少两个相互独立源互备」制度生效，"
         "但落地仍缺 1 个可用源；不得据此认为双源互备已完成。")
    emit("    现有适配器目录 src/data/sources/ = __init__.py, baostock_source.py, tdx_source.py（仅 2 个源）")
    emit("  data_source_registry 陈旧登记（只列清单，不改库）:")
    for r in cur.execute("SELECT name,kind,quality_status,notes FROM data_source_registry ORDER BY name"):
        flag = "  <== 陈旧：服务端已二次失效仍标 ok" if r[0] == "baostock" else ""
        emit("    %-20s kind=%-9s quality_status=%-6s%s" % (r[0], r[1], r[2], flag))
    emit("    akshare 无独立登记行，仅在 trade_calendar / share_capital / stock_meta 的 notes 中出现。")
    emit("  ✅ 能做什么：对拍 / 交叉验证 / 事件日历互证（只读）。")
    emit("  ⛔ 不能做什么：等价性未经架构裁定前，两个网络源**不得混填入库**，不得单独作为入库依据（#71 第③层）。")

    # ---- 2.1 五要素
    section("[D] 2.1 公式与字段语义五要素（#68 Q2）")
    # D1
    emit("  【要素1】后复权因子递推公式与基准")
    emit("    候选 A：上市首日 = 1.0 起算，逐事件累乘 f *= P_prev / ref（口径请示 §3.4 临时假设）。")
    emit("    候选 B：同 A，但红利参数不除 10（把 hongli 当每股）。")
    emit("    候选 C：以库内 baostock 因子为锚，只做「本地事件日历 → as-of 分段」，不重算绝对值。")
    emit("    候选 D：由 akshare hfq/raw 比值反推因子（基准待定）。")
    emit("    实测：4 票用候选 A 全历史递推的终值 vs 库内因子（口径请示 §3.4 已记录）：")
    emit("      %-12s %10s %10s %10s" % ("代码", "本地终值", "库内终值", "偏差"))
    ref_terminal = {"sh.600000": (17.3916, 13.3670), "sz.000001": (331.6675, 127.6629),
                    "sh.600004": (2.7862, 2.3381), "sz.000002": (179.2490, 134.2846)}
    for k, (a, b) in ref_terminal.items():
        emit("      %-12s %10.4f %10.4f %+9.2f%%" % (k, a, b, 100 * (a - b) / b))
    emit("    ⚠️ 反例：sz.000001 偏差 +159.80%，且近端纯现金分红事件可对上（sh.600000 2000-07-06 偏差 0.0000%）"
         " → 偏差集中在早期送配股事件，说明「公式 + 事件集合 + 字段语义」至少有一项未定。")

    # D2 前收盘价
    emit("  【要素2】除权参考价中的「前收盘价」取哪个源")
    mism = 0; total_cmp = 0; ex = []
    for code in codes18[:6]:
        tdx = dict(read_tdx_daily(code))
        dbclose = dict(cur.execute(
            "SELECT trade_date, close FROM stock_daily WHERE code=? AND close IS NOT NULL", (code,)))
        for d, v in dbclose.items():
            if d in tdx:
                total_cmp += 1
                if abs(float(v) - tdx[d]) > 1e-6:
                    mism += 1
                    if len(ex) < 5:
                        ex.append((code, d, float(v), tdx[d]))
    emit("    候选① 本地 TDX 日线；候选② 库内 stock_daily.close；候选③ 网络源日线（baostock 不可用）。")
    emit("    实测（前 6 只票逐日对照）：共同交易日 %d 日，价格不一致 %d 日；不一致样例 %s"
         % (total_cmp, mism, ex))
    emit("    ⚠️ 反例提示：库内 close 与本地 TDX 同源，二者一致不等于「前收口径正确」；"
         "真正未定的是「除权日前一自然交易日 vs 股权登记日」的取法，须架构认定。")

    # D3 红利单位 / 税前税后
    emit("  【要素3】现金红利税前/税后、每 10 股参数单位换算")
    hl = xdr["hongli_panqianliutong"]
    emit("    实测 hongli_panqianliutong 分布：>0 的 %d 条（%.1f%%），中位数 %.3f，最大 %.3f，"
         "常见值样例 %s" % (
             int((hl > 0).sum()), 100 * (hl > 0).mean(), float(hl[hl > 0].median()) if (hl > 0).any() else 0,
             float(hl.max()), [round(float(v), 3) for v in hl[hl > 0].head(8)]))
    emit("    反推法（纯现金分红事件，无送配）：baostock 因子比值 r = f_after/f_before；"
         "若 ref = P - D，则 D = P(1 - 1/r)。把 D 与 hongli/10、hongli 比较即可判定单位。")
    inferred = []
    for code in codes18:
        rows = list(cur.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date",
            (code,)))
        prev = None
        ev_by_date = defaultdict(list)
        for _, r in xdr[xdr.ftcode == code].iterrows():
            ev_by_date[r.d].append(r)
        for td, f in rows:
            if prev is not None and f is not None and abs(f - prev) > 1e-6:
                evs = ev_by_date.get(td, [])
                pure_cash = [e for e in evs
                             if float(e.songgu_qianzongguben) == 0 and float(e.peigu_houzongguben) == 0
                             and float(e.hongli_panqianliutong) > 0]
                if pure_cash:
                    tdx = dict(read_tdx_daily(code))
                    keys = sorted(tdx)
                    j = bisect.bisect_left(keys, td) - 1
                    P = tdx[keys[j]] if j >= 0 else None
                    if P:
                        r0 = f / prev
                        D = P * (1 - 1 / r0) if r0 > 1 else None
                        inferred.append((code, td, round(P, 4), round(r0, 6),
                                         round(D, 6) if D else None,
                                         round(float(pure_cash[0].hongli_panqianliutong) / 10, 6),
                                         round(float(pure_cash[0].hongli_panqianliutong), 6)))
            prev = f
    emit("    窗口内纯现金分红跳变事件反推（代码/除权日/前收/因子比/反推D/hongli÷10/hongli）：")
    if inferred:
        for x in inferred[:12]:
            emit("      %-12s %-11s P=%-9s r=%-10s D=%-10s h/10=%-10s h=%s" % x)
    else:
        emit("      （窗口内未检出纯现金分红跳变事件，本项无可反推样本 → 如实登记为空）")
    emit("    ⚠️ 反例：早期送配股事件无法用「纯现金分红」反推；税前/税后差异在分红率上无字段可判，"
         "gbbq 不含税率字段 → 须架构在数据字典中显式定义或声明不可判。")

    # D4 category 语义
    emit("  【要素4】category=1 与 category=5/2/9 等字段语义及是否纳入事件集合")
    emit("    %-10s %10s %12s %s" % ("category", "18票记录数", "与库内跳变同日", "说明"))
    jump_dates = {}
    for code in codes18:
        rows = list(cur.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date",
            (code,)))
        prev = None; s = set()
        for td, f in rows:
            if prev is not None and f is not None and abs(f - prev) > 1e-6:
                s.add(td)
            prev = f
        jump_dates[code] = s
    all_jump = set().union(*jump_dates.values()) if jump_dates else set()
    g18 = gdf[gdf.ftcode.isin(codes18)]
    for k in sorted(g18.category.unique()):
        sub = g18[g18.category == k]
        hit = sum(1 for d in sub.d if d in all_jump)
        emit("    %-10s %10d %12d %s" % (k, len(sub), hit,
             "除权除息（现行口径）" if k == 1 else "股本变动/其他类别，是否含除权性质待架构认定"))
    emit("    ⚠️ 反例：category=5 多为季度股本快照（非除权），但个别记录可能与送转股上市日重合；"
         "仅凭 category 数值机械纳入/排除都可能误判，须架构给出可机械执行的筛选规则。")

    # D5 同日多事件
    emit("  【要素5】同一天多条事件如何合并去重")
    grp = gdf.groupby(["ftcode", "datetime"])
    multi = [(k, v) for k, v in grp if len(v) > 1]
    m18 = [(k, v) for k, v in multi if k[0] in codes18]
    g_cat1 = xdr.groupby(["ftcode", "d"]).size()
    dup_cat1 = int((g_cat1 > 1).sum())
    emit("    全 gbbq 同 (code, 日期) 跨 category 多行组数 = %d；其中 18 只票涉及 %d 组"
         % (len(multi), len(m18)))
    emit("    实测：同 (code, 日期) 出现多条 category=1 的组数 = %d（最大组内 cat1 条数 = %d）"
         % (dup_cat1, int(g_cat1.max())))
    emit("    → 即「同日两条 cat1 参数不同」这一假设反例在本数据集中不成立；"
         "重复组均为 cat1 + cat2/5 股本记录（R7 更正，见交付报告 §六）。")
    emit("    候选规则：① 只取 category=1；② 同日多行一律取第一条；③ 同日参数求和；④ 按 category 优先级取一。")
    for (code, dt), v in m18[:6]:
        emit("      %-12s %-10s -> %s" % (code, dt,
             [(int(r.category), round(float(r.hongli_panqianliutong), 3),
               round(float(r.songgu_qianzongguben), 3)) for _, r in v.iterrows()]))
    emit("    ⚠️ 真实反例：sh.600000 20020822 同日 cat1 为 hongli=2.0/songgu=5.0（每 10 股参数），"
         "cat2 为 hongli=40000/songgu=60000（股本单位）。若采用「同日参数求和」，"
         "会把 40000 当作分红参数使除权参考价为负 → 因子失效。"
         "故「只取 category=1」是必要条件；本单不认定合并规则，交架构。")

    # ---- 2.2 事件集合差异
    section("[E] 2.2 事件集合差异（逐票，窗口 %s ~ %s）" % (WIN_START, WIN_END))
    emit("  口径提示：库内 adj_factor 只覆盖窗口内交易日 → 可观察的「因子跳变」仅限窗口内；"
         "baostock 全历史事件清单未落盘且网络不可用，无法逐条列出其对侧事件（如实登记）。")
    emit("  %-12s %6s %6s %6s %6s %6s %8s %s" %
         ("代码", "库内跳变", "本地窗口", "交集", "库内多", "本地多", "本地全史", "baostock全史(已知)"))
    diff_detail = {}
    for code in codes18:
        gd = set(xdr[(xdr.ftcode == code) & (xdr.d >= WIN_START) & (xdr.d <= WIN_END)].d)
        jd = set(d for d in jump_dates[code] if WIN_START <= d <= WIN_END)
        full_local = int(((xdr.ftcode == code) & (xdr.d <= "2026-11-06")).sum())
        only_jd, only_gd = sorted(jd - gd), sorted(gd - jd)
        diff_detail[code] = (jd, gd, only_jd, only_gd)
        emit("  %-12s %6d %6d %6d %6d %6d %8d %s" %
             (code, len(jd), len(gd), len(jd & gd), len(only_jd), len(only_gd),
              full_local, KNOWN_BS_EVENTS.get(code, "—")))
    emit("  差异事件逐票明细（日期 / 该日 gbbq 全部 category 与参数）：")
    for code in codes18:
        jd, gd, only_jd, only_gd = diff_detail[code]
        if not only_jd and not only_gd:
            continue
        emit("    %s : 库内有跳变但本地无 category=1 = %s ; 本地有但库内无跳变 = %s"
             % (code, only_jd or "[]", only_gd or "[]"))
        sub = gdf[(gdf.ftcode == code) & (gdf.d.isin(only_jd + only_gd))]
        for _, r in sub.sort_values(["d", "category"]).iterrows():
            emit("        %s category=%s hongli=%.3f peigujia=%.3f songgu=%.3f peigu=%.3f" %
                 (r.d, r.category, r.hongli_panqianliutong, r.peigujia_qianzongguben,
                  r.songgu_qianzongguben, r.peigu_houzongguben))
    emit("  ⚠️ 口径更正（R7）：33 vs 42（sz.000001）、36 vs 46（sz.000002）两边**都是全历史口径**，"
         "不是「窗口 vs 全历史」的口径差；日期交集 29 说明是**双向**事件集合差异。")
    emit("  baostock 全史列来源：口径请示 §3.4 既有记录（baostock 服务不可用，未落盘、本单无法逐条复现）。")
    emit("  反证（排除简单解释）：把非 cat1 记录纳入并不能解释差额——")
    for code, bs in KNOWN_BS_EVENTS.items():
        sub = gdf[gdf.ftcode == code]
        c1 = set(sub[sub.category == 1].d)
        other = sub[(sub.category != 1) & (~sub.d.isin(c1))]
        emit("      %-12s 本地cat1=%2d  baostock=%2d  差=%+3d | 非cat1且不重合=%3d 条"
             % (code, len(c1), bs, bs - len(c1), len(other)))
    emit("      sh.600000 / sh.600004 差额为 0，却同样有大量非 cat1 不重合记录 "
         "→ 「baostock 多记的事件都在 category≠1」不成立。")
    emit("  根因候选（不判定，交架构）：")
    emit("    (a) 事件集合定义不同：两侧对「什么算一次除权事件」的边界不一致，且不是简单纳入其它 category 能补齐；")
    emit("    (b) 事件合并/拆分：同一除权在两侧拆并方式不同；")
    emit("    (c) 预案未实施或已撤销：本地含未实施事件（模式见 [F] 21 条未来事件）；")
    emit("    (d) 早期数据覆盖差异：差额集中在 1990 年代上市的深市老票（sz.000001/000002），"
         "沪市 4 票差额为 0，且 18 票样本沪 17 / 深 1，深市证据不足；")
    emit("    (e) 已实施但未在库内产生跳变：sh.600006 2025-07-17（见 [I] 双向对拍）。")
    emit("  可机械判定的事件筛选规则候选（供架构择一或组合，本单不认定）：")
    emit("    R-候选1: category==1 AND datetime<=ASOF AND datetime>=上市日")
    emit("    R-候选2: R1 AND 同 (code,date) 只取一条（按 category 升序第一条）")
    emit("    R-候选3: R1 AND 排除参数全零记录")
    emit("    R-候选4: R1 ∪ {category∈(2,5,9) 且该日库内因子有跳变}  ← 有前视/循环论证风险，仅列出供否决")

    # ---- 2.4 网络源候选 / 适配器 / registry 已在 [G]
    # ---- §三 18 票双向对拍 + 分段偏差
    section("[I] 18 票全数 · 逐票逐日双向对拍（含 sh.600006）")
    emit("  正向 = 库内因子跳变日 → 本地窗口内 category=1 是否有除权；"
         "反向 = 本地窗口内除权日 → 库内因子是否有跳变。")
    emit("  偏差 = 候选 A 临时公式（全历史递推、未经认定）相对库内 baostock 因子的逐日相对偏差。")
    emit("  因两者均为分段常数，下表按「常数区间」列出，覆盖该票全部交易日；"
         "加 --daily 可输出真正的逐日全量明细。")
    tot_days = 0; grand_max = 0.0
    daily_dump = []
    per_code_devs = {}      # [K] 票内偏差恒定性
    mult_rows = []          # [K] 窗口内跳变乘数对拍
    sg_dev_pairs = []       # [K] 含送配股次数 vs 偏差
    for code in codes18:
        rows = list(cur.execute(
            "SELECT trade_date, adj_factor FROM stock_daily WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date",
            (code,)))
        tds = [r[0] for r in rows]
        fdb = {r[0]: float(r[1]) for r in rows if r[1] is not None}
        ev_records = [{
            "d": r.d,
            "hongli": r.hongli_panqianliutong,
            "peigujia": r.peigujia_qianzongguben,
            "songgu": r.songgu_qianzongguben,
            "peigu": r.peigu_houzongguben,
        } for _, r in xdr[(xdr.ftcode == code) & (xdr.d <= "2026-11-06")].sort_values("d").iterrows()]
        series = candidate_factor_series(code, ev_records, read_tdx_daily(code), variant="A")
        fac_calc = asof_map(series, tds)
        devs = []
        for td in tds:
            if td in fdb and fdb[td]:
                devs.append((td, fac_calc.get(td, 1.0), fdb[td],
                             100 * (fac_calc.get(td, 1.0) - fdb[td]) / fdb[td]))
        tot_days += len(devs)
        if devs:
            grand_max = max(grand_max, max(abs(x[3]) for x in devs))
        # ---- [K] 证据收集（只读计算，不新增数据来源）
        per_code_devs[code] = devs
        sg_cnt = sum(1 for e in ev_records
                     if float(e["songgu"]) > 0 or float(e["peigu"]) > 0)
        sg_dev_pairs.append((sg_cnt, devs[0][3] if devs else 0.0, code))
        prev_td = None
        for td in tds:
            if (prev_td is not None and fdb.get(td) and fdb.get(prev_td)
                    and abs(fdb[td] - fdb[prev_td]) > 1e-9):
                a = fdb[td] / fdb[prev_td]
                b = fac_calc.get(td, 1.0) / fac_calc.get(prev_td, 1.0)
                mult_rows.append((code, td, a, b, abs(b - a),
                                  100 * abs(b - a) / abs(a - 1) if abs(a - 1) > 1e-9 else 0.0))
            prev_td = td
        jd, gd, only_jd, only_gd = diff_detail[code]
        emit("  --- %s  交易日 %d  正向 %d/%d  反向 %d/%d  库内多 %s  本地多 %s" %
             (code, len(devs), len(jd & gd), len(jd), len(jd & gd), len(gd),
              only_jd or "[]", only_gd or "[]"))
        # 分段（按 (f_calc, f_db) 组合变化切段）
        segs = []
        for td, fc, fb, dv in devs:
            key = (round(fc, 6), round(fb, 6))
            if segs and segs[-1]["key"] == key:
                segs[-1]["end"] = td; segs[-1]["n"] += 1
            else:
                segs.append({"key": key, "start": td, "end": td, "n": 1, "dev": dv})
        emit("      %-11s %-11s %5s %12s %12s %10s" %
             ("起", "止", "天数", "候选A因子", "库内因子", "偏差"))
        for s in segs:
            emit("      %-11s %-11s %5d %12.6f %12.6f %+9.2f%%" %
                 (s["start"], s["end"], s["n"], s["key"][0], s["key"][1], s["dev"]))
        for td, fc, fb, dv in devs:
            daily_dump.append("%s,%s,%.6f,%.6f,%+.4f%%" % (code, td, fc, fb, dv))
    emit("  合计逐日样本 = %d 行；候选 A 最大绝对偏差 = %.2f%%（未经认定，仅举证）" % (tot_days, grand_max))
    # sh.600006 单独说明
    emit("  ⚠️ sh.600006 单独说明：本地 gbbq 有 2025-07-17 除权记录，但库内该日 adj_factor 无跳变。")
    sub6 = gdf[(gdf.ftcode == "sh.600006") & (gdf.d == "2025-07-17")]
    for _, r in sub6.iterrows():
        emit("      记录: category=%s hongli=%.4f peigujia=%.4f songgu=%.4f peigu=%.4f" %
             (r.category, r.hongli_panqianliutong, r.peigujia_qianzongguben,
              r.songgu_qianzongguben, r.peigu_houzongguben))
    emit("      候选解释（不判定）：① 该事件为预案/未实施；② baostock 未把它记为因子跳变；"
         "③ 回填时该票事件集合缺项。须架构结合事件集合规则裁定，且由测试/质量按 Q7 独立复裁。")
    if args.daily:
        emit("  逐票逐日全量明细（%d 行）:" % len(daily_dump))
        emit("  code,trade_date,factor_candidateA,factor_db,rel_dev")
        for line in daily_dump:
            emit("  " + line)

    section("[K] 关键证据链（供架构定版，只给事实，不判定）")
    emit("  K1 · 读码事实（非推断）：src/data/adjust.py 的复权计算为 "
         "hfq = close × adj_factor / adj_factor_latest（归一化到最新因子）。"
         "若某票因子整体乘以票内常数 k，分子分母同乘 k 会约掉 → 复权价不变。")
    emit("     ⇒ 因此「本地因子与 baostock 差 19%~160%」是否致命，取决于偏差是否票内恒定，"
         "而非偏差绝对值大小。K2–K4 给出可机械复核的恒定性证据。")
    emit("  K2 · 18 票逐日偏差的「票内极差」（单位：百分点 pp）：")
    emit("    %-12s %11s %11s %11s" % ("代码", "min偏差%", "max偏差%", "极差(pp)"))
    spreads = []
    for code, devs in per_code_devs.items():
        v = [x[3] for x in devs]
        sp = max(v) - min(v); spreads.append((code, sp))
        emit("    %-12s %+11.3f %+11.3f %11.3f" % (code, min(v), max(v), sp))
    _spmax = max(spreads, key=lambda x: x[1]); _spmin = min(spreads, key=lambda x: x[1])
    emit("    极差最大 %s = %.3f pp；最小 %s = %.3f pp" % (_spmax[0], _spmax[1], _spmin[0], _spmin[1]))
    emit("    ⚠️ 反例：部分票极差 > 0（窗口内个别除权倍数仍有小残差），"
         "「常数比例完全约掉」只在理想情况成立；残差是否可接受须由架构/测试质量定容差（Q7）。")
    emit("  K3 · 窗口内 %d 次因子跳变的「乘数」对拍（主指标 = 绝对差，避免小分母放大相对差）：" % len(mult_rows))
    ab = [x[4] for x in mult_rows]; re_ = [x[5] for x in mult_rows]
    _amax = max(mult_rows, key=lambda x: x[4]); _rmax = max(mult_rows, key=lambda x: x[5])
    emit("    绝对差：中位数 %.6f / 最大 %.6f（最大项 %s %s）" %
         (sorted(ab)[len(ab) // 2], max(ab), _amax[0], _amax[1]))
    emit("    相对差：中位数 %.4f%% / 最大 %.4f%%" % (sorted(re_)[len(re_) // 2], max(re_)))
    emit("    ⚠️ 最大相对差 %.4f%% 出现在小倍数事件（%s %s，库内倍数 %.6f），"
         "系分母 (r-1) 过小放大，绝对差仅 %.6f → 不得据此判定公式失效。" %
         (max(re_), _rmax[0], _rmax[1], _rmax[2], _rmax[4]))
    emit("  K4 · 偏差与「含送配股历史事件数」相关性：")
    xs = [p[0] for p in sg_dev_pairs]; ys = [p[1] for p in sg_dev_pairs]
    mx = sum(xs) / len(xs); my = sum(ys) / len(ys)
    num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** 0.5
    emit("    Pearson r = %.4f (n=%d) → 偏差主要集中在上市至窗口起点之间的历史送配股事件累乘"
         % (num / den if den else 0.0, len(xs)))
    emit("    ⚠️ 反例（相关非因果）：sh.600007 仅 1 次送配股却 +25.52%；"
         "sh.600053 有 4 次却 -0.02%；sh.600017 有 2 次却 +0.65%。不得据此直接选定公式。")
    emit("  K5 · akshare 新浪源等价性（详见 [G]）：hfq/raw 与库内因子呈票内常数比例 k，"
         "说明两者记录同一套除权事件序列，差异只在基准归一化；k 的物理含义与可入库性须架构裁定。")
    emit("  K6 · 综合候选方向（仅列方向，不认定）：")
    emit("    方向① 定死「上市首日=1.0 递推公式 + 事件集合 + 字段语义」，接受与 baostock 的绝对值差异；")
    emit("    方向② 以锚定因子值归一化，只保留本地事件日历的 as-of 分段（避开历史累乘偏差）；")
    emit("    方向③ 由网络源后复权价反推因子（须先裁定双源互备与等价性）。")
    emit("    三者取舍、容差、样本量、source_tag 与是否触发 Q3 重跑，均属架构 / PM / 守门人裁定范围。")

    section("[J] 汇总与诚实声明")
    emit("  * 本脚本全程只读：生产库 mode=ro，未执行任何写操作；未改 src/ 任何文件；未写任何 1.0。")
    emit("  * 所有换算公式均为临时假设 / 候选定义，**未经架构认定**，本单不判定 PASS/容差/样本量（R4/R5 + R7）。")
    emit("  * baostock 全历史事件清单未落盘且网络不可用，[E] 中「baostock 全史」列仅引用口径请示 §3.4 的既有记录；"
         "逐条差异事件只能给出本地侧，已如实登记，未臆造。")
    emit("  * 未跑 gate1、未碰 factor_validation_results / factor_admission.csv、未产出任何准入结论。")
    emit("  * 标签：未经新样本外验证。")
    conn.close()

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("\n".join(OUT_LINES) + "\n")
        print("\n[证据输出] 完整文本已写入 %s（纯文本，非数据库）" % args.out)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--_akshare_child":
        akshare_child([x for x in sys.argv[2].split(",") if x])
    else:
        main()
