# -*- coding: utf-8 -*-
"""DS-DE-072 · DS-DE-037 龙虎榜席位 pending/err 重试（止血 + 续跑）

复用 scripts/de037_fetch_seats.py 的抓取逻辑（fetch_records/init_worker），
WORKERS=5 / SLEEP=0.3 照原脚本（不提高限频），分批 ≤50/批。

【关键登记】派单任务①「成功行写入 seat_records_dedup.jsonl」基于「dedup 件可用」假设；
但实测 seat_records_dedup.jsonl 219,766 行 **全部 direction=buy（0 条 sell）**，
SL-DE-070 已判定「丢 sell 侧不可用、以原始件为准」（de070_lhb_seat.py 首屏注记）。
故本脚本把重试成功行追加到 **seat_records.jsonl（原始件，权威双侧源）**，
并同时写 retry_new_records.jsonl（本轮新增留痕），不往残缺 dedup 件追加（延续缺陷）。

零越权：不灌库、不改 DDL、不改 WORKERS/SLEEP、不写生产库。
用法：python scripts/de072_retry_seats.py
"""
import importlib.util
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DE037 = ROOT / "data" / "de037"
RAW = DE037 / "seat_raw" / "seat_records.jsonl"
NEW = DE037 / "retry_new_records.jsonl"          # 本轮新增留痕（原始件格式）
DONE = DE037 / "done.jsonl"
PEND_FAIL = DE037 / "pending_final_remaining.jsonl"  # 635 失败归档
ERR_FAIL = DE037 / "err_final_remaining.jsonl"       # 14 失败归档
STATS_OUT = DE037 / "de072_retry_stats.json"

# 复用 de037 抓取逻辑
spec = importlib.util.spec_from_file_location("de037fs", str(ROOT / "scripts" / "de037_fetch_seats.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.init_worker()

_lock = threading.Lock()


def load_pairs(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                r = json.loads(line)
                rows.append((r["code"], r["trade_date"]))
    return rows


def retry_one(code, td):
    try:
        recs = m.fetch_records(code, td)
        return ("ok", recs, None)
    except Exception as e:
        return ("err", [], str(e)[:200])


def run_items(items, fail_path, tag):
    ok_n = err_n = 0
    rows_ok = 0
    batch_size = 50
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        with ThreadPoolExecutor(max_workers=m.WORKERS) as ex:
            results = list(ex.map(lambda p: retry_one(p[0], p[1]), batch))
        with _lock:
            with open(NEW, "a", encoding="utf-8") as nf, \
                 open(DONE, "a", encoding="utf-8") as df, \
                 open(fail_path, "a", encoding="utf-8") as ff:
                for (code, td), (st, recs, err) in zip(batch, results):
                    ts = time.strftime("%Y-%m-%dT%H:%M:%S")
                    if st == "ok":
                        if recs:
                            with open(RAW, "a", encoding="utf-8") as rf:
                                for rec in recs:
                                    line = json.dumps(rec, ensure_ascii=False)
                                    rf.write(line + "\n")
                                    nf.write(line + "\n")
                            rows_ok += len(recs)
                        df.write(json.dumps({"key": code + "|" + td, "status": "ok",
                                             "rows": len(recs), "ts": ts}, ensure_ascii=False) + "\n")
                        ok_n += 1
                    else:
                        ff.write(json.dumps({"code": code, "trade_date": td, "err": err,
                                             "ts": ts}, ensure_ascii=False) + "\n")
                        df.write(json.dumps({"key": code + "|" + td, "status": "err",
                                             "rows": 0, "ts": ts}, ensure_ascii=False) + "\n")
                        err_n += 1
        print("[%s %s batch %d-%d] ok=%d err=%d rows_ok=%d" %
              (tag, time.strftime("%H:%M:%S"), i, i + len(batch), ok_n, err_n, rows_ok), flush=True)
    return {"ok": ok_n, "err": err_n, "rows_ok": rows_ok}


def main():
    pending = load_pairs(DE037 / "pending_783_final.jsonl")
    errs = load_pairs(DE037 / "err_pending.jsonl")
    print("[init] pending=%d err_pending=%d WORKERS=%d SLEEP=%.1f" %
          (len(pending), len(errs), m.WORKERS, m.SLEEP), flush=True)

    stats = {"as_of": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
             "target_raw": str(RAW), "note": "成功行追加原始件（dedup 件丢 sell 侧不可用，SL-DE-070）",
             "WORKERS": m.WORKERS, "SLEEP": m.SLEEP}
    s1 = run_items(pending, PEND_FAIL, "PEND")
    s2 = run_items(errs, ERR_FAIL, "ERR")
    stats["pending"] = {"input": len(pending), **s1}
    stats["err_pending"] = {"input": len(errs), **s2}
    stats["total"] = {"input": len(pending) + len(errs),
                      "ok": s1["ok"] + s2["ok"], "err": s1["err"] + s2["err"],
                      "rows_ok": s1["rows_ok"] + s2["rows_ok"]}
    STATS_OUT.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[done] stats -> %s" % STATS_OUT, flush=True)
    print(json.dumps(stats, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
