#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-111 · DA-BASE-10 宏观单源解锁落库（守门人 SL-204 裁定执行）

- 仅改 idx44 DA-BASE-10 条目，其余 58 条零改动
- source 写实测「中债+国家统计局」（禁 akshare，R1 声明值=实测值）
- ruling 写真实裁定号 SL-204
- 禁写「双源交叉验证通过」（PM-088）
- 字节保真：indent=1 + CRLF（与现有文件一致）
- 备份→diff→md5 留痕
用法: python scripts/slde111_dabase10_unlock.py --apply
"""
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
LEDGER = ROOT / "data" / "底座-数据资产台账.json"
WORK = ROOT / "data" / "slde111"
WORK.mkdir(parents=True, exist_ok=True)

APPLY = "--apply" in sys.argv
TS = datetime.now().strftime("%Y%m%d_%H%M%S")


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def dump_bytes(obj) -> bytes:
    """与现有文件字节格式一致：indent=1, ensure_ascii=False, CRLF 行尾。"""
    text = json.dumps(obj, ensure_ascii=False, indent=1)
    return text.replace("\n", "\r\n").encode("utf-8")


def main():
    src_md5 = md5(LEDGER)
    bak = WORK / f"资产台账_backup_slde111_{TS}.json"
    shutil.copy2(LEDGER, bak)
    assert md5(bak) == src_md5, "备份 md5 与源不一致"
    print(f"[备份] {bak.name} md5={src_md5}")

    d = json.loads(LEDGER.read_bytes().decode("utf-8"))
    a = d["assets"][44]
    assert a["data_id"] == "DA-BASE-10", f"idx44 不是 DA-BASE-10: {a['data_id']}"

    before = json.loads(json.dumps(a))  # deep copy for diff

    # === SL-204 §三 逐字段落库 ===
    a["status"] = "active"
    a["health"] = "ok"
    a["admission"] = "admitted（单源）"
    a["source"] = "中债(chinabond_10y)+国家统计局(nbs_cpi/nbs_pmi)"
    a["anchor"] = {
        "kind": "table",
        "table": "macro_indicator",
        "rows": 5121,
        "note": "chinabond_10y 4217行(2010-01-04~2026-11-18)+nbs_cpi 452行+nbs_pmi 452行"
                "(各2008-02-15~2026-11-15)；as_of/value 零NULL（mode=ro 实测 2026-11-20）",
        "as_of": "2026-11-20"
    }
    a["last_verified"] = "2026-11-20"
    a["ruling"] = ("SL-204 按业界事实型宏观单源解锁 validation"
                   "（实测中债+统计局 5121 行，as_of/value 零NULL，"
                   "原 PM 派单误引 SL-198/误写 akshare 已更正）")

    d["assets"][44] = a

    after_bytes = dump_bytes(d)
    after = json.loads(after_bytes.decode("utf-8"))

    # === 逐条 diff 验证：仅 idx44 变化 ===
    d_before = json.loads(LEDGER.read_bytes().decode("utf-8"))
    changed = [i for i in range(len(after["assets"]))
               if json.dumps(after["assets"][i], sort_keys=True) !=
                  json.dumps(d_before["assets"][i], sort_keys=True)]
    assert changed == [44], f"越界改动！changed={changed}"
    # meta/其他顶层键零改动
    top_changed = [k for k in after if k != "assets" and after.get(k) != d_before.get(k)]
    assert top_changed == [], f"顶层键被改: {top_changed}"
    print(f"[diff] 变化条目: {changed}（预期 [44]）；顶层键变化: {top_changed}（预期 []）")

    diff = {
        "ts": TS,
        "backup": bak.name,
        "ledger_md5_before": src_md5,
        "changed_idx": changed,
        "before": before,
        "after": a,
        "rulings_check": {
            "no_akshare_in_source": "akshare" not in a["source"],
            "no_SL198": "SL-198" not in a["ruling"].replace("误引 SL-198", ""),
            "no_dual_pass_claim": "双源交叉验证通过" not in json.dumps(a, ensure_ascii=False),
            "real_ruling_SL204": "SL-204" in a["ruling"]
        }
    }
    (WORK / f"diff_slde111_ledger_{TS}.json").write_text(
        json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")

    if not APPLY:
        print(f"[DRYRUN] 未写盘。after note preview:\n{json.dumps(a, ensure_ascii=False, indent=1)}")
        return

    LEDGER.write_bytes(after_bytes)
    new_md5 = md5(LEDGER)
    (WORK / f"md5_after_{TS}.txt").write_text(new_md5, encoding="utf-8")
    print(f"[APPLY] 写盘完成 md5 {src_md5} -> {new_md5}")
    # round-trip 自检：重新读回 idx44 核对
    check = json.loads(LEDGER.read_bytes().decode("utf-8"))["assets"][44]
    assert check["status"] == "active" and check["admission"].startswith("admitted")
    assert "chinabond_10y" in check["source"] and "akshare" not in check["source"]
    print("[验证] 重读 idx44：status=active, admission=admitted, source=中债+统计局（无 akshare）")


if __name__ == "__main__":
    main()
