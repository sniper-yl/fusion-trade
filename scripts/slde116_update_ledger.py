#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-116 · DA-CMN-06 台账 ruling 追加（东财单源+定期抽查落地）

仅追加 ruling / last_verified / anchor.note 抽查凭证指针；
source 字段**保持 derived 不动**——实测流通市值=东财股本×通达信日线收盘价，
"东财单源"描述的是股本侧，整表实为派生，写「东财」反而失真；归类定标权属守门人
（SL-205 只定方向），本单不越权改 source/admission，ruling 如实记录混合 tag 构成。
字节保真 indent=1+CRLF。备份→diff→md5。
"""
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
LEDGER = ROOT / "data" / "底座-数据资产台账.json"
WORK = ROOT / "data" / "slde116"
WORK.mkdir(parents=True, exist_ok=True)
APPLY = "--apply" in sys.argv
TS = datetime.now().strftime("%Y%m%d_%H%M%S")


def md5(p): return hashlib.md5(p.read_bytes()).hexdigest()
def dump_bytes(o): return json.dumps(o, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")


def main():
    src_md5 = md5(LEDGER)
    bak = WORK / f"资产台账_backup_slde116_{TS}.json"
    shutil.copy2(LEDGER, bak)
    assert md5(bak) == src_md5

    d = json.loads(LEDGER.read_bytes().decode("utf-8"))
    a = d["assets"][5]
    assert a["data_id"] == "DA-CMN-06", a["data_id"]
    before = json.loads(json.dumps(a))

    a["ruling"] = ("SL-205/SL-DE-116 东财单源+定期外部抽查落地（替代三源校验）：股本侧主源=东财"
                   "（daily_market_cap 混合 tag：em_gbjg_rebuilt + akshare 底层东财 + 增量，source 保持"
                   "derived 如实——市值=东财股本×通达信 close 派生，整表非纯东财）；"
                   "定期外部抽查机制已落地：月度≥10只大中小盘，vs 实测可达外部源腾讯财经"
                   "（派单指定同花顺403/Wind付费无凭证本环境不可得，偏离见 data/slde116/probe/），"
                   "口径=流通股本一致性（绕开价格日差噪声），阈值0.1%硬编码；"
                   "首跑 12 只=10 COMPARED / 2 AUDIT（sz.002881 股本差18%、sh.688237 差0.3%，"
                   "属限售扣除口径真实差异，转人工复核，留痕 data/slde116/spotcheck/）。"
                   "本机制为单源+抽查，非双源互验。")
    a["last_verified"] = "2026-11-20"
    a["anchor"]["note"] = ("选池核心[30亿,200亿]；定期外部抽查 2026-11-20 首跑 12只 10/2 "
                           "（data/slde116/spotcheck/）")

    d["assets"][5] = a
    out = dump_bytes(d)
    nb = json.loads(LEDGER.read_bytes().decode("utf-8"))
    na = json.loads(out.decode("utf-8"))
    changed = [i for i in range(len(na["assets"]))
               if json.dumps(nb["assets"][i], sort_keys=True) != json.dumps(na["assets"][i], sort_keys=True)]
    assert changed == [5], f"越界改动 {changed}"
    assert "双源交叉验证通过" not in json.dumps(a, ensure_ascii=False)
    assert a["source"] == "derived" and a.get("admission") in (None, "None")

    (WORK / f"diff_ledger_slde116_{TS}.json").write_text(json.dumps(
        {"ts": TS, "md5_before": src_md5, "changed_idx": changed,
         "before": before, "after": a}, ensure_ascii=False, indent=2), encoding="utf-8")
    if not APPLY:
        print(f"[DRYRUN] changed={changed}\n{json.dumps(a, ensure_ascii=False, indent=1)}")
        return
    LEDGER.write_bytes(out)
    print(f"[APPLY] md5 {src_md5} -> {md5(LEDGER)}")


if __name__ == "__main__":
    main()
