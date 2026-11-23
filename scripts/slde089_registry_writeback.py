#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-090 · registry 元数据回写（仅追加注记，不改 admission 状态）

按派单 §四第 6 步：回写 source_tag / as_of 等元数据。
红线：不改 admission（复签权归守门人）。
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"
WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\slde089")

NOTE_APPEND = (
    " | SL-DE-090（数据工程，2026-11-19 10:3x）增量更新管道落地："
    "新建 scripts/slde089_fetch_incremental.py（本次用 akshare stock_yysj_em 东财兜底，"
    "source_tag=eastmoney，CNINFO PDF/交易所官网结构化接口本环境不可达，如实标注）。"
    "表结构新增 4 列 source/source_tag/as_of/change_count（幂等 ALTER，行数 241,314 不变）。"
    "UPSERT 语义经受控验证：新增/NULL填充/日期不一致覆盖+落冲突/日期一致跳过 四类全通过。"
    "本轮增量（20260930/20260630 期共 10,425 行）与主表完全一致，实际变更新增0/更新0/冲突0。"
    "admission 状态未改（复签权归守门人）。"
)


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")
    try:
        conn.execute("begin immediate")
        changed = []
        for name in ["DA-CMN-18-exhibit", "DA-CMN-18-validation"]:
            row = conn.execute(
                "SELECT notes, quality_status FROM data_source_registry WHERE name=?", (name,)).fetchone()
            if not row:
                print(f"  {name}: 不存在，跳过")
                continue
            old_notes, old_status = row
            if "SL-DE-090" in (old_notes or ""):
                print(f"  {name}: 已含 SL-DE-090 注记，幂等跳过")
                continue
            new_notes = (old_notes or "") + NOTE_APPEND
            # 仅改 notes，不动 quality_status
            conn.execute("UPDATE data_source_registry SET notes=? WHERE name=?", (new_notes, name))
            changed.append({"name": name, "status_unchanged": old_status,
                            "notes_len_before": len(old_notes or ""), "notes_len_after": len(new_notes)})
        conn.commit()
        print(f"registry 回写完成，变更 {len(changed)} 行")
        for c in changed:
            print(f"  {c['name']}: status 保持 {c['status_unchanged']}，notes {c['notes_len_before']}→{c['notes_len_after']} 字")

        rec = {
            "as_of": datetime.now().isoformat(timespec="seconds"),
            "action": "registry notes 追加（不改 admission）",
            "changed": changed,
            "admission_unchanged": True,
        }
        out = WORK / f"registry_writeback_{ts}.json"
        out.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"回写记录: {out}")

        # 校验 admission 未变
        for name in ["DA-CMN-18-exhibit", "DA-CMN-18-validation"]:
            st = conn.execute("SELECT quality_status FROM data_source_registry WHERE name=?", (name,)).fetchone()
            print(f"  校验 {name}: {st[0] if st else 'MISSING'}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()