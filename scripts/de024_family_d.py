# -*- coding: utf-8 -*-
"""DS-DE-024 · D 族 · 概念属性双源（补 DA-CMN 概念族）

源（PM-083 实测）：
- 本地 D:/new_tdx/T0002/hq_cache/tdx_blocks.json  (概念 269 / 行业 111 / stock_to_hy 5586)
- 东财 akshare: stock_board_concept_name_em() (531) + stock_board_concept_cons_em(symbol=板块名)

产物（只到暂存）：
- data/tdx_parsed/D_concept/tdx_concept.parquet     (block_name,block_code,code,source_tag)
- data/tdx_parsed/D_concept/tdx_industry_blocks.parquet  (industry 键，与 C 交叉校验)
- data/tdx_parsed/D_concept/em_concept_list.parquet  (531 板块)
- data/tdx_parsed/D_concept/em_concept_cons.parquet  (东财概念成分，断点续跑)
- c_d_crosscheck.json / dual_source_match.json        (对拍)

口径：概念板块为"当前快照"，无历史成分，不得用于历史回测"当时是否属于某概念"判定。
"""
from __future__ import annotations
import json
import time
import re
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
TDXB = Path(r"D:/new_tdx/T0002/hq_cache/tdx_blocks.json")
OUT = ROOT / "data" / "tdx_parsed" / "D_concept"
OUT.mkdir(parents=True, exist_ok=True)
PROGRESS = OUT / "em_concept_progress.json"


def norm_code(c: str) -> str:
    c = (c or "").strip()
    if "." in c:
        code, ex = c.split(".", 1)
        ex = ex.lower()
    else:
        code, ex = c, None
    if not code:
        return None
    if ex in ("sz", "sh", "bj"):
        return f"{ex}.{code}"
    # 推断
    if code[0] in "69":
        return f"sh.{code}"
    if code[0] == "8":
        return f"bj.{code}"
    return f"sz.{code}"


def parse_local():
    d = json.load(open(str(TDXB), encoding="utf-8", errors="ignore"))
    concept = d.get("concept", {})
    rows = []
    for bk, v in concept.items():
        bcode = v.get("block_code") if isinstance(v, dict) else None
        stocks = v.get("stocks", []) if isinstance(v, dict) else (v if isinstance(v, list) else [])
        for s in stocks:
            nc = norm_code(s)
            if nc:
                rows.append({"block_name": bk, "block_code": bcode, "code": nc, "source_tag": "tdx_local"})
    # industry 键
    industry = d.get("industry", {})
    ind_rows = []
    for bk, v in industry.items():
        bcode = v.get("block_code") if isinstance(v, dict) else None
        stocks = v.get("stocks", []) if isinstance(v, dict) else (v if isinstance(v, list) else [])
        for s in stocks:
            nc = norm_code(s)
            if nc:
                ind_rows.append({"block_name": bk, "block_code": bcode, "code": nc, "source_tag": "tdx_local"})
    stock_to_hy = d.get("stock_to_hy", {})
    return rows, ind_rows, stock_to_hy


def fuzzy_match(name: str, candidates: set):
    """返回候选中与该名最相似（包含/被包含/去非中文字符相等）的板块名集合。"""
    n = re.sub(r"[^一-鿿A-Za-z0-9]", "", name)
    hits = set()
    for c in candidates:
        c2 = re.sub(r"[^一-鿿A-Za-z0-9]", "", c)
        if not n or not c2:
            continue
        if n == c2 or n in c2 or c2 in n:
            hits.add(c)
    return hits


def main():
    import akshare as ak
    rows, ind_rows, stock_to_hy = parse_local()
    pq.write_table(pa.table({
        "block_name": [r["block_name"] for r in rows],
        "block_code": [r["block_code"] for r in rows],
        "code": [r["code"] for r in rows],
        "source_tag": [r["source_tag"] for r in rows],
    }), OUT / "tdx_concept.parquet")
    pq.write_table(pa.table({
        "block_name": [r["block_name"] for r in ind_rows],
        "block_code": [r["block_code"] for r in ind_rows],
        "code": [r["code"] for r in ind_rows],
        "source_tag": [r["source_tag"] for r in ind_rows],
    }), OUT / "tdx_industry_blocks.parquet")

    tdx_blocks = sorted({r["block_name"] for r in rows})
    print(f"[local] tdx concept blocks={len(tdx_blocks)} members={len(rows)}; industry blocks={len(ind_rows)}")

    # ---- 东财：板块列表 ----
    df_list = ak.stock_board_concept_name_em()
    cols = list(df_list.columns)
    name_col = "板块名称" if "板块名称" in cols else cols[0]
    code_col = "板块代码" if "板块代码" in cols else cols[1]
    em_blocks = []
    for _, row in df_list.iterrows():
        em_blocks.append({"block_name": str(row[name_col]), "block_code": str(row[code_col])})
    pq.write_table(pa.table({
        "block_name": [b["block_name"] for b in em_blocks],
        "block_code": [b["block_code"] for b in em_blocks],
    }), OUT / "em_concept_list.parquet")
    print(f"[em] concept list blocks={len(em_blocks)}")

    # ---- 东财：逐板块成分（断点续跑）----
    prog = json.loads(PROGRESS.read_text(encoding="utf-8")) if PROGRESS.exists() else {}
    done = set(prog.get("done", []))
    all_cons = prog.get("rows", [])
    em_block_names = [b["block_name"] for b in em_blocks]
    todo = [n for n in em_block_names if n not in done]
    print(f"[em] total={len(em_block_names)} done={len(done)} todo={len(todo)}")
    for i, bname in enumerate(todo, 1):
        try:
            df = ak.stock_board_concept_cons_em(symbol=bname)
            ccols = list(df.columns)
            ccode = "代码" if "代码" in ccols else ccols[0]
            for _, row in df.iterrows():
                nc = norm_code(str(row[ccode]))
                if nc:
                    all_cons.append({"block_name": bname, "code": nc, "source_tag": "em_concept"})
        except Exception as e:  # noqa
            print(f"  [em] 板块 {bname} 失败: {e}")
        done.add(bname)
        if i % 20 == 0 or i == len(todo):
            prog = {"done": list(done), "rows": all_cons}
            PROGRESS.write_text(json.dumps(prog, ensure_ascii=False), encoding="utf-8")
            print(f"  [em] {i}/{len(todo)} 累计成分 {len(all_cons)}")
        time.sleep(0.3)
    prog = {"done": list(done), "rows": all_cons}
    PROGRESS.write_text(json.dumps(prog, ensure_ascii=False), encoding="utf-8")
    pq.write_table(pa.table({
        "block_name": [r["block_name"] for r in all_cons],
        "code": [r["code"] for r in all_cons],
        "source_tag": [r["source_tag"] for r in all_cons],
    }), OUT / "em_concept_cons.parquet")
    print(f"[em] cons done total={len(all_cons)}")

    # ---- 双源对拍 ----
    em_names = set(em_block_names)
    both = [b for b in tdx_blocks if fuzzy_match(b, em_names)]
    only_local = [b for b in tdx_blocks if not fuzzy_match(b, em_names)]
    only_em = [b for b in em_names if not fuzzy_match(b, set(tdx_blocks))]
    match_report = {
        "tdx_blocks": len(tdx_blocks),
        "em_blocks": len(em_blocks),
        "matched": len(both),
        "only_local": len(only_local),
        "only_em": len(only_em),
        "sample_only_local": only_local[:15],
        "sample_only_em": only_em[:15],
    }
    (OUT / "dual_source_match.json").write_text(json.dumps(match_report, ensure_ascii=False, indent=2))

    # ---- 概念 vs C 行业交叉校验（industry 键对照 stock_industry）----
    c_path = ROOT / "data" / "tdx_parsed" / "C_industry" / "stock_industry.parquet"
    cross = {}
    if c_path.exists():
        ct = pq.read_table(str(c_path)).to_pydict()
        c_map = {r[0]: r[1] for r in zip(ct["code"], ct["tdx_industry_code"])}  # code->tdx_code
        # stock_to_hy: 本地对 每只票给的 industry 代码（如 Txxxx），对照 C 的 tdx_industry_code
        match = mismatch = 0
        for stk, hy in stock_to_hy.items():
            nc = norm_code(stk)
            if not nc:
                continue
            c_code = c_map.get(nc)
            if c_code is None:
                continue
            if c_code == hy:
                match += 1
            else:
                mismatch += 1
        cross = {"stock_to_hy_total": len(stock_to_hy),
                 "matched_with_C": match, "mismatched": mismatch,
                 "match_rate": round(match / (match + mismatch), 4) if (match + mismatch) else None}
    (OUT / "c_d_crosscheck.json").write_text(json.dumps(cross, ensure_ascii=False, indent=2))
    print(json.dumps({"dual_source": match_report, "c_d_cross": cross}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
