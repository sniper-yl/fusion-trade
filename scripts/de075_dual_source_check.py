# -*- coding: utf-8 -*-
"""
DS-DE-075 双源对拍脚本
- 股东户数: 东财 stock_zh_a_gdhs_detail_em(symbol) vs 巨潮 stock_hold_num_cninfo(date)
- 限售解禁: 东财 stock_restricted_release_queue_em(symbol) vs 新浪 stock_restricted_release_queue_sina(symbol)
产出: data/de075/verify_dual_source.json (只登记实测一致率/差异率, 禁写"双源交叉验证通过")
边界: 只读拉取, 不写生产库, 不判 gate/admission
"""
import akshare as ak
import json, os, sys
import pandas as pd

OUT_DIR = r"D:\文档\WorkBuddy\FusionTrader\data\de075"
os.makedirs(OUT_DIR, exist_ok=True)

def norm_num(v):
    """数值归一: 去逗号/百分号/单位, 转 float; 无法解析返回 None"""
    if v is None:
        return None
    s = str(v).strip()
    if s in ("", "nan", "None", "-", "--"):
        return None
    # 移除常见单位与千分位
    s = s.replace(",", "").replace("%", "").replace("元", "").replace("股", "").replace("万元", "").replace("亿元", "")
    try:
        return float(s)
    except Exception:
        return None

def rel_diff(a, b):
    """相对差异率(百分比), 处理零分母"""
    if a is None or b is None:
        return None
    if a == 0 and b == 0:
        return 0.0
    if abs(b) < 1e-9:
        return None
    return abs(a - b) / abs(b) * 100.0

def date_str(v):
    """统一日期为 YYYY-MM-DD 字符串"""
    if v is None:
        return None
    s = str(v).strip()
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return s[:10]

# ============ 股东户数对拍 (东财 vs 巨潮) ============
def check_holdnum():
    # 样本: 20 只中小盘/纯 A 股(数据用途=沪深小盘股, 无 H/B 股口径干扰)
    syms = ["300059","300015","300124","300014","002475","002230","300308","300274",
            "603501","600031","000063","002415","600009","601166","000651","600276",
            "601012","300750","600000","000858"]
    periods = ["20240331","20240630","20240930"]
    # 东财: 按股票, 含 统计截止日/股东户数-本次/户均持股数量/股东户数公告日期
    em_records = []
    for s in syms:
        try:
            df = ak.stock_zh_a_gdhs_detail_em(symbol=s)
            for _, r in df.iterrows():
                em_records.append({
                    "code": str(r.get("代码","")).strip(),
                    "end_date": date_str(r.get("股东户数统计截止日")),
                    "holder": norm_num(r.get("股东户数-本次")),
                    "avg_shares": norm_num(r.get("户均持股数量")),
                    "pub_date": date_str(r.get("股东户数公告日期")),
                })
        except Exception as e:
            print(f"[EM] {s} ERR {e}", file=sys.stderr)
    # 巨潮: 按报告期, 含 证券代码/变动日期/本期股东人数/本期人均持股数量
    cn_records = []
    for p in periods:
        try:
            df = ak.stock_hold_num_cninfo(date=p)
            for _, r in df.iterrows():
                cn_records.append({
                    "code": str(r.get("证券代码","")).strip(),
                    "end_date": date_str(r.get("变动日期")),
                    "holder": norm_num(r.get("本期股东人数")),
                    "avg_shares": norm_num(r.get("本期人均持股数量")),
                })
        except Exception as e:
            print(f"[CN] {p} ERR {e}", file=sys.stderr)

    # 匹配: code + end_date 对齐
    cn_index = {}
    for rec in cn_records:
        cn_index[(rec["code"], rec["end_date"])] = rec

    matched = 0
    holder_agree = 0
    avg_agree = 0
    avg_diffs = []
    samples = []
    for e in em_records:
        key = (e["code"], e["end_date"])
        c = cn_index.get(key)
        if c is None:
            continue
        matched += 1
        # 股东户数: 精确一致
        if e["holder"] is not None and c["holder"] is not None:
            if abs(e["holder"] - c["holder"]) <= max(1, abs(c["holder"]) * 0.001):
                holder_agree += 1
        # 户均持股数量: 相对差 <= 1%
        d = rel_diff(e["avg_shares"], c["avg_shares"])
        if d is not None:
            avg_diffs.append(d)
            if d <= 1.0:
                avg_agree += 1
        samples.append({"code": e["code"], "end_date": e["end_date"],
                        "em_holder": e["holder"], "cn_holder": c["holder"],
                        "em_avg": e["avg_shares"], "cn_avg": c["avg_shares"],
                        "em_pub": e["pub_date"], "avg_diff_pct": round(d, 3) if d is not None else None})

    result = {
        "category": "DATA-051 股东户数",
        "source_a": "东方财富 stock_zh_a_gdhs_detail_em",
        "source_b": "巨潮资讯 stock_hold_num_cninfo",
        "sample_stocks": len(syms),
        "sample_periods": periods,
        "matched_pairs": matched,
        "holder_exact_agree": holder_agree,
        "holder_agree_rate_pct": round(holder_agree / matched * 100, 2) if matched else None,
        "avg_shares_tol1pct_agree": avg_agree,
        "avg_shares_agree_rate_pct": round(avg_agree / len(avg_diffs) * 100, 2) if avg_diffs else None,
        "avg_shares_median_diff_pct": round(sorted(avg_diffs)[len(avg_diffs)//2], 3) if avg_diffs else None,
        "avg_shares_max_diff_pct": round(max(avg_diffs), 3) if avg_diffs else None,
        "note": "只登记实测一致率, 不做'双源交叉验证通过'声明; 差异率=100-一致率",
    }
    # 按票统计一致率, 识别口径 outlier
    per_stock = {}
    for e in em_records:
        key = (e["code"], e["end_date"])
        c = cn_index.get(key)
        if c is None or e["holder"] is None or c["holder"] is None:
            continue
        st = per_stock.setdefault(e["code"], {"pairs": 0, "agree": 0})
        st["pairs"] += 1
        if abs(e["holder"] - c["holder"]) <= max(1, abs(c["holder"]) * 0.001):
            st["agree"] += 1
    per_stock_rate = {k: round(v["agree"] / v["pairs"] * 100, 1) for k, v in per_stock.items()}
    result["per_stock_agree_rate_pct"] = per_stock_rate
    # 保存抽样明细(前 60 条)
    with open(os.path.join(OUT_DIR, "de075_holdnum_samples.json"), "w", encoding="utf-8") as f:
        json.dump(samples[:60], f, ensure_ascii=False, indent=1)
    return result

# ============ 限售解禁对拍 (东财 vs 新浪) ============
def check_restrict():
    syms = ["600000","600519","000001","000002","300750","601318","600036",
            "000651","002594","688981","000725","601899","600030","000333",
            "600276","601012","002415","600009","601166","603288"]
    em_records = []
    for s in syms:
        try:
            df = ak.stock_restricted_release_queue_em(symbol=s)
            for _, r in df.iterrows():
                em_records.append({
                    "code": s,
                    "date": date_str(r.get("解禁时间")),
                    "qty": norm_num(r.get("解禁数量")),
                    "type": str(r.get("限售股类型","")).strip(),
                })
        except Exception as e:
            print(f"[EM-R] {s} ERR {e}", file=sys.stderr)
    sina_records = []
    for s in syms:
        try:
            df = ak.stock_restricted_release_queue_sina(symbol=s)
            for _, r in df.iterrows():
                code = str(r.get("代码","")).strip()
                sina_records.append({
                    "code": code[-6:] if len(code) >= 6 else code,
                    "date": date_str(r.get("解禁日期")),
                    # 新浪单位为万股, 东财为股 -> 归一为股
                    "qty": (norm_num(r.get("解禁数量")) or 0) * 10000 if norm_num(r.get("解禁数量")) is not None else None,
                    "pub_date": date_str(r.get("公告日期")),
                })
        except Exception as e:
            print(f"[SINA-R] {s} ERR {e}", file=sys.stderr)

    # 新浪按解禁日聚合(东财按解禁日已聚合; 新浪按上市批次拆多行 -> 求和对齐)
    sina_by_date = {}
    for rec in sina_records:
        key = (rec["code"], rec["date"])
        d = sina_by_date.setdefault(key, {"code": rec["code"], "date": rec["date"], "qty": 0.0, "pub_dates": set()})
        if rec["qty"] is not None:
            d["qty"] += rec["qty"]
        if rec["pub_date"]:
            d["pub_dates"].add(rec["pub_date"])
    sina_index = {k: {"code": v["code"], "date": v["date"], "qty": v["qty"],
                      "pub_date": sorted(v["pub_dates"])[0] if v["pub_dates"] else None}
                  for k, v in sina_by_date.items()}

    matched = 0
    qty_agree = 0
    qty_diffs = []
    samples = []
    for e in em_records:
        c = sina_index.get((e["code"], e["date"]))
        if c is None:
            continue
        matched += 1
        d = rel_diff(e["qty"], c["qty"])
        if d is not None:
            qty_diffs.append(d)
            if d <= 1.0:
                qty_agree += 1
        samples.append({"code": e["code"], "date": e["date"],
                        "em_qty": e["qty"], "sina_qty": c["qty"],
                        "em_type": e["type"], "sina_pub": c["pub_date"],
                        "qty_diff_pct": round(d, 3) if d is not None else None})

    result = {
        "category": "DATA-052 限售解禁",
        "source_a": "东方财富 stock_restricted_release_queue_em",
        "source_b": "新浪财经 stock_restricted_release_queue_sina",
        "sample_stocks": len(syms),
        "matched_pairs": matched,
        "qty_tol1pct_agree": qty_agree,
        "qty_agree_rate_pct": round(qty_agree / len(qty_diffs) * 100, 2) if qty_diffs else None,
        "qty_median_diff_pct": round(sorted(qty_diffs)[len(qty_diffs)//2], 3) if qty_diffs else None,
        "qty_max_diff_pct": round(max(qty_diffs), 3) if qty_diffs else None,
        "note": "只登记实测一致率, 不做'双源交叉验证通过'声明; 差异率=100-一致率",
    }
    with open(os.path.join(OUT_DIR, "de075_restrict_samples.json"), "w", encoding="utf-8") as f:
        json.dump(samples[:60], f, ensure_ascii=False, indent=1)
    return result

if __name__ == "__main__":
    res = {}
    res["holdnum"] = check_holdnum()
    res["restrict"] = check_restrict()
    with open(os.path.join(OUT_DIR, "verify_dual_source.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print(json.dumps(res, ensure_ascii=False, indent=2))
