#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-119 · 抽查机制制度化 · 月度自动告警作业（复权因子 + 流通市值）

把 SL-DE-115/116 手动抽查升级为月度自动调度作业（SL-214 R1~R6）。
复用 DA-STR-21 调度/告警/留痕模式，独立成作业（月度、只写留痕 JSON、不碰生产库）。

R1 范围：
  复权因子 DA-CMN-02：主源 local_tdx stock_daily.adj_factor，抽查源 sina 精确除复权因子
    （akshare stock_zh_a_daily adjust=hfq-factor，外部源）。
  流通市值 DA-CMN-06：主源 东财 daily_market_cap.circulating_mv，抽查源 **NeoData MCP market_cap**
    （SL-214 R1 改源，替代 SL-DE-116 腾讯财经；凭证持久化 config/neodata_connector.json，
    独立进程 jsonrpc 直连，证据 data/dsde119/precheck_probe.json）。

R2 频率：月度 1 次（Windows 任务计划程序 Monthly 触发，PM 已拍板机制禁自选）；
  脚本内做交易日校验（触发日非交易日顺延下一交易日盘后语义）。

R3 留痕：run_YYYYMMDD_HHMMSS.json（COMPARED/AUDIT/NOT_RUN/ERROR 计数）、
  audit_*.json（差异标的/主源值/抽查值/rel/复核方向）、error_*.json（stack_trace，不写库）。

R5 口径：差异阈值 0.1%（REL_THRESHOLD=0.001）硬编码不放宽；
  禁造数（缺失如实 NOT_RUN/pending，无 random/simulate）；
  **禁写「双源交叉验证通过」**（PM-088，抽查=单源+定期外部抽查≠双源互验）。

R6 只读：mode=ro 读生产库；不写生产库任何表；不改 src/；不判 gate；不触 OOS。

不碰 admission（DA-CMN-02/06 已 admitted，本单不升不降）；不并入在途 DS-DE-118（R7）。
留痕目录：data/dsde119/
"""
import json
import sqlite3
import sys
import time
import traceback
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "dsde119"
CFG = ROOT / "config" / "neodata_connector.json"
CACHE = ROOT / "data" / "dsde119" / "cache"
WORK.mkdir(parents=True, exist_ok=True)

# DS-DE-121 改进 C：sina 因子缓存 TTL（秒）。缓存 mtime 距当前超过 TTL 视为陈旧、重新拉取覆盖。
# 取值依据：除权除息事件为低频（个股一年数次），7 天窗口内漏检新事件的概率极低；
# 同时短于月度调度间隔的最坏情况（缓存恰在上次跑后立刻生成→下次跑前已近 1 个月），
# 保证月度跑时缓存至多 7 天陈旧。基于文件 mtime 判定，不依赖会话环境变量。
SINA_CACHE_TTL_SEC = 7 * 86400
# 最近一次 sina_factors 的缓存元信息（供 run_*.json 记录；每次调用覆盖）
_LAST_SINA_CACHE_INFO = {}
CACHE.mkdir(parents=True, exist_ok=True)

REL_THRESHOLD = 0.001     # 0.1% 硬编码禁放宽（SL-214 R5）
EVENT_JUMP = 0.0005       # 复权事件日定义：单日因子变化 >0.05%
WINDOW_DAYS = 365
N_PER_TIER = 4            # 大/中/小盘各档等距取（确定性非随机）

SRC_ADJ_MAIN = "local_tdx"
SRC_ADJ_EXT = "external_sina_hfq_factor"
SRC_MV_MAIN = "local_daily_market_cap_em_component"
SRC_MV_EXT = "neodata_mcp_market_cap"

TRIGGER_MODE = "manual"   # 由 __main__ 依 argv 覆写
FORCE_RUN = False         # --force 绕过月度门槛（仅 V8 独立进程实跑验证用）
MONTH_MARKER = WORK / "last_run_month.txt"


def should_run_monthly(conn):
    """月度门槛（R2）：每月仅首个交易日盘后跑一次。
    判定：本月未跑过 且 今天是本月首个交易日（或今天之后首个交易日已过=月末兜底）。
    返回 (bool, reason)。"""
    if FORCE_RUN:
        return True, "force (--force V8 独立进程实跑验证)"
    today = datetime.now().strftime("%Y-%m-%d")
    this_month = datetime.now().strftime("%Y-%m")
    last = MONTH_MARKER.read_text(encoding="utf-8").strip() if MONTH_MARKER.exists() else ""
    if last == this_month:
        return False, f"本月 {this_month} 已跑（last_run_month={last}），月度门槛跳过"
    # 本月首个交易日
    first_td = conn.execute(
        "SELECT MIN(trade_date) FROM stock_daily WHERE trade_date LIKE ? AND close IS NOT NULL",
        (this_month + "%",)).fetchone()[0]
    latest = latest_trading_day(conn)
    # 【DS-DE-247 修复】本月数据尚未入库时 first_td 为 None（典型：每月首个交易日 18:30，
    # dsde155 20:00 才写库）。原实现 `today >= None` 抛 TypeError → 进程 exit 1 →
    # systemd 每次 18:30 记 failed（2026-12-01 18:30 实测根因）。
    # 该情形属「当日不执行」语义，返回 False 由调用方 exit 0；真实失败仍走异常/errors 退出路径。
    if first_td is None:
        return False, (f"本月 {this_month} 尚无入库交易日（stock_daily 无本月收盘行，"
                       f"latest_td={latest}），月度门槛跳过，待数据入库后执行")
    # 触发日 >= 本月首个交易日 即视为本月的抽查窗口（任务日触发，取最新交易日数据）
    if today >= first_td or latest >= first_td:
        return True, f"本月 {this_month} 首个交易日 {first_td} 已到（today={today}, latest_td={latest}）"
    return False, f"未到本月首个交易日 {first_td}"


# ---------- 交易日校验（R2） ----------
def is_trading_day(conn, d):
    n = conn.execute("SELECT COUNT(*) FROM stock_daily WHERE trade_date=? AND close IS NOT NULL",
                     (d,)).fetchone()[0]
    return n > 100  # 全市场有行情即交易日


def latest_trading_day(conn):
    return conn.execute("SELECT MAX(trade_date) FROM stock_daily WHERE close IS NOT NULL").fetchone()[0]


# ---------- 标的选取（确定性，禁造数） ----------
def pick_universe(conn):
    """当期 universe_snapshot 流通市值升序三等分各档等距取（复用 SL-DE-116 确定性规则）"""
    d = latest_trading_day(conn)
    u = conn.execute("SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1").fetchone()[0]
    rows = conn.execute(
        "SELECT p.code, m.circulating_mv FROM universe_snapshot p "
        "JOIN daily_market_cap m ON m.code=p.code AND m.trade_date=? "
        "WHERE p.rebalance_date=? AND p.included=1 AND m.circulating_mv IS NOT NULL AND m.circulating_mv>0 "
        "ORDER BY m.circulating_mv", (d, u)).fetchall()
    n = len(rows)
    picks, seen = [], set()
    for ti, tier in enumerate(["small", "mid", "large"]):
        seg = rows[ti * n // 3:(ti + 1) * n // 3]
        step = max(1, len(seg) // N_PER_TIER)
        cnt = 0
        for i in range(0, len(seg), step):
            code, mv = seg[i]
            if code in seen:
                continue
            seen.add(code); cnt += 1
            picks.append({"code": code, "tier": tier, "mv_local_1e8": round(mv / 1e8, 3)})
            if cnt >= N_PER_TIER:
                break
    return picks, d, u


# ---------- 抽查源连接器 ----------
def neodata_market_cap(codes_dot):
    """独立进程 jsonrpc 直连 NeoData market_cap（凭证持久化 config/neodata_connector.json）。
    codes_dot: '600519.SH,000001.SZ'；返回 {code: {circulating_shares, query_time}}"""
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    url, headers = cfg["url"], cfg["headers"]
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "market_cap", "arguments": {"codes": codes_dot}}}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                 headers={**headers, "Content-Type": "application/json"}, method="POST")
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    raw = op.open(req, timeout=25).read().decode("utf-8", errors="replace")
    outer = json.loads(raw)
    inner = json.loads(outer["result"]["content"][0]["text"])
    out = {}
    for r in inner.get("result", []):
        out[r["code"]] = {"circulating_shares": int(r["circulating_shares"]),
                          "query_time": r.get("query_time"),
                          "circulating_market_cap_1e8": r.get("circulating_market_cap")}
    return out


def sina_factors(sym):
    """sina 精确除复权因子（外部源，真实调用+本地缓存）。

    DS-DE-121 改进 C：缓存读取加 mtime/TTL 新鲜度判定——缓存文件 mtime 距当前
    超过 SINA_CACHE_TTL_SEC 视为陈旧、重新拉取并覆盖；新鲜缓存直接命中不重复拉取。
    判定基于文件 mtime，不依赖会话环境变量。同时记录缓存元信息到 _LAST_SINA_CACHE_INFO。
    """
    global _LAST_SINA_CACHE_INFO
    ck = CACHE / f"{sym}_sina_hfqfactor.json"
    now = datetime.now()
    if ck.exists():
        mt = datetime.fromtimestamp(ck.stat().st_mtime)
        age_sec = (now - mt).total_seconds()
        if age_sec <= SINA_CACHE_TTL_SEC:
            # 新鲜缓存命中，不重复拉取
            _LAST_SINA_CACHE_INFO = {"sym": sym, "cache_mtime": mt.strftime("%Y-%m-%d %H:%M:%S"),
                                     "age_sec": round(age_sec, 1), "hit": True, "refreshed": False,
                                     "ttl_sec": SINA_CACHE_TTL_SEC}
            return json.loads(ck.read_text(encoding="utf-8"))
        # 陈旧缓存（超过 TTL）→ 落到下方重新拉取并覆盖
        stale = True
    else:
        stale = False
    import akshare as ak
    last = None
    for a in range(3):
        try:
            df = ak.stock_zh_a_daily(symbol=sym, start_date="20100101",
                                     end_date=datetime.now().strftime("%Y%m%d"), adjust="hfq-factor")
            data = [[str(r[0])[:10], float(r[1])] for r in df[["date", "hfq_factor"]].values.tolist()]
            ck.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            time.sleep(1.0)
            mt2 = datetime.fromtimestamp(ck.stat().st_mtime)
            _LAST_SINA_CACHE_INFO = {"sym": sym, "cache_mtime": mt2.strftime("%Y-%m-%d %H:%M:%S"),
                                     "age_sec": 0.0, "hit": False, "refreshed": True,
                                     "ttl_sec": SINA_CACHE_TTL_SEC, "was_stale": stale}
            return data
        except Exception as e:
            last = e; time.sleep(2 ** a)
    raise RuntimeError(f"sina hfq-factor 重试3次失败: {last}")


# ---------- 复权因子抽查（口径沿用 slde115_spotcheck_v2） ----------
def spotcheck_adjust(conn, code, start):
    sym = code.replace("sh.", "sh").replace("sz.", "sz")
    tdx = conn.execute("SELECT trade_date, adj_factor FROM stock_daily "
                       "WHERE code=? AND adj_factor IS NOT NULL AND trade_date>=? ORDER BY trade_date",
                       (code, start)).fetchall()
    if len(tdx) < 20:
        return {"status": "NOT_RUN", "reason": f"主源窗口 {len(tdx)} 行"}
    t_ev = {}
    for i in range(1, len(tdx)):
        j = tdx[i][1] / tdx[i - 1][1]
        if abs(j - 1) > EVENT_JUMP:
            t_ev[tdx[i][0]] = j
    sf = dict(sina_factors(sym))
    s_all = sorted(sf)
    s_ev = {}
    for i in range(1, len(s_all)):
        j = sf[s_all[i]] / sf[s_all[i - 1]]
        if abs(j - 1) > EVENT_JUMP and s_all[i] >= start:
            s_ev[s_all[i]] = j
    tdates = [d for d, _ in tdx]
    audits, shared = [], []
    for d in sorted(set(t_ev) - set(s_ev)):
        near = [sd for sd in s_ev if abs((datetime.strptime(sd, "%Y-%m-%d")
                - datetime.strptime(d, "%Y-%m-%d")).days) <= 3]
        if near:
            for sd in near:
                s_ev[d] = s_ev.pop(sd)
            shared.append(d)
        else:
            audits.append({"date": d, "rule": "R1t 主源事件外部无佐证", "tdx_jump": round(t_ev[d], 6)})
    for d in sorted(set(s_ev) - set(t_ev)):
        near = [td for td in tdates if abs((datetime.strptime(td, "%Y-%m-%d")
                - datetime.strptime(d, "%Y-%m-%d")).days) <= 3]
        hit = next((td for td in near if td in t_ev), None)
        if hit:
            t_ev[d] = t_ev.pop(hit); shared.append(d)
        else:
            audits.append({"date": d, "rule": "R1s 外部除权事件主源缺", "sina_jump": round(s_ev[d], 6)})
    matched_detail = []
    for d in sorted(set(shared)):
        jt, ja = t_ev[d], s_ev[d]
        rel = abs(ja - jt) / jt
        item = {"date": d, "tdx_jump": round(jt, 8), "sina_jump": round(ja, 8),
                "rel_diff": round(rel, 8), "flagged": rel > REL_THRESHOLD}
        matched_detail.append(item)
        if rel > REL_THRESHOLD:
            audits.append({"date": d, "rule": "R2 共同事件跳变差>0.1%", **item})
    return {"status": "AUDIT" if audits else "COMPARED",
            "window": [start, tdates[-1]], "tdx_days": len(tdx),
            "events_main": len(t_ev), "events_external": len(s_ev),
            "events_matched": len(shared), "matched_events_detail": matched_detail,
            "audit_items": audits,
            # DS-DE-121 改进 C：记录本次抽查所用 sina 缓存元信息（mtime/命中/刷新），
            # 便于事后判断抽查是否基于陈旧缓存
            "sina_cache": dict(_LAST_SINA_CACHE_INFO)}


# ---------- 流通市值抽查（SL-214 R1 改 NeoData 源；流通股本一致性口径沿用 SL-DE-116） ----------
def spotcheck_mktcap(conn, code, d):
    row = conn.execute(
        "SELECT m.circulating_mv, "
        "(SELECT close FROM stock_daily s WHERE s.code=m.code AND s.trade_date=m.trade_date) "
        "FROM daily_market_cap m WHERE m.code=? AND m.trade_date=?", (code, d)).fetchone()
    if not row or row[0] is None or row[1] is None:
        return {"status": "NOT_RUN", "reason": "主源流通市值或对应日线 close 为 NULL，如实 pending"}
    mv, cl = row
    local_shares = mv / cl
    mkt, plain = code.split(".")
    nd_code = f"{plain}.{mkt.upper()}"  # sz.002881 -> 002881.SZ
    nd = neodata_market_cap(nd_code)
    if nd_code not in nd:
        return {"status": "NOT_RUN", "reason": f"NeoData 未返回 {nd_code}"}
    info = nd[nd_code]
    ext_shares = info["circulating_shares"]
    rel = abs(ext_shares - local_shares) / local_shares
    status = "AUDIT" if rel > REL_THRESHOLD else "COMPARED"
    return {"status": status,
            "main_trade_date": d, "ext_query_time": info["query_time"],
            "local_shares_1e8": round(local_shares / 1e8, 4),
            "ext_shares_1e8": round(ext_shares / 1e8, 4),
            "ext_src_circulating_market_cap_1e8": info["circulating_market_cap_1e8"],
            "rel_diff": round(rel, 6), "over_threshold": rel > REL_THRESHOLD,
            "review_direction": "限售/质押扣除口径分歧（对照巨潮/公司公告核实）" if status == "AUDIT" else None}


# ---------- 主流程 ----------
def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    start = (datetime.now() - timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%d")
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    picks, d, u = pick_universe(conn)

    run = {
        "task": "DS-DE-119 抽查机制制度化月度自动告警作业（复权+流通）",
        "ts": ts, "as_of": as_of, "trigger_mode": TRIGGER_MODE,
        "calendar_check": {"latest_trading_day": d, "universe_date": u,
                           "run_date_is_trading_day": is_trading_day(conn, datetime.now().strftime("%Y-%m-%d"))},
        "selection": {"rule": "当期交易池流通市值升序三等分各档等距取（确定性非随机）",
                      "universe_date": u, "main_as_of": d, "n": len(picks), "codes": picks},
        "thresholds": {"rel_diff_audit": REL_THRESHOLD, "event_jump": EVENT_JUMP, "window_days": WINDOW_DAYS},
        "sources": {
            "adjust": {"main": SRC_ADJ_MAIN, "external": SRC_ADJ_EXT},
            "mktcap": {"main": SRC_MV_MAIN, "external": SRC_MV_EXT,
                       "note": "SL-214 R1 改源 NeoData MCP market_cap（独立进程持久化凭证直连）"},
        },
        "per_code": {}, "summary": {"compared": 0, "audit": 0, "not_run": 0, "errors": 0},
        "pm088_declaration": "复权/流通均为单源+定期外部抽查，非双源互验，禁写「双源交叉验证通过」",
        "admission_note": "DA-CMN-02/06 已 admitted（DE-134/135）；本抽查为事后监控，不升不降 admission"
    }
    audits_all = []

    for p in picks:
        code = p["code"]
        entry = {"tier": p["tier"]}
        # 复权
        try:
            adj = spotcheck_adjust(conn, code, start)
            entry["adjust"] = adj
            if adj["status"] == "AUDIT":
                for a in adj["audit_items"]:
                    audits_all.append({"code": code, "check": "adjust_factor", **a})
        except Exception as e:
            adj = {"status": "ERROR", "reason": str(e)[:200]}
            entry["adjust"] = adj
            run["summary"]["errors"] += 1
        # 流通
        try:
            mvc = spotcheck_mktcap(conn, code, d)
            entry["mktcap"] = mvc
            if mvc["status"] == "AUDIT":
                audits_all.append({"code": code, "check": "mktcap",
                                   "local_shares_1e8": mvc["local_shares_1e8"],
                                   "ext_shares_1e8": mvc["ext_shares_1e8"],
                                   "rel_diff": mvc["rel_diff"],
                                   "review_direction": mvc["review_direction"]})
        except Exception as e:
            entry["mktcap"] = {"status": "ERROR", "reason": str(e)[:200]}
            run["summary"]["errors"] += 1
        # 汇总状态
        statuses = [entry.get("adjust", {}).get("status"), entry.get("mktcap", {}).get("status")]
        if "ERROR" in statuses:
            run["summary"]["errors"] += 0  # 已计
        if "AUDIT" in statuses:
            run["summary"]["audit"] += 1
        elif "COMPARED" in statuses:
            run["summary"]["compared"] += 1
        if "NOT_RUN" in statuses:
            run["summary"]["not_run"] += 1
        run["per_code"][code] = entry
        print(f"  {code}({p['tier']}): adj={entry.get('adjust',{}).get('status')} "
              f"mv={entry.get('mktcap',{}).get('status')}")
        time.sleep(0.5)

    run["summary"]["total_codes"] = len(picks)
    conn.close()

    # 留痕 R3
    (WORK / f"run_{ts}.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    # 月度门槛标记（仅 scheduled 正式跑写；manual/V8 force 验证跑不占用当月门槛）
    if TRIGGER_MODE == "scheduled" and not FORCE_RUN:
        try:
            MONTH_MARKER.write_text(datetime.now().strftime("%Y-%m"), encoding="utf-8")
        except Exception:
            pass
    if audits_all:
        (WORK / f"audit_{ts}.json").write_text(json.dumps(
            {"ts": ts, "threshold": REL_THRESHOLD, "n_audit": len(audits_all),
             "items": audits_all, "alert": "差异>0.1% 自动留痕即告警，人工按留痕复核",
             "review_direction": "逐标的对照巨潮/公司公告核实限售扣除/除权事件口径"},
            ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[ALERT] AUDIT {len(audits_all)} 项差异>0.1%，已留痕 audit_{ts}.json")
    print(f"[SUMMARY] {json.dumps(run['summary'], ensure_ascii=False)}")
    print(f"[DONE] run_{ts}.json")
    # 【DS-DE-247 修复】真实失败必须 exit 1，不得被"跑完即成功"掩盖：
    # 任一抽查项 ERROR（外部源缺失/调用失败/主源查询异常）即视为本次作业失败。
    # NOT_RUN（主源窗口不足等）不算失败，保持 exit 0。
    if run["summary"]["errors"] > 0:
        print(f"[FAIL] {run['summary']['errors']} 项抽查报错，exit 1（不掩盖真实失败）")
        return 1
    return 0


if __name__ == "__main__":
    if "--scheduled" in sys.argv:
        TRIGGER_MODE = "scheduled"
    if "--force" in sys.argv:
        FORCE_RUN = True
    # 月度门槛（仅 scheduled 且非 force 生效；manual/V8 实跑不受限）
    if TRIGGER_MODE == "scheduled" and not FORCE_RUN:
        _c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        _ok, _reason = should_run_monthly(_c)
        _c.close()
        if not _ok:
            print(f"[SKIP] 月度门槛：{_reason}")
            sys.exit(0)
        print(f"[RUN] 月度门槛通过：{_reason}")
    try:
        sys.exit(main())
    except Exception:
        ets = datetime.now().strftime("%Y%m%d_%H%M%S")
        (WORK / f"error_{ets}.json").write_text(json.dumps(
            {"ts": ets, "trigger_mode": TRIGGER_MODE,
             "stack_trace": traceback.format_exc()}, ensure_ascii=False, indent=2), encoding="utf-8")
        traceback.print_exc()
        sys.exit(1)
