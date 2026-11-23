#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-115 任务2 · DA-CMN-02 复权因子「单源 + 定期外部抽查」机制 v2（最终版）

主源：local_tdx（stock_daily.adj_factor，source_tag=local_tdx，mode=ro）。
外部抽查对比源：**sina 除复权因子接口**（akshare stock_zh_a_daily adjust=hfq-factor，
  精确 15 位因子、稀疏除权日记录，source_tag=external_sina_hfq_factor）。
辅助参考：东财 akshare hfq/raw 推导（source_tag=eastmoney_akshare_derived，
  **派生估算·2位小数量化噪声，不作触发依据**——依据 v1 首跑与
  data/dsde114/diagnosis_noise.json 实测：逐日噪声中位 ~0.9%，12 只抽样 9 只
  被东财伪事件触发 R1，且 002881 真事件被东财漏检；sina 因子与 tdx 事件日与
  跳变倍数甄别 3 组吻合到 1e-6）。

触发口径（SL-205 §二项1 / 派单 §三任务2：差异>0.1% 触发人工审核，阈值 0.001 硬编码）：
  R1t tdx 事件日 sina 无对应            → AUDIT（主源事件外部无佐证，人工复核）
  R1s sina 事件日 tdx 无对应            → AUDIT（外部除权事件主源缺，人工复核）
  R2  共同事件日跳变倍数 rel>0.001      → AUDIT
  全对齐 → COMPARED；取数失败 → ERROR；数据不足 → NOT_RUN/pending（R1 禁造数禁填充）

抽检标的：月度 ≥10 只覆盖大/中/小盘。v2 默认沿用 v1 报告 selection.codes
（当期 universe_snapshot 市值分层等距确定性选取，非随机）。
留痕：data/slde115/spotcheck/spotcheck_v2_<ts>.json。月度重复运行。
"""
import json
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "slde115" / "spotcheck"
CACHE = ROOT / "data" / "slde115" / "akshare_cache"
WORK.mkdir(parents=True, exist_ok=True)
CACHE.mkdir(parents=True, exist_ok=True)

REL_THRESHOLD = 0.001    # 触发阈值（裁定/派单明令，硬编码禁放宽）
EVENT_JUMP = 0.0005      # 事件日定义：单日因子变化 >0.05%
WINDOW_DAYS = 365

SRC_MAIN = "local_tdx"
SRC_EXT = "external_sina_hfq_factor"
SRC_AUX = "eastmoney_akshare_derived"


def sina_factors(sym):
    """sina 精确除复权因子（全历史，真实调用+本地缓存）。"""
    ck = CACHE / f"{sym}_sina_hfqfactor.json"
    if ck.exists():
        return json.loads(ck.read_text(encoding="utf-8"))
    import akshare as ak
    last = None
    for a in range(3):
        try:
            df = ak.stock_zh_a_daily(symbol=sym, start_date="20100101",
                                    end_date=datetime.now().strftime("%Y%m%d"),
                                    adjust="hfq-factor")
            data = [[str(r[0])[:10], float(r[1])] for r in
                    df[["date", "hfq_factor"]].values.tolist()]
            ck.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            time.sleep(1.0)
            return data
        except Exception as e:
            last = e
            time.sleep(2 ** a)
    raise RuntimeError(f"sina hfq-factor 重试3次失败: {last}")


def em_cached(symbol, adjust):
    """东财推导（辅助参考，缓存复用 v1 已取真实数据）。"""
    ck = CACHE / f"{symbol}_{adjust or 'raw'}.json"
    if not ck.exists():
        import akshare as ak
        df = ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date="20100101",
                                end_date=datetime.now().strftime("%Y%m%d"), adjust=adjust)
        data = [[str(r[0]), float(r[1])] for r in df[["日期", "收盘"]].values.tolist()]
        ck.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        time.sleep(1.0)
        return data
    return json.loads(ck.read_text(encoding="utf-8"))


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

    v1s = sorted(WORK.glob("spotcheck_2*.json"))
    sel = json.loads(v1s[-1].read_text(encoding="utf-8"))["selection"]
    codes = [p["code"] for p in sel["codes"]]

    start = (datetime.now() - timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%d")
    report = {
        "task": "SL-DE-115 DA-CMN-02 定期外部抽查机制 v2（首跑）",
        "ts": ts, "as_of": as_of,
        "main_source": {"name": SRC_MAIN, "table": "stock_daily.adj_factor", "db": "mode=ro"},
        "external_source": {"name": SRC_EXT, "tool": "akshare stock_zh_a_daily hfq-factor",
                             "nature": "外部精确除复权因子源（新浪财经，15位有效数字）"},
        "aux_source": {"name": SRC_AUX, "nature": "派生估算·hfq/raw 双2位小数除法，量化噪声中位~0.9%",
                        "role": "仅辅助参考不作触发（证据见 v1 首跑与 dsde114 diagnosis）"},
        "selection": sel, "thresholds": {"rel_diff_audit": REL_THRESHOLD,
                                          "event_jump": EVENT_JUMP, "window_days": WINDOW_DAYS},
        "per_code": {}, "summary": {"compared": 0, "audit": 0, "not_run": 0, "errors": 0},
        "pm088_declaration": "单源+定期外部抽查，非双源互验，禁写「双源交叉验证通过」"
    }

    for p in sel["codes"]:
        code = p["code"]; sym = code.replace("sh.", "sh").replace("sz.", "sz")
        try:
            tdx = conn.execute(
                "SELECT trade_date, adj_factor FROM stock_daily "
                "WHERE code=? AND adj_factor IS NOT NULL AND trade_date>=? ORDER BY trade_date",
                (code, start)).fetchall()
            if len(tdx) < 20:
                report["per_code"][code] = {"status": "NOT_RUN", "reason": f"主源窗口 {len(tdx)} 行",
                                             "source_tag_main": SRC_MAIN, "source_tag_external": SRC_EXT}
                report["summary"]["not_run"] += 1
                continue
            t_ev = {}   # date -> jump
            for i in range(1, len(tdx)):
                j = tdx[i][1] / tdx[i - 1][1]
                if abs(j - 1) > EVENT_JUMP:
                    t_ev[tdx[i][0]] = j

            sf = dict(sina_factors(sym))
            s_all = sorted(sf)
            s_ev = {}  # 除权事件: date->jump（跳变>阈值）；基准取窗口前记录
            for i in range(1, len(s_all)):
                j = sf[s_all[i]] / sf[s_all[i - 1]]
                if abs(j - 1) > EVENT_JUMP and s_all[i] >= start:
                    s_ev[s_all[i]] = (j, s_all[i - 1])

            tdates = [d for d, _ in tdx]
            audits = []
            shared = sorted(set(t_ev) & set(s_ev))
            for d in sorted(set(t_ev) - set(s_ev)):
                # sina 日期可能非交易日记录（±3日内找）
                near = [sd for sd in s_ev if abs((datetime.strptime(sd, "%Y-%m-%d")
                        - datetime.strptime(d, "%Y-%m-%d")).days) <= 3]
                if near:
                    for sd in near:
                        s_ev[d] = s_ev.pop(sd)
                    shared.append(d)
                else:
                    audits.append({"date": d, "rule": "R1t 主源事件外部无佐证",
                                   "tdx_jump": round(t_ev[d], 6)})
            for d in sorted(set(s_ev) - set(t_ev)):
                near = [td for td in tdates if abs((datetime.strptime(td, "%Y-%m-%d")
                        - datetime.strptime(d, "%Y-%m-%d")).days) <= 3]
                hit = None
                for td in near:
                    if td in t_ev:
                        hit = td; break
                if hit:
                    t_ev[d] = t_ev.pop(hit); shared.append(d)
                else:
                    audits.append({"date": d, "rule": "R1s 外部除权事件主源缺",
                                   "sina_jump": round(s_ev[d][0], 6)})
            ev_cmp = []
            for d in sorted(set(shared)):
                jt = t_ev[d]
                ja = s_ev[d][0] if d in s_ev else s_ev[[x for x in s_ev if x == d][0]][0]
                rel = abs(ja - jt) / jt
                ev_cmp.append({"date": d, "tdx_jump": round(jt, 8), "sina_jump": round(ja, 8),
                                "rel_diff": round(rel, 8), "flagged": rel > REL_THRESHOLD})
                if rel > REL_THRESHOLD:
                    audits.append({"date": d, "rule": "R2 共同事件跳变差>0.1%", **ev_cmp[-1]})

            # 东财辅助参考（不作触发）
            try:
                raw = {d: v for d, v in em_cached(sym[2:], "") if d >= start}
                hfq = {d: v for d, v in em_cached(sym[2:], "hfq") if d >= start}
                common = [d for d in tdates if d in raw and d in hfq]
                em_ev = sum(1 for i in range(1, len(common))
                             if abs((hfq[common[i]] / raw[common[i]]) /
                                    (hfq[common[i - 1]] / raw[common[i - 1]]) - 1) > EVENT_JUMP)
                em_ref = {"derived_events": em_ev, "note": "量化噪声伪事件计数，仅参考"}
            except Exception as e:
                em_ref = {"error": str(e)[:120]}

            entry = {
                "status": "AUDIT" if audits else "COMPARED",
                "source_tag_main": SRC_MAIN, "source_tag_external": SRC_EXT, "as_of": as_of,
                "window": [start, tdates[-1]], "tdx_days": len(tdx),
                "events_main": len(t_ev), "events_external": len(s_ev),
                "events_matched": len(set(shared)),
                "event_mismatch_rel_over_threshold": sum(1 for x in ev_cmp if x["flagged"]),
                "matched_events_detail": ev_cmp,
                "em_aux_reference": em_ref,
                "audit_items": audits[:50]
            }
            report["per_code"][code] = entry
            report["summary"]["audit" if audits else "compared"] += 1
            print(f"  {code}({p['tier']} {p['mv']}亿): tdx事件{entry['events_main']} "
                  f"sina事件{entry['events_external']} 匹配{entry['events_matched']} "
                  f"→ {entry['status']}")
        except Exception as e:
            report["per_code"][code] = {"status": "ERROR", "reason": str(e)[:200],
                                         "source_tag_main": SRC_MAIN, "source_tag_external": SRC_EXT}
            report["summary"]["errors"] += 1
            print(f"  {code} ERROR {str(e)[:150]}")

    report["summary"]["total_codes"] = len(codes)
    report["next_run"] = "月度复跑；AUDIT>0 时逐事件人工复核留痕同目录（spotcheck_audit_<ts>.md）"
    rpt = WORK / f"spotcheck_v2_{ts}.json"
    rpt.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / f"script_v2_{ts}.py").write_bytes(Path(__file__).read_bytes())
    print(f"\n[SUMMARY] {json.dumps(report['summary'], ensure_ascii=False)}")
    print(f"[DONE] {rpt}")
    conn.close()


if __name__ == "__main__":
    main()
