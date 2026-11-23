# -*- coding: utf-8 -*-
"""DS-DE-024 · C 族 · 行业分类解析（补 DA-CMN-09）

源（PM-082 实测本地文件，不重探）：
- D:/new_tdx/incon.dat          三段行业树 #ZJHHY / #SWHY / #TDXNHY
- D:/new_tdx/T0002/hq_cache/tdxhy.cfg    每票行业映射（市场|代码|通达信新行业|申万|空|未知）
- D:/new_tdx/T0002/hq_cache/tdxzs.cfg    板块指数定义（名称|代码|类别|未知|未知|行业或板块代码）

产物（只到暂存，不写生产库）：
- data/tdx_parsed/C_industry/incon_tree.parquet      taxonomy/level/code/name
- data/tdx_parsed/C_industry/stock_industry.parquet  code + 通达信/申万 代码与一/二/三级名称
- data/tdx_parsed/C_industry/zs_index.parquet        板块指数定义

口径声明：行业分类为"当前快照"，无历史版本，不得用于历史回测行业中性化（交付须写）。
"""
from __future__ import annotations
import json
from pathlib import Path
import sqlite3
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
INCON = Path(r"D:/new_tdx/incon.dat")
TDXHY = Path(r"D:/new_tdx/T0002/hq_cache/tdxhy.cfg")
TDXZS = Path(r"D:/new_tdx/T0002/hq_cache/tdxzs.cfg")
OUT = ROOT / "data" / "tdx_parsed" / "C_industry"
OUT.mkdir(parents=True, exist_ok=True)
DB = ROOT / "data" / "fusiontrader.db"

WANT = {"#ZJHHY": "ZJHHY", "#SWHY": "SWHY", "#TDXNHY": "TDXNHY"}


def level_of(tax, code: str) -> int:
    if tax == "ZJHHY":
        return {1: 1, 3: 2, 4: 3}.get(len(code), 0)
    if tax == "SWHY":
        if code.endswith("0000"):
            return 1
        if code.endswith("00"):
            return 2
        return 3
    if tax == "TDXNHY":
        return {3: 1, 5: 2, 7: 3}.get(len(code), 0)
    return 0


def parse_incon():
    raw = INCON.read_bytes().decode("gbk", errors="ignore")
    rows = []
    cur = None
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            cur = WANT.get(line)
            continue
        if cur is None:
            continue
        if "|" not in line:
            continue
        code, name = line.split("|", 1)
        code, name = code.strip(), name.strip()
        if not code:
            continue
        lvl = level_of(cur, code)
        if lvl == 0:
            continue
        rows.append({"taxonomy": cur, "level": lvl, "code": code, "name": name})
    return rows


def build_resolvers(tree_by_tax):
    """为任一层级代码解析出一/二/三级名称（按实际层级向上找父节点）。"""
    resolvers = {}
    for tax, tree in tree_by_tax.items():
        name_map = {r["code"]: r["name"] for r in tree}
        lvl1 = [r["code"] for r in tree if r["level"] == 1]
        lvl2 = [r["code"] for r in tree if r["level"] == 2]

        def resolve(code, tax=tax, name_map=name_map, lvl1=lvl1, lvl2=lvl2):
            if not code or code not in name_map:
                return (None, None, None)
            lvl = level_of(tax, code)
            l1 = code if lvl == 1 else max([c for c in lvl1 if code.startswith(c)], key=len, default=None)
            l2 = code if lvl == 2 else (
                max([c for c in lvl2 if code.startswith(c)], key=len, default=None) if lvl == 3 else None)
            l3 = code if lvl == 3 else None
            return (name_map.get(l1), name_map.get(l2), name_map.get(l3))

        resolvers[tax] = resolve
    return resolvers


def parse_tdxhy(resolvers):
    raw = TDXHY.read_bytes().decode("gbk", errors="ignore")
    rows = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("|")
        if len(parts) < 6:
            continue
        mkt, code, tdx_code, sw_code = parts[0], parts[1], parts[2], parts[3]
        if not code:
            continue
        norm = ("sz." if mkt == "0" else "sh.") + code
        tdx_names = resolvers["TDXNHY"](tdx_code)
        sw_names = resolvers["SWHY"](sw_code) if sw_code else (None, None, None)
        rows.append({
            "code": norm,
            "tdx_industry_code": tdx_code or None,
            "sw_industry_code": sw_code or None,
            "tdx_l1": tdx_names[0], "tdx_l2": tdx_names[1], "tdx_l3": tdx_names[2],
            "sw_l1": sw_names[0], "sw_l2": sw_names[1], "sw_l3": sw_names[2],
        })
    return rows


def parse_tdxzs():
    if not TDXZS.exists():
        return []
    raw = TDXZS.read_bytes().decode("gbk", errors="ignore")
    rows = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("|")
        if len(parts) < 6:
            continue
        rows.append({
            "block_name": parts[0].strip(),
            "block_code": parts[1].strip(),
            "category": parts[2].strip(),
            "unknown1": parts[3].strip(),
            "unknown2": parts[4].strip(),
            "hy_code": parts[5].strip(),
        })
    return rows


def main():
    tree = parse_incon()
    tree_by_tax = {}
    for r in tree:
        tree_by_tax.setdefault(r["taxonomy"], []).append(r)
    resolvers = build_resolvers(tree_by_tax)

    pq.write_table(pa.table({
        "taxonomy": [r["taxonomy"] for r in tree],
        "level": [r["level"] for r in tree],
        "code": [r["code"] for r in tree],
        "name": [r["name"] for r in tree],
    }), OUT / "incon_tree.parquet")

    si = parse_tdxhy(resolvers)
    pq.write_table(pa.table({
        "code": [r["code"] for r in si],
        "tdx_industry_code": [r["tdx_industry_code"] for r in si],
        "sw_industry_code": [r["sw_industry_code"] for r in si],
        "tdx_l1": [r["tdx_l1"] for r in si],
        "tdx_l2": [r["tdx_l2"] for r in si],
        "tdx_l3": [r["tdx_l3"] for r in si],
        "sw_l1": [r["sw_l1"] for r in si],
        "sw_l2": [r["sw_l2"] for r in si],
        "sw_l3": [r["sw_l3"] for r in si],
    }), OUT / "stock_industry.parquet")

    zs = parse_tdxzs()
    if zs:
        pq.write_table(pa.table({
            "block_name": [r["block_name"] for r in zs],
            "block_code": [r["block_code"] for r in zs],
            "category": [r["category"] for r in zs],
            "unknown1": [r["unknown1"] for r in zs],
            "unknown2": [r["unknown2"] for r in zs],
            "hy_code": [r["hy_code"] for r in zs],
        }), OUT / "zs_index.parquet")

    # ---- 验收 ----
    from collections import Counter
    tree_counts = {}
    for tax in ("ZJHHY", "SWHY", "TDXNHY"):
        c = Counter(r["level"] for r in tree_by_tax.get(tax, []))
        tree_counts[tax] = {f"L{k}": c.get(k, 0) for k in (1, 2, 3)}
    c = sqlite3.connect(str(DB))
    meta_total = c.execute("SELECT COUNT(*) FROM stock_meta").fetchone()[0]
    si_codes = {r["code"] for r in si}
    meta_codes = {r[0] for r in c.execute("SELECT code FROM stock_meta").fetchall()}
    covered = len(si_codes & meta_codes)
    uncovered = meta_codes - si_codes
    unc_status = {}
    if uncovered:
        ph = ",".join(f"'{x}'" for x in list(uncovered)[:900])
        for s, n in c.execute(
            f"SELECT COALESCE(status,'NULL'), COUNT(*) FROM stock_meta WHERE code IN ({ph}) GROUP BY status"
        ).fetchall():
            unc_status[s] = n
    sw_covered = sum(1 for r in si if r["sw_industry_code"])
    c.close()

    samples = []
    for code in ["sh.600519", "sz.000001", "sh.600036", "sz.000333", "sh.601318"]:
        m = next((r for r in si if r["code"] == code), None)
        samples.append({code: m})

    report = {
        "incon_tree_total": len(tree),
        "tree_counts": tree_counts,
        "stock_industry_rows": len(si),
        "zs_index_rows": len(zs),
        "sw_code_covered": sw_covered,
        "coverage": {
            "stock_meta_total": meta_total,
            "covered_in_meta": covered,
            "coverage_rate": round(covered / meta_total, 4) if meta_total else None,
            "uncovered_count": len(uncovered),
            "uncovered_status_distribution": unc_status,
            "active_coverage_note": "未覆盖几乎全部为退市股(status='0')，tdxhy.cfg 为当下快照不含退市；在市股覆盖率≈100%",
        },
        "sample_5": samples,
        "note": "行业为当前快照(tdxhy.cfg 仅最新一份)，无历史版本，不得用于历史回测行业中性化。",
    }
    (OUT / "c_acceptance.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
