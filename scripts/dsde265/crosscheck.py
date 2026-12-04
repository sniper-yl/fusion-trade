#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-265 · E3 双源对拍

① 同源不同接口：东财 detail（已入库）vs 东财 queue（逐票抽样 ≥20 票，≥1.0s/票 节流）
   —— 解禁日期一致率 + 解禁数量一致率（容差 rel≤1e-4）
② 跨源一次留痕：新浪未来批次（已入库 source=sina_queue_akshare）
   vs 东财 detail 未来段（现拉一次）—— 记录映射即退役（DS-DE-264 R7 对拍降级口径）
"""
from __future__ import annotations
import datetime
import sqlite3
import time
import akshare as ak

from common import PROD_DB, EVID, log, write_json

N_SAMPLE = 20
TOL_REL = 1e-4  # 0.01%


def db_rows(source_tag: str | None = None) -> list:
    con = sqlite3.connect(f"file:{PROD_DB.as_posix()}?mode=ro", uri=True)
    q = "SELECT code, trade_date, volume FROM stock_unlock"
    args = []
    if source_tag:
        q += " WHERE source_tag=?"
        args.append(source_tag)
    rows = con.execute(q, args).fetchall()
    con.close()
    return rows


def main():
    EVID.mkdir(parents=True, exist_ok=True)

    # —— ① detail vs queue（同源不同接口）——
    em_rows = db_rows("em_detail_akshare")
    by_code = {}
    for c, d, v in em_rows:
        by_code.setdefault(c, []).append((d, v))
    # 抽样：有 ≥2 条记录的票优先（对拍更有区分度），取 20 票
    sample = sorted([c for c, rs in by_code.items() if len(rs) >= 2])[:N_SAMPLE]
    if len(sample) < N_SAMPLE:
        sample = sorted(by_code.keys())[:N_SAMPLE]
    log(f"① detail vs queue 抽样 {len(sample)} 票（≥1.0s/票 节流）")

    cmp_rows, match_date = [], 0
    total_pairs = 0
    for i, code in enumerate(sample, 1):
        num = code.split(".")[1]
        t0 = time.time()
        try:
            df = ak.stock_restricted_release_queue_em(symbol=num)
        except Exception as e:
            cmp_rows.append({"code": code, "verdict": "SOURCE_ERROR",
                             "error": f"{type(e).__name__}: {e}"[:150]})
            time.sleep(1.0)
            continue
        q_map = {}
        for _, r in df.iterrows():
            d = str(r.get("解禁时间"))[:10]
            q_map[d] = float(r.get("解禁数量")) if r.get("解禁数量") is not None else None
        d_map = dict(by_code.get(code, []))
        common_dates = sorted(set(q_map) & set(d_map))
        only_db = sorted(set(d_map) - set(q_map))
        only_q = sorted(set(q_map) - set(d_map))
        date_hit = len(common_dates)
        total_pairs += len(d_map)
        match_date += date_hit
        qty_match = qty_total = 0
        for d in common_dates:
            a, b = d_map[d], q_map[d]
            if a is None or b is None:
                continue
            qty_total += 1
            rel = abs(a - b) / max(abs(b), 1.0)
            if rel <= TOL_REL:
                qty_match += 1
        cmp_rows.append({
            "code": code, "ms": round((time.time() - t0) * 1000, 1),
            "db_rows": len(d_map), "queue_rows": len(q_map),
            "common_dates": date_hit, "only_db": only_db, "only_queue": only_q,
            "qty_match": qty_match, "qty_total": qty_total,
            "qty_match_rate": round(qty_match / qty_total, 4) if qty_total else None,
        })
        log(f"  [{i}/{len(sample)}] {code}: db={len(d_map)} queue={len(q_map)} "
            f"common={date_hit} qty {qty_match}/{qty_total} ({cmp_rows[-1]['qty_match_rate']})")
        time.sleep(1.0)  # ≥1.0s/票

    detail_queue = {
        "sample_size": len(sample), "tolerance_rel": TOL_REL,
        "date_pairs_total_db": total_pairs, "date_common": match_date,
        "date_match_rate": round(match_date / total_pairs, 4) if total_pairs else None,
        "rows": cmp_rows,
        "note": "同源不同接口对拍（EM detail vs EM queue）；qty 容差 rel≤1e-4",
    }
    write_json("e3_detail_vs_queue.json", detail_queue)
    log(f"① 完成: 日期匹配率 {detail_queue['date_match_rate']}")

    # —— ② 跨源：新浪未来段 vs 东财 detail 未来段（一次留痕即退役）——
    sina_rows = db_rows("sina_queue_akshare")
    log(f"② 跨源对拍: 库内新浪 {len(sina_rows)} 行 vs 现拉东财未来段")
    try:
        em_future = ak.stock_restricted_release_detail_em(
            start_date="20261204", end_date="20270604")
        em_f_map = {}
        SH = ("600", "601", "603", "605", "688", "689")
        SZ = ("000", "001", "002", "003", "300", "301", "302")
        for _, r in em_future.iterrows():
            c6 = str(r["股票代码"]).zfill(6)
            if c6.startswith(SH):
                code = f"sh.{c6}"
            elif c6.startswith(SZ):
                code = f"sz.{c6}"
            else:
                continue
            em_f_map[(code, str(r["解禁时间"])[:10])] = r.get("解禁数量")
    except Exception as e:
        em_f_map = None
        log(f"东财未来段拉取失败: {e}")

    cross = []
    for c, d, v in sina_rows:
        a = v
        b = em_f_map.get((c, d)) if em_f_map else "FETCH_ERROR"
        if b == "FETCH_ERROR":
            cross.append({"code": c, "date": d, "sina_qty": a, "em_qty": b,
                          "verdict": "EM_FETCH_ERROR"})
            continue
        if b is None or b != b:
            cross.append({"code": c, "date": d, "sina_qty": a, "em_qty": None,
                          "verdict": "EM_NO_ROW"})
            continue
        rel = abs(a - float(b)) / max(abs(float(b)), 1.0)
        cross.append({"code": c, "date": d, "sina_qty": a, "em_qty": float(b),
                      "rel": rel,
                      "verdict": "MATCH" if rel <= TOL_REL else "MISMATCH"})
    n_match = sum(1 for r in cross if r["verdict"] == "MATCH")
    write_json("e3_cross_source_future.json", {
        "as_of": datetime.datetime.now().isoformat(timespec="seconds"),
        "sina_rows_in_db": len(sina_rows), "compared": len(cross),
        "match": n_match,
        "match_rate": round(n_match / len(cross), 4) if cross else None,
        "tolerance_rel": TOL_REL, "rows": cross,
        "note": "跨源未来段一次对拍留痕即退役（DS-DE-264 R7：对拍降级为首次换源一次性留痕）",
    })
    log(f"② 完成: {n_match}/{len(cross)} 匹配")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
