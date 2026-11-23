#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-116 · DA-CMN-06 流通市值「东财单源 + 定期外部抽查」机制（首跑）

主源：local daily_market_cap.circulating_mv（东财成分：akshare[底层东财] + em_gbjg_rebuilt[东财股本结构]；
  表内混合 source_tag 如实报告，不冒充单一标签）。
外部抽查源：**腾讯财经 qt.gtimg.cn**（实测可达，200；派单指定同花顺403/Wind付费无凭证不可得，
  源选型偏离见 data/slde116/probe/external_source_probe.json）。
  source_tag=external_tencent_quote，不写 akshare/东财冒充外部源。

抽查口径（关键设计，如实）：**流通股本一致性**而非直接市值对比——
  流通市值 = 流通股本 × 收盘价（加工型核心量是股本；close 已双源验证）。
  直接比市值会因本地 as-of 日（T-1）与腾讯实时价（T 日）不同交易日的价格波动引入 1.5%~7%
  假差异（实测取证见 probe），触发口径失效。拆成两边各自 市值÷现价 反推流通股本后对比，
  才只暴露「股本加工差异」=本资产真正的风险（限售/质押扣除口径不一致）。
  阈值 0.1% 硬编码（SL-205 §三.2 / 派单 §三）；rel>0.001 触发人工审核。

抽检：≥10 只覆盖大/中/小盘，当期交易池流通市值升序三等分各档等距取（确定性非随机，禁造数）。
禁 random/simulate；腾讯取不到/解析失败 → 如实 ERROR/pending，禁填充。
mode=ro 读，不写业务表。产物 data/slde116/spotcheck/。月度可重复运行。
"""
import json
import sqlite3
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "slde116" / "spotcheck"
WORK.mkdir(parents=True, exist_ok=True)

REL_THRESHOLD = 0.001   # 0.1% 触发人工审核（硬编码禁放宽）
SRC_MAIN = "local_daily_market_cap_em_component"
SRC_EXT = "external_tencent_quote"


def tencent_quote(plain_code):
    """真实腾讯行情请求（直连，带快照时间戳字段30）。"""
    url = f"https://qt.gtimg.cn/q={plain_code}"
    req = urllib.request.Request(url)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    txt = op.open(req, timeout=15).read().decode("gbk", errors="replace")
    p = txt.split("~")
    if len(p) < 46:
        raise RuntimeError(f"腾讯字段不足 n={len(p)}")
    return {"close": float(p[3]), "snapshot_time": p[30],
            "circulating_mv_1e8": float(p[44])}


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    d = conn.execute("SELECT MAX(trade_date) FROM daily_market_cap").fetchone()[0]
    u = conn.execute("SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1").fetchone()[0]

    # 主源 source_tag 构成如实读取
    tag_rows = conn.execute(
        "SELECT source_tag,COUNT(*),MIN(trade_date),MAX(trade_date) "
        "FROM daily_market_cap GROUP BY source_tag").fetchall()

    rows = conn.execute(
        "SELECT p.code, m.circulating_mv FROM universe_snapshot p "
        "JOIN daily_market_cap m ON m.code=p.code AND m.trade_date=? "
        "WHERE p.rebalance_date=? AND p.included=1 AND m.circulating_mv IS NOT NULL "
        "ORDER BY m.circulating_mv", (d, u)).fetchall()
    n = len(rows)
    # 三等分大中小盘，每档等距取 4 只（确定性，非随机）
    picks, seen = [], set()
    for ti, tier in enumerate(["small", "mid", "large"]):
        seg = rows[ti * n // 3:(ti + 1) * n // 3]
        step = max(1, len(seg) // 4)
        cnt = 0
        for i in range(0, len(seg), step):
            code, mv = seg[i]
            if code in seen:
                continue
            seen.add(code); cnt += 1
            picks.append({"code": code, "mv_local_1e8": round(mv / 1e8, 3), "tier": tier})
            if cnt >= 4:
                break

    report = {
        "task": "SL-DE-116 DA-CMN-06 流通市值 东财单源+定期外部抽查（首跑）",
        "ts": ts, "as_of": as_of,
        "main_source": {"name": SRC_MAIN, "table": "daily_market_cap.circulating_mv",
                        "as_of_trade_date": d,
                        "source_tag_composition_reality": [
                            {"tag": t, "rows": r, "range": f"{a}~{b}"} for t, r, a, b in tag_rows],
                        "note": "SL-205 定性'东财单源'；表内实际混合三类 tag（akshare 底层东财 + "
                                 "em_gbjg 东财股本结构重建 + 增量）。如实报告不冒充单一 tag，"
                                 "归类口径归守门人，本单不改。"},
        "external_source": {"name": SRC_EXT, "tool": "https://qt.gtimg.cn/q=<code>",
                             "nature": "实测可达外部独立源；派单指定同花顺(403)/Wind(付费无凭证)"
                                         "本环境不可得，源选型偏离见 data/slde116/probe/"},
        "caliber": "流通股本一致性对比（两边各自 circulating_mv ÷ close 反推股本）；"
                    "直接市值对比会混入 T-1 本地 vs T 日腾讯实时价的价格日差噪声，"
                    "不能只暴露股本加工差异，实测依据见 probe 报告。阈值 0.1% 硬编码。",
        "threshold": REL_THRESHOLD,
        "selection": {"rule": "当期交易池流通市值升序三等分各档等距取（确定性非随机）",
                       "universe_date": u, "main_as_of": d, "n": len(picks)},
        "per_code": {}, "summary": {"compared": 0, "audit": 0, "not_run": 0, "errors": 0},
        "pm088_declaration": "本机制为东财单源+定期外部抽查，非双源互验，禁写'双源交叉验证通过'"
    }

    for p in picks:
        code = p["code"]
        try:
            mv, cl = conn.execute(
                "SELECT circulating_mv, "
                "(SELECT close FROM stock_daily s WHERE s.code=m.code AND s.trade_date=m.trade_date) "
                "FROM daily_market_cap m WHERE m.code=? AND m.trade_date=?", (code, d)).fetchone()
            if mv is None or cl is None:
                report["per_code"][code] = {"status": "NOT_RUN",
                                             "reason": "主源流通市值或对应日线 close 为 NULL，如实 pending",
                                             "source_tag_main": SRC_MAIN, "source_tag_external": SRC_EXT}
                report["summary"]["not_run"] += 1
                continue
            local_shares = mv / cl
            plain = code.split(".")[0] + code.split(".")[1]  # sh.600519 -> sh600519
            q = tencent_quote(plain)
            ext_shares = (q["circulating_mv_1e8"] * 1e8) / q["close"]
            rel = abs(ext_shares - local_shares) / local_shares
            status = "AUDIT" if rel > REL_THRESHOLD else "COMPARED"
            report["per_code"][code] = {
                "status": status, "tier": p["tier"],
                "source_tag_main": SRC_MAIN, "source_tag_external": SRC_EXT,
                "main_trade_date": d,
                "ext_snapshot_time": q["snapshot_time"],
                "local_shares_1e8": round(local_shares / 1e8, 4),
                "ext_shares_1e8": round(ext_shares / 1e8, 4),
                "rel_diff": round(rel, 6),
                "over_threshold": rel > REL_THRESHOLD
            }
            report["summary"]["audit" if rel > REL_THRESHOLD else "compared"] += 1
            print(f"  {code}({p['tier']}): 本地股本 {local_shares/1e8:.3f}亿 "
                  f"vs 腾讯 {ext_shares/1e8:.3f}亿 rel={rel:.5f} → {status}")
        except Exception as e:
            report["per_code"][code] = {"status": "ERROR", "reason": str(e)[:200],
                                         "source_tag_main": SRC_MAIN, "source_tag_external": SRC_EXT}
            report["summary"]["errors"] += 1
            print(f"  {code} ERROR {str(e)[:120]}")
        time.sleep(0.8)

    report["summary"]["total_codes"] = len(picks)
    if report["summary"]["errors"] + report["summary"]["not_run"] > 0:
        report["pending"] = "存在取数失败/pending 标的，未填充未模拟（R1）"
    (WORK / f"spotcheck_{ts}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / f"script_{ts}.py").write_bytes(Path(__file__).read_bytes())
    print(f"\n[SUMMARY] {json.dumps(report['summary'], ensure_ascii=False)}")
    conn.close()


if __name__ == "__main__":
    main()
