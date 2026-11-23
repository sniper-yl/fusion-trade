#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-114 · DA-CMN-02 复权因子双源校验返工（同基准归一化对拍）

口径修正（返工单 §二.A）：
- 旧版直接对拍两源因子绝对值 → 基准日不同造成常数偏差（比值恒约 1.36），10/10 全报警零有效信号。
- 新版：两源各取共同首日为基准，ratio_t = adj_factor_t / adj_factor_base；
  rel_diff = |ak_ratio − tdx_ratio| / tdx_ratio；flagged = rel_diff > THRESHOLD。
  基准差被归一化消除，只有复权事件不一致才报警。
- 阈值 0.001 硬编码，未放宽。

覆盖范围如实标注：本回合 = 先验小样本 3 只（sh.600000/600004/600006）× 各前 1000 共同日，
非全量扫描、非"机制落地"。全量运行须先验三只 flagged 占比 ≤5% 后另行排期。

真实性（§二.D，吸取 DS-DE-109 教训）：
- 无任何 random/simulate；主源=生产库 stock_daily.adj_factor（source=post_close 即 local_tdx）mode=ro 只读；
  备源=akshare stock_zh_a_hist hfq/raw 真实请求。
- 取不到标 ERROR / NOT_RUN，禁填充、插值、补默认值。
- 源标记：主源 local_tdx / 备源 eastmoney_akshare（不混用、不伪造"双源交叉验证通过"，PM-088）。
- akshare 请求实现真实限流：每请求间 sleep 1s + 失败重试指数退避（1s/2s/4s），并缓存响应到
  data/dsde114/akshare_cache/ 防重复请求——全部代码可实现、可复查，不做没实现的陈述。

用法：python scripts/dsde114_adj_factor_normalized.py [--codes 600000,600004,600006]
产出：data/dsde114/adj_factor_crosscheck_normalized_<ts>.json
"""
import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
WORK = ROOT / "data" / "dsde114"
CACHE = WORK / "akshare_cache"
WORK.mkdir(parents=True, exist_ok=True)
CACHE.mkdir(parents=True, exist_ok=True)

THRESHOLD = 0.001          # 0.1%，返工单明令硬编码保留，禁放宽
MAX_DAYS = 1000            # 先验每标的前 1000 共同日
PRIOR_CODES = ["sh.600000", "sh.600004", "sh.600006"]
SRC_MAIN = "local_tdx"
SRC_BACKUP = "eastmoney_akshare"
AS_OF = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def ak_hist_cached(ak, plain, adjust):
    """真实 akshare 请求 + 缓存 + 指数退避重试（实现即陈述，无虚构）。"""
    ck = CACHE / f"{plain}_{adjust or 'raw'}.json"
    if ck.exists():
        return json.loads(ck.read_text(encoding="utf-8"))
    last_err = None
    for attempt in range(3):
        try:
            df = ak.stock_zh_a_hist(symbol=plain, period="daily",
                                    start_date="20100101",
                                    end_date=datetime.now().strftime("%Y%m%d"),
                                    adjust=adjust)
            data = [[str(r[0]), float(r[1])] for r in df[["日期", "收盘"]].values.tolist()]
            ck.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            time.sleep(1.0)  # 限流：请求间 1s
            return data
        except Exception as e:
            last_err = e
            wait = 2 ** attempt  # 1s/2s/4s 退避
            print(f"    akshare retry {attempt+1} after {wait}s: {e}")
            time.sleep(wait)
    raise RuntimeError(f"akshare 三次重试仍失败: {last_err}")


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"=== DS-DE-114 同基准归一化复权因子双源校验 {ts} ===")

    argv = sys.argv[1:]
    codes = PRIOR_CODES
    if "--codes" in argv:
        i = argv.index("--codes")
        codes = [c if "." in c else f"sh.{c}" for c in argv[i + 1].split(",")]

    import akshare as ak
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)  # 生产库只读

    report = {
        "task": "DS-DE-114 复权因子双源校验返工（同基准归一化）",
        "ts": ts, "as_of": AS_OF,
        "threshold": THRESHOLD,
        "method": "两源各取共同首日为基准：ratio_t=af_t/af_base；"
                  "rel_diff=|ak_ratio-tdx_ratio|/tdx_ratio；flagged=rel_diff>threshold",
        "scope_declaration": f"先验小样本 {len(codes)} 只 × 各前 {MAX_DAYS} 共同日；非全量、非机制正式落地",
        "source_main": {"name": SRC_MAIN, "table": "stock_daily.adj_factor (source=post_close)",
                        "db_access": "mode=ro 只读", "as_of": AS_OF},
        "source_backup": {"name": SRC_BACKUP, "tool": "akshare stock_zh_a_hist hfq/raw 推导",
                          "as_of": AS_OF, "cache_dir": "data/dsde114/akshare_cache/"},
        "per_code": {},
        "summary": {"compared": 0, "flagged": 0, "not_run": 0, "errors": 0,
                    "prior_pass": None, "prior_criteria": "三只 flagged 占比均 ≤5%"}
    }

    all_under_5pct = True
    for code in codes:
        print(f"[{code}]")
        try:
            # 主源 local_tdx（只读）
            tdx = conn.execute(
                "SELECT trade_date, adj_factor FROM stock_daily "
                "WHERE code=? AND adj_factor IS NOT NULL ORDER BY trade_date", (code,)).fetchall()
            if not tdx:
                report["per_code"][code] = {"status": "NOT_RUN", "source_tag_main": SRC_MAIN,
                                             "source_tag_backup": SRC_BACKUP,
                                             "reason": "local_tdx 无 adj_factor"}
                report["summary"]["not_run"] += 1
                continue
            tdx_map = {d: af for d, af in tdx}

            # 备源 eastmoney_akshare 真实请求
            plain = code.split(".")[-1]
            raw = dict(ak_hist_cached(ak, plain, ""))
            hfq = dict(ak_hist_cached(ak, plain, "hfq"))

            common = [d for d in tdx_map if d in raw and d in hfq]
            if len(common) < 2:
                report["per_code"][code] = {"status": "NOT_RUN", "source_tag_main": SRC_MAIN,
                                             "source_tag_backup": SRC_BACKUP,
                                             "reason": f"共同日不足（{len(common)}）"}
                report["summary"]["not_run"] += 1
                continue

            base = common[0]
            tdx0 = tdx_map[base]
            ak0 = hfq[base] / raw[base]
            days = common[:MAX_DAYS]

            details = []
            flagged = 0
            for d in days:
                tr = tdx_map[d] / tdx0
                ar = (hfq[d] / raw[d]) / ak0
                rel = abs(ar - tr) / tr if tr else None
                fl = rel is not None and rel > THRESHOLD
                if fl:
                    flagged += 1
                details.append({"trade_date": d, "tdx_ratio": round(tr, 6),
                                 "ak_ratio": round(ar, 6), "rel_diff": round(rel, 6),
                                 "flagged": fl})

            n = len(days)
            pct = flagged / n * 100
            if pct > 5:
                all_under_5pct = False
            entry = {
                "status": "COMPARED", "source_tag_main": SRC_MAIN, "source_tag_backup": SRC_BACKUP,
                "as_of": AS_OF, "base_date": base,
                "tdx_af_base": tdx0, "akshare_af_base": round(ak0, 6),
                "first_ratio": 1.0,
                "last_ratio": {"date": days[-1], "tdx": round(details[-1]["tdx_ratio"], 6),
                                "ak": round(details[-1]["ak_ratio"], 6)},
                "compared_days": n, "flagged_days": flagged,
                "flagged_pct": round(pct, 4),
                "max_rel_diff": round(max(x["rel_diff"] for x in details if x["rel_diff"] is not None), 6),
                "flagged_dates": [x["trade_date"] for x in details if x["flagged"]][:50],
                "details_sample": details[:20] + details[-5:]
            }
            report["per_code"][code] = entry
            report["summary"]["compared"] += 1
            if flagged > 0:
                report["summary"]["flagged"] += 1
            print(f"  base={base} tdx_af_base={tdx0:.4f} ak_af_base={ak0:.4f} "
                  f"days={n} flagged={flagged} ({pct:.2f}%) max_rel={entry['max_rel_diff']:.6f}")
        except Exception as e:
            report["per_code"][code] = {"status": "ERROR", "source_tag_main": SRC_MAIN,
                                         "source_tag_backup": SRC_BACKUP, "reason": str(e)}
            report["summary"]["errors"] += 1
            all_under_5pct = False
            print(f"  ERROR {e}")

    report["summary"]["prior_pass"] = all_under_5pct and report["summary"]["compared"] == len(codes)
    report["delivery_gate"] = ("先验通过：可提交 PM 粗评；全量排期另议"
                               if report["summary"]["prior_pass"]
                               else "先验未过（存在 flagged>5% 或取数失败）：按返工单 §二.A 不得交付，"
                                    "需先查清口径/交回 PM 提请架构裁定")

    rpt = WORK / f"adj_factor_crosscheck_normalized_{ts}.json"
    rpt.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / f"script_{ts}.py").write_bytes(Path(__file__).read_bytes())
    print(f"\n[SUMMARY] {json.dumps(report['summary'], ensure_ascii=False)}")
    print(f"[DONE] {rpt.name} md5={md5(rpt)}")
    conn.close()


if __name__ == "__main__":
    main()
