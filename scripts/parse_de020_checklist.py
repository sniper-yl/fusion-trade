# -*- coding: utf-8 -*-
"""DS-DE-020 S1: 结构化解析 DS-AR-015 口径补丁清单（只读原文，不改任何已有产物）。"""
import json, re, pathlib, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "虚拟团队/流转/口径补丁-DS-AR-015-stock_st_period缺口补口径-架构.md"
OUT = ROOT / "data/cninfo_st/backfill_de020"

SECTIONS = [
    ("2.1", "真状态变更", 48, 100, 43, ["idx","code","ann_date","title","verdict","eff_date","overlay","six_values","src"]),
    ("2.2", "无起点2014后撤销", 101, 211, 101, ["idx","code","ann_date","title","prior_status","eff_date","six_values","src"]),
    ("2.4", "非A股码剔除", 224, 314, 79, ["idx","raw_code","market_class","rule"]),
    ("3.1", "关闭断点", 317, 519, 193, None),
    ("3.2", "关闭债券", 520, 568, 39, None),
    ("3.3", "关闭预审", 569, 623, 45, None),
    ("3.4", "关闭边界", 624, 763, 128, None),
]

lines = SRC.read_text(encoding="utf-8").splitlines()
result = {"parsed_at": datetime.datetime.now().isoformat(timespec="seconds"),
          "source": str(SRC.relative_to(ROOT)), "source_lines": len(lines), "sections": {}}
ok = True
for sid, name, a, b, expected, cols in SECTIONS:
    seg = lines[a-1:b]
    rows = []
    for ln in seg:
        m = re.match(r"^\|\s*(\d+)\s*\|", ln)
        if not m:
            continue
        parts = [p.strip() for p in ln.split("|")]
        # parts[0] 为空，parts[1] = 序号
        fields = parts[1:]
        if fields and fields[-1] == "":
            fields = fields[:-1]
        rec = {"idx": int(m.group(1))}
        if cols:
            for i, cname in enumerate(cols[1:], start=1):
                rec[cname] = fields[i] if i < len(fields) else ""
        rows.append(rec)
    idxs = [r["idx"] for r in rows]
    contiguous = idxs == list(range(1, expected+1))
    ok &= (len(rows) == expected and contiguous)
    result["sections"][sid] = {"name": name, "expected": expected, "parsed": len(rows),
                               "contiguous": contiguous, "rows": rows}
    print(f"§{sid} {name}: 预期 {expected} / 解析 {len(rows)} / 编号连续={contiguous}", flush=True)
    if rows and cols:
        print("   样例:", {k: (v[:60] if isinstance(v,str) else v) for k,v in rows[0].items()}, flush=True)

# 红阳专项（§2.3 非表格）
result["section_2_3"] = {
    "name": "*ST红阳 sz.000525 在先段专项", "lines": lines[211:223],
    "rule": "允许五源补 2022-05-05 前 *ST 段起点；无源则维持 ST 段并 note 注明此前状态未知；不得伪造",
}
result["counts"] = {"need_backfill": 43+101+1, "confirm_exclude": 79, "need_total": 224,
                    "close_total": 193+39+45+128, "close_breakdown": [193,39,45,128]}
result["all_counts_ok"] = ok
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "checklist_parsed.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("ALL_COUNTS_OK:", ok, "->", OUT / "checklist_parsed.json", flush=True)
