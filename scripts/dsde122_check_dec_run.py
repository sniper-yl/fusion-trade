#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-122 · 任务块 B 核对工具（触发式：12 月首个交易日真实月度跑之后执行）

触发条件：`FusionTrader-DSDE119-Spotcheck` 月度作业在 12 月首个交易日盘后
真实产出新 `data/dsde119/run_*.json`（文件名日期前缀 >= 20261201）之后。

做什么：
  1. 取 12 月新 run 文件（默认取最新一份，可 --run-file 指定）；
  2. 逐标的核对 `per_code[].adjust.sina_cache` 是否真含 7 字段
     （cache_mtime/age_sec/hit/refreshed/ttl_sec/sym/was_stale）；
  3. 结果落 `data/dsde121/run_202612XX_sina_cache_check.json`（实际用 run 文件日期），
     含 run_file / codes_total / with_sina_cache / missing_fields[] / all_pass。

消歧口径（派单 §三 S-2 / 勘误 C 第 3 要素）：`adjust` 不含 `sina_cache` 键的标的系
`len(tdx)<20` NOT_RUN 早退、未调用 sina 缓存——**不计入 missing_fields**（属"未用缓存"
而非"漏记"），单独计数 `not_run_no_cache` 供事后判断。

**若出现任一标的 adjust 为 COMPARED/AUDIT 状态但 sina_cache 缺字段/不全：
all_pass=false，不得自行改脚本，立即停手报 PM（派单 §二.3，脚本改动须另立 R11）。**

只读边界：本工具只读 `data/dsde119/run_*.json`、只写 `data/dsde121/`，不触任何库。

用法：
  python dsde122_check_dec_run.py [--run-file <path>] [--dry-run-list]
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
RUN_DIR = ROOT / "data" / "dsde119"
OUT_DIR = ROOT / "data" / "dsde121"
SEVEN_FIELDS = ["cache_mtime", "age_sec", "hit", "refreshed", "ttl_sec", "sym", "was_stale"]
NO_CACHE_OK_STATUSES = {"NOT_RUN"}   # 未调用缓存的合法早退（不计入 missing）


def pick_dec_run(explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit)
        if not p.exists():
            sys.exit(f"指定的 run 文件不存在: {p}")
        return p
    runs = sorted(RUN_DIR.glob("run_*.json"))
    dec = [p for p in runs if p.name.split("_")[1][:6] >= "20261201"]
    if not dec:
        sys.exit("尚无 12 月（>=20261201）新 run 文件——本工具为触发式核对，"
                 "请在 FusionTrader-DSDE119-Spotcheck 12 月首个交易日盘后真实产出后再跑。"
                 f"（现有 {len(runs)} 份：{[p.name for p in runs]}）")
    return dec[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-file", default=None)
    ap.add_argument("--dry-run-list", action="store_true", help="只列出现有 run 文件，不核对")
    args = ap.parse_args()

    if args.dry_run_list:
        for p in sorted(RUN_DIR.glob("run_*.json")):
            print(p.name)
        return 0

    run_file = pick_dec_run(args.run_file)
    data = json.loads(run_file.read_text(encoding="utf-8"))
    per_code = data.get("per_code", {})

    codes_total = len(per_code)
    with_cache = 0
    not_run_no_cache = 0
    missing_fields = []      # [{code, problem, fields_present}]
    sample = None

    for code, entry in sorted(per_code.items()):
        adj = entry.get("adjust") or {}
        status = adj.get("status")
        sc = adj.get("sina_cache")
        if sc is None:
            if status in NO_CACHE_OK_STATUSES:
                not_run_no_cache += 1        # 消歧：NOT_RUN 未调缓存，合法
            else:
                missing_fields.append({"code": code, "adjust_status": status,
                                       "problem": "sina_cache 键缺失（adjust 非 NOT_RUN）"})
            continue
        absent = [f for f in SEVEN_FIELDS if f not in sc]
        if absent:
            missing_fields.append({"code": code, "adjust_status": status,
                                   "problem": f"sina_cache 缺字段: {absent}",
                                   "fields_present": [f for f in SEVEN_FIELDS if f in sc]})
        else:
            with_cache += 1
            if sample is None:
                sample = {"code": code, "sina_cache": sc}

    all_pass = (codes_total > 0 and not missing_fields
                and (with_cache + not_run_no_cache) == codes_total)
    result = {
        "task": "DS-DE-122 任务块B · 12月首跑 sina_cache 字段真落盘核对",
        "run_file": str(run_file),
        "run_ts_in_file": data.get("ts"), "run_as_of": data.get("as_of"),
        "trigger_mode": data.get("trigger_mode"),
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "seven_fields": SEVEN_FIELDS,
        "codes_total": codes_total,
        "with_sina_cache": with_cache,
        "not_run_no_cache(合法早退,不计缺失)": not_run_no_cache,
        "missing_fields": missing_fields,
        "sample_with_cache": sample,
        "all_pass": all_pass,
        "disambiguation_note": "adjust 无 sina_cache 键且 status=NOT_RUN 系 len(tdx)<20 早退未调缓存（勘误 C 第3要素/S-2 裁定），不计入 missing_fields；非 NOT_RUN 而缺字段=异常，all_pass=false 须报 PM 另立返工单，不得自行改脚本。",
        "boundary": "本核对只读 run json、只写 data/dsde121/；未触库、未改脚本/抽查源/阈值/PM-088/A-B 勘误。",
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    datepart = run_file.name.split("_")[1] + "_" + run_file.name.split("_")[2].split(".")[0]
    out = OUT_DIR / f"run_{datepart}_sina_cache_check.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"run 文件: {run_file.name}（trigger_mode={result['trigger_mode']}）")
    print(f"标的总数={codes_total} 含完整7字段={with_cache} NOT_RUN合法={not_run_no_cache} 缺字段异常={len(missing_fields)}")
    print(f"all_pass={all_pass}  留证: {out}")
    if not all_pass:
        print("❌ 存在异常：不得自行改脚本，立即报 PM（DS-DE-121 §五.5 须另立 R11）。", file=sys.stderr)
        return 1
    print("✅ 该 run 的 adjust 标的全部含完整 sina_cache 七字段（NOT_RUN 早退除外，合法消歧）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
