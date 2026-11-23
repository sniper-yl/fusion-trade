#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-110 · 两融/回购/分红 三项按业界单源归类纠偏落库（守门人 SL-196）

改动范围（仅三项，零越权）：
1. 资产台账 JSON index 21（DA-STR-12 两融）：归类纠偏——ruling 补记 + source 标注交易所披露型单源。
   不动 status/health（warn 反映"两融未入主库"真实数据缺口，与归类无关，不掩盖）。
2. 资产台账 JSON index 55（DA-CMN-17 回购）：status/health/admission pending→active/ok/admitted；
   ruling 补记；anchor.note 同步；source 标注公告型单源+抽检。
3. 资产台账 JSON index 58（DA-STR-23 分红）：satisfied_existing 维持；仅 ruling 补记归类确认依据。
4. registry（生产库 data_source_registry 元数据表）DA-CMN-17-validation 行：
   已 admitted（SL-152 于 2026-11-19 复签），**不重复改 admission**，仅追加 SL-196 归类依据到 notes。

禁止：动其他资产条目、动维持双源项（DA-CMN-01/02/05/15/16）、动 DA-CMN-17-exhibit 系统线行、
写生产库业务表、判 gate、触 OOS、起子代理、创建复核报告、写"双源交叉验证通过"（PM-088）。
用法：python scripts/slde110_margin_buyback_dividend_reclass.py [--apply]
"""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
LEDGER = ROOT / "data" / "底座-数据资产台账.json"
BACKUP = ROOT / "data" / "slde110" / "资产台账_backup_slde110_20261120_141529.json"
WORK = ROOT / "data" / "slde110"
DB = ROOT / "data" / "fusiontrader.db"

APPLY = "--apply" in sys.argv
IDX_MARGIN, IDX_BUYBACK, IDX_DIVIDEND = 21, 55, 58
REG_BUYBACK = "DA-CMN-17-validation"
REG_BUYBACK_EXHIBIT = "DA-CMN-17-exhibit"

# DA-STR-12 两融：归类纠偏（仅 ruling+source）
MARGIN_RULING = ("SL-196(2026-11-20)按业界交易所披露型单源归类纠偏(原加工型双源口径作废):"
                 "两融余额系交易所官方每日权威披露、同一市场权威源唯一,东财/新浪为转引;PM-015三问判事实型单源。"
                 "来源标记:交易所披露单源/东财系转引;禁写「双源交叉验证通过」(PM-088,同源转引不算双源)。"
                 "维持status=warn:两融数据未入主库(margin表0行)、parquet未入库,系真实数据缺口,与归类无关,不掩盖。")
MARGIN_SOURCE = "交易所官网主源(权威披露)/东财转引(抽检)"

# DA-CMN-17 回购：pending→admitted
BUYBACK_RULING = ("SL-115/PM-287/SL-125(维持 pending);补登于 SL-140; SL-152(2026-11-19)复签admitted(事实型·单源四项校验); "
                  "SL-196(2026-11-20)按业界公告型单源复签归类确认(原卡第二数值源口径作废):"
                  "回购系公司自发公告(与业绩预告同类),各家转引同一公告,免费源无独立第二数值源,PM-015三问判事实型/公告型单源。"
                  "来源标记:东财主源+巨潮/同花顺抽检;禁写「双源交叉验证通过」(PM-088)。")
BUYBACK_SOURCE = "东财主源(公告型单源)+巨潮/同花顺抽检"

# DA-STR-23 分红：satisfied_existing 维持，补归类依据
DIVIDEND_RULING = ("SL-196(2026-11-20)归类确认:事实型/公告型单源(巨潮分红公告PDF一手公开披露)。"
                   "PM-015三问判事实型(除权除息系公司+交易所确定事件,各家转引)。satisfied_existing维持,无admission阻塞。"
                   "注:分红除权除息联动复权因子(DA-CMN-02),复权因子本身仍归核心双源,不因本裁定放宽。")

REG_NOTES_APPEND = (" | 守门人 SL-196(2026-11-20)按业界公告披露型单源归类纠偏确认(与SL-195业绩预告同批次):"
                    "回购系公司公告型原始披露、各家转引同一公告、免费源无独立第二数值源,PM-015三问判事实型/公告型单源;"
                    "来源标记东财主源+巨潮/同花顺抽检,禁写「双源交叉验证通过」(PM-088);"
                    "本行admission已于SL-152(2026-11-19)复签admitted,SL-196系归类依据补充,不重复改admission。")


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def dump_ledger(d) -> bytes:
    """保真写回：indent=1 + CRLF（与原文件一致）。"""
    return json.dumps(d, ensure_ascii=False, indent=1).replace("\n", "\r\n").encode("utf-8")


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = "APPLY" if APPLY else "DRYRUN"
    print(f"=== SL-DE-110 两融/回购/分红单源归类纠偏 ({mode}) {ts} ===")

    print("\n[A] 资产台账 JSON")
    print(f"    改前 md5: {md5(LEDGER)}")
    d = json.loads(LEDGER.read_text(encoding="utf-8"))
    assets = d["assets"]

    # --- DA-STR-12 两融 (idx 21) ---
    m = assets[IDX_MARGIN]
    assert m["data_id"] == "DA-STR-12"
    m_before = {"ruling": m.get("ruling"), "source": m["source"]}
    m["ruling"] = MARGIN_RULING
    m["source"] = MARGIN_SOURCE
    m["last_verified"] = "2026-11-20"
    print(f"    [idx21 DA-STR-12] ruling 补记归类纠偏; source -> {MARGIN_SOURCE}")
    print(f"      status={m['status']} health={m['health']}（warn 保留，反映两融未入主库真实缺口，不动）")

    # --- DA-CMN-17 回购 (idx 55) ---
    b = assets[IDX_BUYBACK]
    assert b["data_id"] == "DA-CMN-17"
    assert b["status"] == "pending" and b["health"] == "pending" and b["admission"] == "pending"
    b_before = {k: b.get(k) for k in ("status", "health", "admission", "ruling", "source", "last_verified")}
    b["status"] = "active"
    b["health"] = "ok"
    b["admission"] = "admitted"
    b["ruling"] = BUYBACK_RULING
    b["source"] = BUYBACK_SOURCE
    b["last_verified"] = "2026-11-20"
    b["anchor"]["note"] = ("registry: DA-CMN-17-validation=admission: admitted(SL-152复签+SL-196按业界公告型单源归类确认,2026-11-20)、"
                           "DA-CMN-17-exhibit=system_only;DS-DE-075 实登 8 行")
    print(f"    [idx55 DA-CMN-17] status/health/admission pending->active/ok/admitted; source->{BUYBACK_SOURCE}")

    # --- DA-STR-23 分红 (idx 58) ---
    x = assets[IDX_DIVIDEND]
    assert x["data_id"] == "DA-STR-23"
    assert x["status"] == "satisfied_existing"
    x_before = {"ruling": x.get("ruling"), "status": x["status"]}
    x["ruling"] = DIVIDEND_RULING
    x["last_verified"] = "2026-11-20"
    print(f"    [idx58 DA-STR-23] ruling 补记归类确认; status={x['status']}（satisfied_existing 维持）")

    # 变化条目校验
    d_before = json.loads(BACKUP.read_text(encoding="utf-8"))
    changed = [i for i, (bb, aa) in enumerate(zip(d_before["assets"], assets))
               if json.dumps(bb, sort_keys=True, ensure_ascii=False) != json.dumps(aa, sort_keys=True, ensure_ascii=False)]
    print(f"    变化条目索引: {changed}（预期 [21,55,58]）")
    assert sorted(changed) == [21, 55, 58], f"变化条目超出预期: {changed}"

    # --- registry DA-CMN-17-validation ---
    print("\n[B] registry DA-CMN-17-validation 行")
    rc = sqlite3.connect(str(DB), timeout=60)
    rc.execute("PRAGMA busy_timeout=60000")
    cur = rc.execute("SELECT quality_status, notes FROM data_source_registry WHERE name=?", (REG_BUYBACK,)).fetchone()
    qs_b, notes_b = cur
    print(f"    改前 quality_status: {qs_b}（已 admitted，SL-152 复签，不重复改）")
    print(f"    改前 notes 长度: {len(notes_b)}")
    notes_a = notes_b + REG_NOTES_APPEND
    ex_b = rc.execute("SELECT quality_status, length(notes) FROM data_source_registry WHERE name=?", (REG_BUYBACK_EXHIBIT,)).fetchone()
    print(f"    exhibit 行(零改动): quality_status={ex_b[0]}, notes_len={ex_b[1]}")

    # 禁写校验（PM-088）：只拦"肯定语境"使用；"禁写「…」/非双源交叉验证"等否定语境是合规写法，不算违规。
    _NEG_CTX = ("禁写", "不算双源", "非双源", "不作双源")
    def _violates(s: str) -> bool:
        idx = 0
        while True:
            idx = s.find("双源交叉验证通过", idx)
            if idx == -1:
                return False
            ctx = s[max(0, idx - 12): idx]          # 取短语前文窗口
            if not any(neg in ctx for neg in _NEG_CTX):
                return True                          # 前文无否定语境 = 肯定使用 = 违规
            idx += 1
    for name, s in (("MARGIN_RULING", MARGIN_RULING), ("BUYBACK_RULING", BUYBACK_RULING),
                    ("DIVIDEND_RULING", DIVIDEND_RULING), ("REG_NOTES_APPEND", REG_NOTES_APPEND)):
        assert not _violates(s), f"违规肯定使用「双源交叉验证通过」: {name}"
    print("    禁写校验: 四段文本未肯定使用「双源交叉验证通过」（仅否定语境/禁写说明，合规） ✅")

    if not APPLY:
        print("\n[DRYRUN] 仅预演。加 --apply 写入。")
        rc.close(); return

    print("\n[APPLY] 写入...")
    LEDGER.write_bytes(dump_ledger(d))
    print(f"    资产台账改后 md5: {md5(LEDGER)}")
    rc.execute("begin immediate")
    rc.execute("UPDATE data_source_registry SET notes=? WHERE name=?", (notes_a, REG_BUYBACK))
    rc.commit()
    chk = rc.execute("SELECT quality_status, length(notes) FROM data_source_registry WHERE name=?", (REG_BUYBACK,)).fetchone()
    ex_a = rc.execute("SELECT quality_status, length(notes) FROM data_source_registry WHERE name=?", (REG_BUYBACK_EXHIBIT,)).fetchone()
    rc.close()
    print(f"    registry validation 复核: quality_status={chk[0]}, notes_len={chk[1]}")
    print(f"    exhibit 复核(未变): {ex_a[0]}, notes_len={ex_a[1]}（改前 {ex_b[1]}）")
    assert chk[0] == "admission: admitted" and ex_a == ex_b, "exhibit 被误改或 validation 异常"

    diff = {"ts": ts, "ledger_md5_before": md5(BACKUP), "ledger_md5_after": md5(LEDGER),
            "changed_idx": changed,
            "DA-STR-12_before": m_before, "DA-STR-12_after": {"ruling": MARGIN_RULING, "source": MARGIN_SOURCE},
            "DA-CMN-17_before": b_before,
            "DA-CMN-17_after": {k: b[k] for k in ("status", "health", "admission", "ruling", "source", "last_verified")},
            "DA-STR-23_before": x_before, "DA-STR-23_after": {"ruling": DIVIDEND_RULING, "status": x["status"]},
            "registry_DAU-CMN-17_validation": {"quality_status_unchanged": qs_b, "notes_len_before": len(notes_b), "notes_len_after": len(notes_a)},
            "registry_exhibit_unchanged": True}
    (WORK / f"diff_slde110_{ts}.json").write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[DONE] diff 留痕 diff_slde110_{ts}.json")


if __name__ == "__main__":
    main()