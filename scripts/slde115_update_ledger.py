#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-115 · DA-CMN-02 台账 ruling 追加（单源+定期抽查落地）

严格照派单 §三任务2 #5：仅追加 ruling + 更新 last_verified + anchor.note 留抽查凭证。
SL-205 §二项1 方向表含 admission→admitted（单源+抽查），但派单 §三执行项未列
admission 改动——为避免自行扩权，本脚本不改 admission，差异如实上报 PM。
字节保真：indent=1 + CRLF（round-trip 已验证范式）。备份→diff→md5。
"""
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
LEDGER = ROOT / "data" / "底座-数据资产台账.json"
WORK = ROOT / "data" / "slde115"
WORK.mkdir(parents=True, exist_ok=True)
APPLY = "--apply" in sys.argv
TS = datetime.now().strftime("%Y%m%d_%H%M%S")


def md5(p): return hashlib.md5(p.read_bytes()).hexdigest()
def dump_bytes(o): return json.dumps(o, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")


def main():
    src_md5 = md5(LEDGER)
    bak = WORK / f"资产台账_backup_slde115_{TS}.json"
    shutil.copy2(LEDGER, bak)
    assert md5(bak) == src_md5

    d = json.loads(LEDGER.read_bytes().decode("utf-8"))
    a = d["assets"][1]
    assert a["data_id"] == "DA-CMN-02"
    before = json.loads(json.dumps(a))

    a["ruling"] = ("SL-205/SL-DE-115 单源+定期抽查落地：探源结论=交易所官方无免费一手复权因子"
                   "（档位②，仅除权除息信息；深证信商业因子服务付费不可得，probe 实测）；"
                   "主源维持 local_tdx 单源；定期外部抽查机制已落地"
                   "（月度≥10只大中小盘 vs 外部精确因子源，事件一致性阈值0.1%触发人工审核，"
                   "首跑 11 COMPARED / 1 AUDIT=sz.002975 2026-05-11 跳变差0.126%待人工复核，"
                   "留痕 data/slde115/spotcheck/）。本机制为单源+抽查，非双源互验。")
    a["last_verified"] = "2026-11-20"
    a["anchor"]["note"] = "后复权因子主源；定期外部抽查 2026-11-20 首跑（data/slde115/spotcheck/）"

    d["assets"][1] = a
    out = dump_bytes(d)
    nb = json.loads(LEDGER.read_bytes().decode("utf-8"))
    na = json.loads(out.decode("utf-8"))
    changed = [i for i in range(59)
               if json.dumps(nb["assets"][i], sort_keys=True) != json.dumps(na["assets"][i], sort_keys=True)]
    assert changed == [1], f"越界改动 {changed}"
    assert "双源交叉验证通过" not in json.dumps(a, ensure_ascii=False)

    (WORK / f"diff_ledger_slde115_{TS}.json").write_text(json.dumps(
        {"ts": TS, "md5_before": src_md5, "changed_idx": changed,
         "before": before, "after": a}, ensure_ascii=False, indent=2), encoding="utf-8")
    if not APPLY:
        print(f"[DRYRUN] changed={changed}\n{json.dumps(a, ensure_ascii=False, indent=1)}")
        return
    LEDGER.write_bytes(out)
    print(f"[APPLY] md5 {src_md5} -> {md5(LEDGER)}")


if __name__ == "__main__":
    main()
