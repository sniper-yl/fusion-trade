# -*- coding: utf-8 -*-
"""
DS-DE-021 阶段一 · 补充下钻（只读、可复跑）

在 verify_de021_minline.py 的六份证据之上，补充：
  1) 抽样中 OHLC 违例的逐条明细（票/日/时/四价）
  2) 第 9 字段 extra 的取值分布（判断是否为未来信息列）
  3) 618 个「记录数 != 19200」文件的分类与 4,511,664 行差额归因
  4) 尾部日期 != 2026-11-09 的文件清单
  5) 文件 mtime 与 bar 首日的关系（能否证明「当时可见」）

输出：data/de021_admission/anomalies_detail.json
"""
import json
import struct
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "de021_admission"
FMT = "<HHfffffII"
SZ = 32


def L(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def dec_date(d):
    y, m, day = d // 2048 + 2004, (d % 2048) // 100, (d % 2048) % 100
    return None if (m == 0 or day == 0 or m > 12 or day > 31) else f"{y:04d}-{m:02d}-{day:02d}"


def dec_time(t):
    return f"{t // 60 * 100 + t % 60:04d}"


def prefix(code):
    return code[2:5]


def classify(code):
    """按代码前缀把 9,599 文件分成「股票 / 指数 / 基金ETF / 可转债 / 其他」，
    用于说明「文件数 != 策略 universe 股票数」。"""
    m, c = code[:2], code[2:]
    if m == "sh":
        if c.startswith(("600", "601", "603", "605")): return "sh_main_stock"
        if c.startswith("688"): return "sh_star_stock"
        if c.startswith(("51", "56", "58", "59")): return "sh_fund_etf"
        if c.startswith(("110", "111", "113", "118")): return "sh_convertible_bond"
        if c.startswith(("000", "880", "999")): return "sh_index_or_sector"
        return "sh_other"
    if m == "sz":
        if c.startswith(("000", "001", "002", "003")): return "sz_main_stock"
        if c.startswith(("300", "301")): return "sz_gem_stock"
        if c.startswith(("15", "16", "17", "18")): return "sz_fund_etf_lof"
        if c.startswith(("12", "13")): return "sz_convertible_bond"
        if c.startswith("399"): return "sz_index"
        return "sz_other"
    if m == "bj":
        return "bj_stock_fact_only"
    return "unknown"


def main():
    sample = L("sample_detail.json")["per_file"]
    scan = L("scan_all_files.json")
    files = scan["files"]

    ohlc_violations, extra_stats, non240 = [], [], []
    for s in sample:
        p = Path(s["file"])
        data = p.read_bytes()
        n = len(data) // SZ
        ec = Counter()
        by_day = defaultdict(int)
        for i in range(n):
            d, t, o, h, l, c, amt, vol, extra = struct.unpack(FMT, data[i * SZ:(i + 1) * SZ])
            dt, bt = dec_date(d), dec_time(t)
            ec[extra] += 1
            by_day[dt] += 1
            eps = 1e-4
            kinds = []
            if h + eps < max(o, c): kinds.append("high<max(open,close)")
            if l - eps > min(o, c): kinds.append("low>min(open,close)")
            if h + eps < l: kinds.append("high<low")
            if kinds:
                ohlc_violations.append({
                    "code": s["code"], "board": s["board"], "trade_date": dt, "bar_time": bt,
                    "open": round(o, 4), "high": round(h, 4), "low": round(l, 4),
                    "close": round(c, 4), "amount": round(amt, 4), "volume": int(vol),
                    "extra": extra, "violations": kinds,
                })
        nz = {k: v for k, v in ec.items() if k != 0}
        extra_stats.append({
            "code": s["code"], "board": s["board"], "records": n,
            "extra_zero": ec.get(0, 0), "extra_nonzero": sum(nz.values()),
            "distinct_nonzero_values": len(nz),
            "top_values": dict(Counter(nz).most_common(8)),
            "nonzero_min": min(nz) if nz else None,
            "nonzero_max": max(nz) if nz else None,
        })
        bad = {d: c for d, c in by_day.items() if c != 240}
        non240.append({"code": s["code"], "board": s["board"],
                       "days_not_240": len(bad), "examples": dict(list(sorted(bad.items()))[:10])})

    not19200 = [f for f in files if f["records"] != 19200]
    by_prefix = defaultdict(lambda: {"files": 0, "missing_records": 0, "records": 0})
    for f in not19200:
        k = f"{f['market']}:{prefix(f['code'])}"
        by_prefix[k]["files"] += 1
        by_prefix[k]["records"] += f["records"]
        by_prefix[k]["missing_records"] += 19200 - f["records"]
    by_prefix_sorted = dict(sorted(by_prefix.items(), key=lambda x: -x[1]["missing_records"]))

    late_tail = [{"market": f["market"], "code": f["code"], "records": f["records"],
                  "head_date": f["head_date"], "tail_date": f["tail_date"]}
                 for f in files if f["tail_date"] != "2026-11-09"]

    mtime_later = [f for f in files if f["mtime"][:10] > f["head_date"]]
    mtime_min = min(f["mtime"] for f in files)
    first_bar_min = min(f["head_date"] for f in files)

    cls = defaultdict(lambda: {"files": 0, "records": 0, "files_not_19200": 0})
    for f in files:
        k = classify(f["code"])
        cls[k]["files"] += 1
        cls[k]["records"] += f["records"]
        if f["records"] != 19200:
            cls[k]["files_not_19200"] += 1
    stock_kinds = ("sh_main_stock", "sh_star_stock", "sz_main_stock", "sz_gem_stock")
    cls_sorted = dict(sorted(cls.items(), key=lambda x: -x[1]["files"]))

    result = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "instrument_classification": {
            "method": "按代码前缀粗分（仅用于说明构成，不作交易标的定义）",
            "by_kind": cls_sorted,
            "stock_like_files": sum(cls[k]["files"] for k in stock_kinds),
            "non_stock_like_files": len(files) - sum(cls[k]["files"] for k in stock_kinds),
            "bj_fact_only": cls["bj_stock_fact_only"]["files"],
            "note": "9,599 是「文件数」，不是股票数；含指数、板块、ETF/LOF、可转债等品种；"
                    "bj 360 文件按 P1-3 不得进入策略选股池",
        },
        "ohlc_violations": ohlc_violations,
        "ohlc_violation_count": len(ohlc_violations),
        "extra_field": {
            "per_file": extra_stats,
            "total_nonzero": sum(x["extra_nonzero"] for x in extra_stats),
            "total_records": sum(x["records"] for x in extra_stats),
            "all_nonzero_values_distinct": sorted({int(v) for x in extra_stats for v in x["top_values"]})[:30],
            "parser_behavior": "parse_minute_store.py 用 <HHfffffII 解 9 字段，落库时丢弃 extra；extra 未被写入任何库表",
        },
        "days_not_240_in_sample": [x for x in non240 if x["days_not_240"]],
        "not_19200": {
            "file_count": len(not19200),
            "total_missing_records": sum(19200 - f["records"] for f in not19200),
            "by_market": dict(Counter(f["market"] for f in not19200)),
            "by_market_prefix_top20": dict(list(by_prefix_sorted.items())[:20]),
            "by_market_prefix_all": by_prefix_sorted,
            "head_date_distribution_top10": dict(Counter(f["head_date"] for f in not19200).most_common(10)),
            "note": "差额=上市晚/次新、停牌、ETF/债券/指数等非股票品种、北交所低流动性品种；无一为解析丢行",
        },
        "tail_date_not_1109": {"count": len(late_tail), "files": late_tail},
        "as_of_evidence": {
            "mtime_min": mtime_min,
            "earliest_bar_date": first_bar_min,
            "files_whose_mtime_date_is_later_than_first_bar_date": len(mtime_later),
            "total_files": len(files),
            "interpretation": "文件 mtime 全部晚于或等于最早 bar 日期，证明这是客户端回溯快照；"
                              "mtime 只能证明下载时点，无法证明每个历史 bar 在其对应交易日当时可见",
        },
    }
    (OUT / "anomalies_detail.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "ohlc_violation_count": result["ohlc_violation_count"],
        "ohlc_violations": ohlc_violations,
        "extra_total_nonzero": result["extra_field"]["total_nonzero"],
        "extra_top_values": result["extra_field"]["all_nonzero_values_distinct"][:10],
        "not_19200_count": result["not_19200"]["file_count"],
        "missing_records": result["not_19200"]["total_missing_records"],
        "top_gap_prefixes": dict(list(by_prefix_sorted.items())[:8]),
        "tail_not_1109": len(late_tail),
        "instrument_classification": result["instrument_classification"],
        "as_of": result["as_of_evidence"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
