#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-115 任务2 · DA-CMN-02 复权因子「单源 + 定期外部抽查」首跑

机制（守门人 SL-205 §二项1/§三）：
- 主源：local_tdx（stock_daily.adj_factor，source_tag=local_tdx），单源为主。
- 外部抽查：每月抽 ≥10 只（覆盖大/中/小盘），对比 ≥1 外部源（本实现=东财
  akshare stock_zh_a_hist hfq/raw 推导）。
- 触发口径："差异 >0.1% 触发人工审核"落为**除权事件一致性**判定（依据
  data/dsde114/diagnosis_noise.json 实测：东财推导序列非事件日量化噪声中位
  ~0.009，逐日全量对拍必然全报警=零有效信号；而事件日跳变倍数两源差实测
  0.0003~0.0013，才具备识别真错的判别力）。逐日 rel_diff 分布仍如实记录备查。
- 判定规则（窗口=最近 12 个月共同交易日）：
  R1 事件日缺失/多出（一方跳变>0.2% 另一方无）→ AUDIT
  R2 共同事件日跳变倍数 rel_diff>0.1%      → AUDIT
  R3 其余 COMPARED；取数失败 ERROR；不足标 NOT_RUN/pending（R1 禁造数）
- 阈值 0.001 / 0.002 硬编码，不放宽。
- source_tag 如实：local_tdx / eastmoney_akshare；禁写「双源交叉验证通过」（PM-088）。

产物：data/slde115/spotcheck/spotcheck_<ts>.json + 留痕脚本副本。
用法：项目解释器直接运行（月度可重复跑，akshare 缓存复用）。
"""
import hashlib
import json
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path
# 红线声明：本脚本无 random/simulate 任何形式（抽查标的=市值分层等距确定性选取）

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "slde115" / "spotcheck"
CACHE = ROOT / "data" / "slde115" / "akshare_cache"
WORK.mkdir(parents=True, exist_ok=True)
CACHE.mkdir(parents=True, exist_ok=True)

REL_THRESHOLD = 0.001      # 0.1% 触发人工审核（派单/裁定明令，硬编码）
EVENT_JUMP = 0.002         # 事件日定义：单日因子跳变 >0.2%（避开备源量化噪声带）
WINDOW_MONTHS = 12

SRC_MAIN = "local_tdx"
SRC_EXT = "eastmoney_akshare"


def md5(p):
    return hashlib.md5(p.read_bytes()).hexdigest()


def ak_cached(symbol, adjust):
    ck = CACHE / f"{symbol}_{adjust or 'raw'}.json"
    if ck.exists():
        return json.loads(ck.read_text(encoding="utf-8"))
    import akshare as ak
    last = None
    for a in range(3):
        try:
            df = ak.stock_zh_a_hist(symbol=symbol, period="daily",
                                    start_date="20100101",
                                    end_date=datetime.now().strftime("%Y%m%d"),
                                    adjust=adjust)
            data = [[str(r[0]), float(r[1])] for r in df[["日期", "收盘"]].values.tolist()]
            ck.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            time.sleep(1.0)
            return data
        except Exception as e:
            last = e
            time.sleep(2 ** a)
    raise RuntimeError(f"akshare 重试3次失败: {last}")


def pick_symbols(conn):
    """从当期交易池按流通市值分层抽 10+ 只（大/中/小档各≥3），非随机：市值排序等距取。"""
    d = conn.execute("SELECT MAX(trade_date) FROM daily_market_cap").fetchone()[0]
    u = conn.execute("SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1").fetchone()[0]
    rows = conn.execute(
        "SELECT p.code, m.circulating_mv FROM universe_snapshot p "
        "JOIN daily_market_cap m ON m.code=p.code AND m.trade_date=? "
        "WHERE p.rebalance_date=? AND p.included=1 AND m.circulating_mv IS NOT NULL "
        "ORDER BY m.circulating_mv", (d, u)).fetchall()
    n = len(rows)
    tier_names = ["small", "mid", "large"]  # rows 市值升序，三等分
    out = []
    seen = set()
    for ti, tier in enumerate(tier_names):
        seg = rows[ti * n // 3:(ti + 1) * n // 3]
        step = max(1, len(seg) // 4)
        for i in range(0, len(seg), step):
            code, mv = seg[i]
            if code not in seen and len(out) < 12:
                seen.add(code)
                out.append({"code": code, "mv": round(mv / 1e8, 2), "tier": tier})
    return out, d, u


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    symbols, cap_date, uni_date = pick_symbols(conn)
    start = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
    print(f"[抽查] {len(symbols)} 只（universe {uni_date}，市值 as-of {cap_date}），窗口 {start}~")

    report = {
        "task": "SL-DE-115 DA-CMN-02 定期外部抽查（首跑）",
        "ts": ts, "as_of": as_of,
        "main_source": {"name": SRC_MAIN, "table": "stock_daily.adj_factor", "db": "mode=ro"},
        "external_source": {"name": SRC_EXT, "tool": "akshare stock_zh_a_hist hfq/raw"},
        "caliber_note": "差异>0.1% 触发口径=除权事件一致性（事件缺失/多出、共同事件跳变倍数差）；"
                        "逐日全量 rel_diff 因备源量化噪声仅记录备查不作触发"
                        "（依据 data/dsde114/diagnosis_noise.json 实测，SL-205 §二项1 抓除权事件不一致）",
        "thresholds": {"rel_diff_audit": REL_THRESHOLD, "event_jump": EVENT_JUMP,
                       "window_days_back": f"{WINDOW_MONTHS} 个月"},
        "selection": {"rule": "当期交易池按流通市值升序三等分，各档等距取（非随机），≥10 只",
                      "universe_date": uni_date, "cap_as_of": cap_date,
                      "codes": symbols},
        "per_code": {}, "summary": {"compared": 0, "audit": 0, "not_run": 0, "errors": 0},
        "pm088_declaration": "本机制为单源+定期外部抽查，非双源互验，禁写「双源交叉验证通过」"
    }

    for p in symbols:
        code = p["code"]
        try:
            tdx = dict(conn.execute(
                "SELECT trade_date, adj_factor FROM stock_daily "
                "WHERE code=? AND adj_factor IS NOT NULL AND trade_date>=? ORDER BY trade_date",
                (code, start)).fetchall())
            if len(tdx) < 20:
                report["per_code"][code] = {"status": "NOT_RUN", "source_tag_main": SRC_MAIN,
                                             "source_tag_external": SRC_EXT,
                                             "reason": f"主源窗口内仅 {len(tdx)} 行，如实 pending"}
                report["summary"]["not_run"] += 1
                continue
            plain = code.split(".")[-1]
            raw = {d: v for d, v in ak_cached(plain, "") if d >= start}
            hfq = {d: v for d, v in ak_cached(plain, "hfq") if d >= start}
            common = [d for d in sorted(tdx) if d in raw and d in hfq]
            if len(common) < 20:
                report["per_code"][code] = {"status": "NOT_RUN", "source_tag_main": SRC_MAIN,
                                             "source_tag_external": SRC_EXT,
                                             "reason": f"共同日仅 {len(common)}，如实 pending"}
                report["summary"]["not_run"] += 1
                continue
            akaf = {d: hfq[d] / raw[d] for d in common}

            t_ev, a_ev, audits = set(), set(), []
            rels_daily = []
            b0 = common[0]
            for i in range(1, len(common)):
                d0, d1 = common[i - 1], common[i]
                jt = tdx[d1] / tdx[d0]
                ja = akaf[d1] / akaf[d0]
                if abs(jt - 1) > EVENT_JUMP:
                    t_ev.add(d1)
                if abs(ja - 1) > EVENT_JUMP:
                    a_ev.add(d1)
                rel = abs(akaf[d1] / akaf[b0] - tdx[d1] / tdx[b0]) / (tdx[d1] / tdx[b0])
                rels_daily.append(rel)

            only_t, only_a = sorted(t_ev - a_ev), sorted(a_ev - t_ev)
            for d in only_t:
                audits.append({"date": d, "rule": "R1 事件仅主源有(备源缺)", "tdx_jump": None})
            for d in only_a:
                audits.append({"date": d, "rule": "R1 事件仅外部源有(疑似假事件)"})
            shared = sorted(t_ev & a_ev)
            ev_cmp = []
            for d in shared:
                i = common.index(d)
                jt = tdx[d] / tdx[common[i - 1]]
                ja = akaf[d] / akaf[common[i - 1]]
                rel = abs(ja - jt) / jt
                ev_cmp.append({"date": d, "tdx_jump": round(jt, 6),
                                "ext_jump": round(ja, 6), "rel_diff": round(rel, 6),
                                "flagged": rel > REL_THRESHOLD})
                if rel > REL_THRESHOLD:
                    audits.append({"date": d, "rule": "R2 共同事件跳变差>0.1%",
                                    **ev_cmp[-1]})
            import statistics as st
            entry = {
                "status": "AUDIT" if audits else "COMPARED",
                "source_tag_main": SRC_MAIN, "source_tag_external": SRC_EXT, "as_of": as_of,
                "window": [common[0], common[-1]], "days": len(common),
                "events_main": len(t_ev), "events_external": len(a_ev), "events_shared": len(shared),
                "shared_event_mismatches": sum(1 for x in ev_cmp if x["flagged"]),
                "daily_rel_diff_ref_only": {"median": round(st.median(rels_daily), 6),
                                             "P95": round(sorted(rels_daily)[int(len(rels_daily) * .95)], 6),
                                             "max": round(max(rels_daily), 6),
                                             "note": "含备源量化噪声，不作触发（见 caliber_note）"},
                "audit_items": audits[:50]
            }
            report["per_code"][code] = entry
            report["summary"]["audit" if audits else "compared"] += 1
            print(f"  {code}({p['tier']} {p['mv']}亿): days={entry['days']} "
                  f"事件 主{entry['events_main']}/外{entry['events_external']}/共{entry['events_shared']} "
                  f"→ {entry['status']}")
        except Exception as e:
            report["per_code"][code] = {"status": "ERROR", "source_tag_main": SRC_MAIN,
                                         "source_tag_external": SRC_EXT, "reason": str(e)}
            report["summary"]["errors"] += 1
            print(f"  {code} ERROR {e}")

    total_samples = sum(v.get("days", 0) for v in report["per_code"].values())
    report["summary"]["total_codes"] = len(symbols)
    report["summary"]["total_sample_days"] = total_samples
    report["next_run"] = "月度复跑（缓存增量刷新）；AUDIT>0 时逐事件人工复核留痕同目录"
    rpt = WORK / f"spotcheck_{ts}.json"
    rpt.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / f"script_{ts}.py").write_bytes(Path(__file__).read_bytes())
    print(f"\n[SUMMARY] {json.dumps(report['summary'], ensure_ascii=False)}")
    print(f"[DONE] {rpt} md5={md5(rpt)}")
    conn.close()


if __name__ == "__main__":
    main()
