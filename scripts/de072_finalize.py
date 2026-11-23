# -*- coding: utf-8 -*-
"""DS-DE-072 · done.jsonl 去重统计 + 148 真缺口提取（task ③ / 根因表输入）

【口径】done.jsonl 每行 JSON {"key":"code|trade_date","status":"ok|err","rows":n,"ts":...}，
历史多次重试导致同一 key 多行。按 key 去重：status 取末次（最新 ts），rows 取末次。
- 文本行数（raw_lines）：done.jsonl 总行数（含重试追加）
- 唯一 key 数（unique_keys）
- 有 ok 的 key 数（ok_keys）＝done_final 口径
- 真缺口（gap_keys）＝唯一 key 中从未有 ok（status 全 err）＝从未成功抓到数据的 key

【输出】
- data/de037/done_dedup.jsonl：每唯一 key 一行（末次状态），行数＝unique_keys
- data/de037/de072_gap_keys.jsonl：真缺口 key 列表（供全量探测）
- data/de037/de072_finalize_stats.json：统计（前后行数对比）

零越权：只读 done.jsonl + 写 de037 留痕，不灌库、不改 DDL、不写生产库。
用法：python scripts/de072_finalize.py
"""
import json
import time
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DE037 = ROOT / "data" / "de037"
DONE = DE037 / "done.jsonl"
DEDUP = DE037 / "done_dedup.jsonl"
GAP = DE037 / "de072_gap_keys.jsonl"
STATS = DE037 / "de072_finalize_stats.json"


def main():
    raw_lines = 0
    # key -> {"status":..,"rows":..,"ts":..,"ok_ever":bool}
    by_key = OrderedDict()
    with open(DONE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            raw_lines += 1
            try:
                r = json.loads(line)
            except Exception:
                continue
            k = r.get("key")
            if not k:
                continue
            st = r.get("status")
            ok_ever = (st == "ok")
            prev = by_key.get(k)
            if prev is None:
                by_key[k] = {"status": st, "rows": r.get("rows", 0),
                             "ts": r.get("ts", ""), "ok_ever": ok_ever}
            else:
                # 末次（ts 最大者）为准；ok_ever 只要历史有一次 ok
                if (r.get("ts") or "") >= (prev["ts"] or ""):
                    prev["status"] = st
                    prev["rows"] = r.get("rows", 0)
                    prev["ts"] = r.get("ts", "")
                prev["ok_ever"] = prev["ok_ever"] or ok_ever

    unique_keys = len(by_key)
    ok_keys = sum(1 for v in by_key.values() if v["ok_ever"])
    gap_keys = [k for k, v in by_key.items() if not v["ok_ever"]]

    # done_dedup.jsonl：每唯一 key 一行（末次状态）
    with open(DEDUP, "w", encoding="utf-8") as wf:
        for k, v in by_key.items():
            code, td = k.split("|", 1)
            wf.write(json.dumps({"key": k, "code": code, "trade_date": td,
                                 "status": v["status"], "rows": v["rows"],
                                 "ok_ever": v["ok_ever"], "ts": v["ts"]},
                                ensure_ascii=False) + "\n")

    # 真缺口 key 列表
    with open(GAP, "w", encoding="utf-8") as wf:
        for k in gap_keys:
            code, td = k.split("|", 1)
            wf.write(json.dumps({"code": code, "trade_date": td}, ensure_ascii=False) + "\n")

    stats = {"as_of": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
             "done_path": str(DONE),
             "raw_lines": raw_lines,                 # 去重前文本行数
             "unique_keys": unique_keys,             # 去重后 key 数
             "ok_keys": ok_keys,                     # 有 ok 的 key 数（done_final）
             "gap_keys": len(gap_keys),              # 真缺口（从未有 ok）
             "dedup_path": str(DEDUP),
             "gap_path": str(GAP),
             "note": "done_dedup=每唯一 key 一行（末次状态）；真缺口=从未有 ok 的 key"}
    STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
