# -*- coding: utf-8 -*-
"""DS-DE-122 · 抽查机制制度化月度自动告警作业（iFinD 唯一独立抽查源 · NeoData 已裁撤）

依据：
  - 裁定-SL-220 §四/§五：SL-DE-116 NeoData 抽查 FAIL 裁撤；抽查源统一为 iFinD 唯一独立源（A 类独立）
  - 裁定-SL-AR-021 Q2：NeoData market_cap 疑同源仅 B 类可用；iFinD 同花顺自有 A 类独立成立（并发受限仅抽样）
  - 需求规格-SL-214 §三 R1~R6/§四 V1~V8：月度 1 次、Windows 任务计划程序、留痕 run_/audit_/error_、
    阈值 0.1% 硬编码、禁造数 NOT_RUN、mode=ro 只读、禁写"双源交叉验证通过"（PM-088）
  - SL-QA-048 L-1/L-2/L-4 教训：不得硬编码外部源快照、不得口径混同（iFinD 登记口径 vs 本地登记口径）、
    iFinD 为唯一增量价值抽查源

本作业范围（流通市值 DA-CMN-06 抽查项）：
  主源＝本地 share_capital.circulating_shares（登记口径，≤trade_date 最近时点对齐）× stock_daily.close
  抽查源＝iFinD MCP get_security_indicators（流通股合计=登记口径含限售、收盘价、as-of 日期打点）
  选样＝当期 universe_snapshot，流通市值升序三等分，各档等距取 4 只＝12 只（与 SL-DE-116 v2 同口径）
  阈值 0.1%（rel>0.001 → AUDIT 留痕）；缺失/不可用 → NOT_RUN 如实（R1 禁造数）

⚠️ NeoData 裁撤声明：本脚本不含 mcp__neodata__market_cap 调用、不含 NeoData 硬编码 dict、
  不含任何 NeoData 配置/调度。NeoData 凭证文件（config/neodata_connector.json）本脚本不引用。

iFinD 独立进程凭证（V4 模式，承 DS-DE-116/DS-DE-119 教训）：
  config/ifind_connector.json（三级加载：config_file → 环境变量 IFIND_MCP_* → FATAL exit 2）
  凭证值不落日志；脚本由 Windows 任务计划程序（SYSTEM）/裸 python 拉起均可运行。

交易日校验（承 DS-DE-118 稳健口径）：周末 weekday≥5 硬跳过；trade_calendar 查询，缺行仅告警不误跳。

留痕（SL-214 R3）：
  成功  data/dsde122/run_<YYYYMMDD_HHMMSS>.json      （含 trace_id/timestamp/source_tag/逐标的 diff/计数）
  AUDIT data/dsde122/audit_<YYYYMMDD_HHMMSS>.json     （差异标的：本地值/iFinD 值/rel/复核方向）
  失败  data/dsde122/error_<YYYYMMDD_HHMMSS>.json     （含 stack_trace，不写生产库）
"""
import json, os, sys, time, sqlite3, urllib.request, urllib.error, traceback
from pathlib import Path
from datetime import datetime, date

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
# DS-DE-145 R-6：计划任务以 python scripts/xxx.py 启动时 sys.path[0]=scripts/，
# 不含项目根目录 → from src.gateway_discover import 会 ModuleNotFoundError。
# 补同款兜底（与 dsde116_live_sampler.py L46 一致）。
sys.path.insert(0, str(ROOT))
DB = "file:data/fusiontrader.db?mode=ro"   # R6：只读生产库，不写任何业务表
CFG = ROOT / "config" / "ifind_connector.json"
WORK = ROOT / "data" / "dsde122"
FLAG_THRESH = 0.001        # 0.1% 硬编码（SL-214 R5），不放宽
SAMPLES_PER_TIER = 4       # 三等分各 4 只 = 12 只（SL-DE-116 v2 同口径）
SOURCE_TAG = "ifind_mcp_get_security_indicators"
IFIND_MARKET = "A股"
CONCURRENCY_NOTE = "iFinD 并发限制（免费 2/秒）：单次查询主体数与指标数均 ≤5，12 只拆 3 批、批间间隔 1s"


def load_ifind_creds():
    """DS-DE-139 块A 根治：动态发现 iFinD 网关地址（① CODEBUDDY_MCP_CONFIG ② 端口扫描 ③ config 回退）。
    不再写死端口，根治会话重启端口漂移导致 WinError 10061 的问题。
    """
    from src.gateway_discover import load_connector_config
    url, headers, source = load_connector_config("ifind")
    if url and headers:
        return url, headers, source
    print("FATAL: iFinD 网关发现失败（CODEBUDDY_MCP_CONFIG 无、端口扫描无命中、config 文件无效）", file=sys.stderr)
    sys.exit(2)


def ifind_call(url, headers, query, batch_idx, timeout=90):
    """iFinD get_security_indicators 独立进程 jsonrpc 调用。返回 (dict|None, ms)。"""
    payload = {"jsonrpc": "2.0", "id": 100 + batch_idx, "method": "tools/call",
               "params": {"name": "get_security_indicators",
                          "arguments": {"market": IFIND_MARKET, "query": query}}}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                 headers={**headers, "Content-Type": "application/json"},
                                 method="POST")
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    t0 = time.time()
    try:
        resp = op.open(req, timeout=timeout)
        ms = int((time.time() - t0) * 1000)
        body = resp.read().decode("utf-8", "replace")
        try:
            js = json.loads(body)
            if "error" in js:
                return {"ok": False, "err": js["error"]}, ms
            content = (js.get("result") or {}).get("content") or []
            data_js, answer, meta = {}, None, {}
            for c in content:
                if isinstance(c, dict) and c.get("type") == "text":
                    try:
                        inner = json.loads(c.get("text") or "")
                        data_js = inner.get("data") or {}
                        answer = data_js.get("answer")
                        meta = data_js.get("indicators_params") or {}
                    except Exception:
                        pass
                    break
            if answer is None:
                answer = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
            if not answer:
                return {"ok": False, "err": "empty_answer"}, ms
            return {"ok": True, "answer": answer, "meta": meta}, ms
        except Exception:
            return {"ok": False, "err": f"parse_fail:{body[:200]}"}, ms
    except Exception as e:
        return {"ok": False, "err": f"{type(e).__name__}:{str(e)[:150]}"}, int((time.time() - t0) * 1000)


def parse_ifind_answer(answer, codes):
    """解析 iFinD 表格 answer → {code: {float_shares, close, as_of}}。
    列序两种形态（iFinD 返回不定）：|代码|简称|收盘价|股本| 或 |代码|简称|日期|收盘价|股本|。
    按表头定位 收盘价/流通股合计 列；禁造数：解析失败 → 空 → NOT_RUN。"""
    out = {}
    if not answer:
        return out
    import re
    lines = [l for l in str(answer).splitlines() if l.strip()]
    if not lines:
        return out
    hdr = [h.strip() for h in lines[0].strip().strip("|").split("|")]

    def find_col(*kw):
        for i, h in enumerate(hdr):
            if all(k in h for k in kw):
                return i
        return None

    ci_close = find_col("收盘价")
    ci_shares = find_col("流通股")
    ci_date = find_col("日期")
    ci_name = find_col("简称")
    # 表头可识别：收盘价+股本列均存在；否则列序回退（收盘价=第2数据列、股本=第3数据列）
    if ci_close is None or ci_shares is None:
        if len(hdr) >= 4:
            ci_close, ci_shares = 2, 3
        else:
            return out  # 结构不可识别 → NOT_RUN
    num_of = lambda c: c.split(".")[1]
    for line in lines[1:]:
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(cells) < 4 or set(cells[0]) & set("-"):
            continue
        m = re.search(r"\d{6}", cells[0])
        if not m:
            continue
        num = m.group(0)
        norm = next((c for c in codes if num_of(c) == num), None)
        if norm is None:
            continue
        try:
            close = float(re.sub(r"[^0-9.]", "", cells[ci_close]) or 0)
            shares = float(re.sub(r"[^0-9.]", "", cells[ci_shares]) or 0)
        except Exception:
            continue
        if "亿" in cells[ci_shares]:
            shares *= 1e8
        elif "万" in cells[ci_shares]:
            shares *= 1e4
        as_of = cells[ci_date] if ci_date is not None and re.match(r"^\d{8}$", cells[ci_date]) else None
        out[norm] = {"float_shares": shares, "close": close,
                     "name": cells[ci_name] if ci_name is not None else None, "as_of": as_of}
    return out


def is_trading_day(con, d):
    """DS-DE-118 稳健口径：周末硬跳过；trade_calendar 查询，缺行仅告警不误跳。"""
    wd = d.weekday()
    if wd >= 5:
        return False, "weekend", None
    r = con.execute("SELECT 1 FROM trade_calendar WHERE trade_date=?", (d.isoformat(),)).fetchone()
    if r:
        return True, "in_calendar", None
    return True, "WARN_trade_calendar_row_missing", d.isoformat()


def sample_tiers(cur):
    """当期交易池（universe_snapshot included=1 · rebalance_date 最新期 × daily_market_cap 最新交易日），
    流通市值升序三等分，各档等距取 4 只＝12 只（SL-DE-116 v2 同口径·确定性非随机）。
    universe_snapshot 无 name 列，名称以 iFinD 返回为准（缺失不造数）。"""
    d = cur.execute("SELECT MAX(trade_date) FROM daily_market_cap").fetchone()[0]
    latest = cur.execute("SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1").fetchone()[0]
    rows = cur.execute(
        "SELECT p.code, m.circulating_mv FROM universe_snapshot p "
        "JOIN daily_market_cap m ON m.code=p.code AND m.trade_date=? "
        "WHERE p.rebalance_date=? AND p.included=1 AND m.circulating_mv IS NOT NULL AND m.circulating_mv>0 "
        "ORDER BY m.circulating_mv", (d, latest)).fetchall()
    n = len(rows)
    picked, seen = [], set()
    for ti in range(3):
        seg = rows[ti * n // 3:(ti + 1) * n // 3]
        step = max(1, len(seg) // 4)
        c = 0
        for i in range(0, len(seg), step):
            code, mv = seg[i]
            if code in seen:
                continue
            seen.add(code)
            picked.append((code, mv))
            c += 1
            if c >= SAMPLES_PER_TIER:
                break
    return picked, latest, n


def local_circ_shares(con, code, as_of):
    """本地 share_capital.circulating_shares（登记口径）：≤as_of 最近时点。"""
    r = con.execute(
        "SELECT circulating_shares, change_date FROM share_capital WHERE code=? AND change_date<=? "
        "AND circulating_shares IS NOT NULL ORDER BY change_date DESC LIMIT 1", (code, as_of)).fetchone()
    return r


def main():
    ts_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    trace_id = f"dsde122-{ts_str}"
    WORK.mkdir(parents=True, exist_ok=True)
    as_of = date.today().isoformat()

    def fail(err_kind, detail, tb=""):
        p = WORK / f"error_{ts_str}.json"
        p.write_text(json.dumps({"trace_id": trace_id, "ts": ts_str, "kind": err_kind,
                                 "detail": detail, "stack_trace": tb}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        print(f"ERROR({err_kind}) 落 {p.name}")
        sys.exit(1)

    url, headers, cfg_src = load_ifind_creds()
    con = sqlite3.connect(ROOT / "data" / "fusiontrader.db")
    try:
        con.execute("PRAGMA query_only = ON")  # R6：会话级只读
    except Exception:
        pass
    cur = con.cursor()

    today = date.today()
    ok_td, why, warn = is_trading_day(cur, today)
    if not ok_td and "--ignore-trading-day" not in sys.argv:
        # DS-DE-139 块B：周末/非交易日是计划性正常跳过，exit 0（非 fail() exit 1）。
        # R7：fail() 真故障用途不删（下方取数失败/配置缺失仍走 fail）。
        ts_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        trace_id = f"dsde122-{ts_str}"
        WORK.mkdir(parents=True, exist_ok=True)
        skip_payload = {"trace_id": trace_id, "ts": ts_str, "kind": "SKIP_NOT_TRADING_DAY",
                        "weekday": why, "exit_code": 0,
                        "note": "周末/非交易日计划性正常跳过（非故障），exit 0（DS-DE-139 块B 语义修正）"}
        p = WORK / f"run_{ts_str}.json"
        p.write_text(json.dumps(skip_payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"SKIP(NOT_TRADING_DAY) 正常跳过，落 {p.name}，exit 0")
        sys.exit(0)
    if not ok_td:
        why = "weekend_bypassed_by_flag"

    picked, snap_date, univ_n = sample_tiers(cur)
    as_of_date = today.isoformat()
    # iFinD 实查：逐只单标的查询（12 只 = 12 次调用，规避自然语言多标的返回不全），
    # 1.2s 间隔控并发（免费档 2/秒）；每只失败重试 1 次（仍缺 → NOT_RUN 如实，不造数不兜底）
    ifind_map, batches = {}, []
    for i, (code, _mv) in enumerate(picked):
        sym = code.split(".")[1] + code.split(".")[0]  # sz.002540 -> 002540.SZ
        q = f"{sym} 最近一个交易日的流通股本（登记口径，含限售股）、收盘价"
        r, ms = ifind_call(url, headers, q, i)
        parsed = parse_ifind_answer(r.get("answer"), [code]) if r.get("ok") else {}
        if not parsed:
            time.sleep(1.2)
            r2, ms2 = ifind_call(url, headers, q, i + 100)
            parsed = parse_ifind_answer(r2.get("answer"), [code]) if r2.get("ok") else {}
            ms += ms2
        ifind_map.update(parsed)
        batches.append({"idx": i, "code": code, "ms": ms, "ok": bool(parsed),
                        "meta": (r.get("meta") or r2.get("meta")) if (r.get("ok") or r2.get("ok")) else None,
                        **({"err": r.get("err") or r2.get("err")} if not (r.get("ok") or r2.get("ok")) else {})})
        if i + 1 < len(picked):
            time.sleep(1.2)

    # 逐标的比对（V3 口径：iFinD 流通股合计 vs 本地 share_capital.circulating_shares，均登记口径）
    results, audits = [], []
    for code, mv in picked:
        loc = local_circ_shares(cur, code, as_of_date)
        local_v, local_asof = (loc[0], loc[1]) if loc else (None, None)
        ext = ifind_map.get(code)
        item = {"code": code, "tier_mv": mv}
        if local_v is None:
            item.update({"status": "NOT_RUN", "reason": "local_share_capital_missing"})
        elif ext is None or ext.get("float_shares") in (None, 0):
            item.update({"status": "NOT_RUN", "reason": "ifind_not_returned"})
        else:
            ext_v = ext["float_shares"]
            rel = abs(local_v - ext_v) / ext_v
            item.update({"status": "COMPARED" if rel <= FLAG_THRESH else "AUDIT",
                         "local_circulating_shares": local_v, "local_as_of": local_asof,
                         "ifind_circulating_shares": ext_v, "ifind_close": ext["close"],
                         "ifind_name": ext.get("name"), "ifind_as_of": ext.get("as_of"),
                         "rel": round(rel, 6)})
        results.append(item)
        if item["status"] == "AUDIT":
            audits.append({"code": item["code"], "name": item.get("ifind_name"),
                           "local": item.get("local_circulating_shares"), "ifind": item.get("ifind_circulating_shares"),
                           "rel": item.get("rel"), "threshold": FLAG_THRESH,
                           "review_direction": "口径核对（iFinD 登记流通 vs 本地登记流通）→ 差异>0.1% 时对照公司限售解禁公告/巨潮核实，转人工复核，本作业不裁决（SL-214 R4）"})
    con.close()

    counts = {"COMPARED": sum(1 for x in results if x["status"] == "COMPARED"), "AUDIT": len(audits), "NOT_RUN": sum(1 for x in results if x["status"] == "NOT_RUN")}
    # iFinD 批次全失败 → NOT_RUN 汇总（R1 如实）
    if all(not b.get("ok") for b in batches):
        counts = {"COMPARED": 0, "AUDIT": 0, "NOT_RUN": len(results)}
        for x in results:
            x["status"] = "NOT_RUN"
            x["reason"] = "ifind_source_unavailable"

    run = {
        "trace_id": trace_id, "ts": ts_str, "as_of": as_of_date,
        "source_tag": SOURCE_TAG, "cfg_src": cfg_src,
        "concurrency_note": CONCURRENCY_NOTE,
        "trading_day": {"date": as_of_date, "check": why, "warn": warn},
        "snapshot": {"universe_snapshot_date": snap_date, "universe_n": univ_n, "sampled": len(picked)},
        "threshold": FLAG_THRESH,
        "ifind_batches": batches,
        "results": results,
        "counts": counts,
        "compliance": {
            "mode_ro_only": True,
            "neo_data": "none（SL-220 裁撤：无调用/无配置/无硬编码 dict/无调度）",
            "no_fabrication": "iFinD 缺失/不可用 → NOT_RUN，无 random/simulate/兜底源（R1/SL-214 R5）",
            "phrasing": "本作业为单源+独立抽查，禁写『双源交叉验证通过』（PM-088）；iFinD 为 A 类独立抽查源（SL-AR-021 Q2）",
        },
    }
    run_path = WORK / f"run_{ts_str}.json"
    run_path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"RUN 落 {run_path.name}  COMPARED={counts['COMPARED']} AUDIT={counts['AUDIT']} NOT_RUN={counts['NOT_RUN']}")
    if audits:
        audit_path = WORK / f"audit_{ts_str}.json"
        audit_path.write_text(json.dumps({"trace_id": trace_id, "ts": ts_str, "source_tag": SOURCE_TAG,
                                          "threshold": FLAG_THRESH, "items": audits}, ensure_ascii=False, indent=1),
                              encoding="utf-8")
        print(f"AUDIT 落 {audit_path.name}（{len(audits)} 项，人工按留痕处理）")

    try:
        with open("data/dsde122_last_run.txt", "w", encoding="utf-8") as f:
            f.write(run_path.name + "\n")
    except Exception:
        pass


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        import traceback as _tb
        try:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            WORK.mkdir(parents=True, exist_ok=True)
            p = WORK / f"error_{ts}.json"
            p.write_text(json.dumps({"trace_id": f"dsde122-{ts}", "kind": "UNEXPECTED",
                                     "stack_trace": _tb.format_exc()}, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"UNEXPECTED 落 {p.name}")
            sys.exit(1)
        except Exception:
            raise
