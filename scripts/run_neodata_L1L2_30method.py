# -*- coding: utf-8 -*-
"""neodata L1/L2 逐票对拍（修正版）：对 30 条「方法覆盖」样本补齐第①②层。

以 neodata 权威字段 dividend_plan 文本解析 送/转(sg) / 配(pg) / 派(h)，
与本地 gbbq 参数逐票比对。同一 ex_dividend_date 的多条记录（拆分/重复）合并解析。
只读：neodata 会话级工具落盘的 3 个 JSON 文件 + 既有 spotcheck CSV。
不写库、不改 src、不跑 gate。
"""
import json, csv, os, glob, re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# #84 §五 第4条：原始 neodata JSON 已复制到项目内 data/neodata_raw/，
# 脱离外部会话临时目录，使 30 条逐票对拍可长期复现（R7）。
TOOL_DIR = os.path.join(ROOT, "data", "neodata_raw")
SPOT = os.path.join(ROOT, "data", "adjfactor_songpei_spotcheck.csv")
OUT = os.path.join(ROOT, "data", "adjfactor_neodata_L1L2_30method.csv")

def load_neodata():
    ev = {}
    for fn in glob.glob(os.path.join(TOOL_DIR, "mcp-neodata-dividend-*.txt")):
        try:
            with open(fn, encoding="utf-8") as f:
                obj = json.loads(f.read())
        except Exception as e:
            print("skip", fn, e); continue
        arr = obj.get("result") if isinstance(obj, dict) else obj
        if not isinstance(arr, list):
            continue
        for r in arr:
            code = r.get("stock_code")
            if not code:
                continue
            ev.setdefault(code, []).append({
                "ex": str(r.get("ex_dividend_date") or "").strip(),
                "plan": str(r.get("dividend_plan") or ""),
                "name": r.get("stock_name"),
            })
    return ev

def parse_plan(plan):
    """返回 (sg_total, pg, h)。送+转 合并为 sg；配 为 pg；派 为 h。单位均为 per-10。"""
    sg = 0.0; pg = 0.0; h = 0.0
    if "不分配" in plan and "不转增" in plan:
        return 0.0, 0.0, 0.0
    # 送 X 股 / 转增 X 股 / 转 X 股
    for m in re.finditer(r"(送|转|转增)\s*([\d.]+)\s*股", plan):
        sg += float(m.group(2))
    # 配 X 股
    for m in re.finditer(r"配\s*([\d.]+)\s*股", plan):
        pg += float(m.group(1))
    # 派 X 元 / 派 X 元(含税)
    for m in re.finditer(r"派\s*([\d.]+)\s*元", plan):
        h += float(m.group(1))
    return sg, pg, h

def to_yyyymmdd(d):
    return str(d).replace("-", "").strip()

def main():
    ev = load_neodata()
    rows = []
    with open(SPOT, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["L1_event_date"] != "方法覆盖":
                continue
            code = r["code"]
            edate = to_yyyymmdd(r["event_date"])
            lh = float(r["local_hongli"] or 0); ls = float(r["local_songgu"] or 0); lp = float(r["local_peigu"] or 0)
            ncode = code.split(".")[-1] + (".SH" if code.startswith("sh.") else ".SZ")
            nev = ev.get(ncode, [])
            names = sorted(set(e["name"] for e in nev if e["name"]))
            m = [e for e in nev if e["ex"] == edate]
            if m:
                # 同一 ex 日的多条记录：完全相同的 plan 视为重复（计一次）；
                # 不同的 plan（事件拆分）则合并解析。
                seen = []
                for e in m:
                    if e["plan"] not in seen:
                        seen.append(e["plan"])
                csg = cpg = ch = 0.0
                plans = []
                for pl in seen:
                    s, p, h = parse_plan(pl)
                    csg += s; cpg += p; ch += h
                    plans.append(pl)
                d_sg = abs(ls - csg); d_pg = abs(lp - cpg); d_h = abs(lh - ch)
                L1 = "MATCH"
                if d_sg < 1e-6 and d_pg < 1e-6 and d_h < 1e-6:
                    L2 = "MATCH"
                elif d_sg <= 0.05 and d_pg <= 0.05 and d_h <= 0.05:
                    L2 = "CLOSE"
                else:
                    L2 = "DIFF"
                note = f"neodata={names[0] if names else '?'} ex={edate} plan={'|'.join(plans)} | 解析sg={csg} pg={cpg} h={ch} vs 本地sg={ls} pg={lp} h={lh} (Δsg={d_sg:.4f} Δpg={d_pg:.4f} Δh={d_h:.4f})"
                label = "B(neodata逐票对拍MATCH,AD-023)" if L2 == "MATCH" else f"B(neodata逐票对拍{L2},AD-023)"
            else:
                L1 = "GAP"; L2 = "GAP"
                if not nev:
                    note = "neodata 无该代码历史除权事件（代码映射差异或历史未覆盖）"
                else:
                    xs = sorted(x["ex"] for x in nev if x["ex"])
                    note = f"neodata 有{len(nev)}条但无 ex={edate} 事件（最早 ex={xs[0]}，公司={names[0] if names else '?'}）；历史缺口"
                label = "B(不可得:neodata无该历史事件,AD-023)"
            rows.append({
                "code": code, "event_date": r["event_date"], "in_whitelist": r["in_whitelist"],
                "local_h": lh, "local_sg": ls, "local_pg": lp,
                "L1_event_date": L1, "L2_params": L2, "source_label": label, "note": note,
            })
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["code","event_date","in_whitelist","local_h","local_sg","local_pg","L1_event_date","L2_params","source_label","note"])
        w.writeheader(); w.writerows(rows)
    c1 = Counter(r["L1_event_date"] for r in rows)
    c2 = Counter(r["L2_params"] for r in rows)
    print("== 30 方法覆盖 neodata 逐票 L1/L2 对拍（修正版，解析 dividend_plan）==")
    print("L1:", dict(c1)); print("L2:", dict(c2))
    for r in rows:
        print(f"  {r['code']} {r['event_date']} L1={r['L1_event_date']} L2={r['L2_params']} | {r['note'][:110]}")

if __name__ == "__main__":
    main()
