#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-069 · registry 回写：tdx_local（gbbq 源）notes 追加 DS-DE-069 注记。

边界：仅追加 notes 注记，不改 quality_status/cover_*/frequency/kind、不新增/删除行、不触其他 18 行。
幂等：若 notes 已含 'DS-DE-069(2026-11-17)' 标记则跳过（防重复追加）。
可复跑：python scripts/de069_registry_write.py
"""
import json, os, sqlite3
ROOT = r"D:\文档\WorkBuddy\FusionTrader"
DB = os.path.join(ROOT, "data", "fusiontrader.db")
TARGET = "tdx_local"
MARK = "DS-DE-069(2026-11-17)"
NOTE = (" | DS-DE-069(2026-11-17): quality_ledger 补登 48 只 NO_GBBQ_RECORD（581→629，"
        "issue_type 新设 NO_GBBQ_RECORD、trade_date=NULL、"
        "detail=COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero、resolved=0、level_tag=advice；"
        "单源 tdx_gbbq 本地 gbbq 全历史零记录、不填 adj_factor 仍 NULL）；"
        "本单非新增数据源、不改覆盖区间/状态，仅注记。")

con = sqlite3.connect(DB, timeout=120)
con.execute("PRAGMA journal_mode=DELETE"); con.execute("PRAGMA synchronous=FULL")
cur = con.cursor()
before = cur.execute("SELECT notes FROM data_source_registry WHERE name=?", (TARGET,)).fetchone()
if before is None:
    print(f"❌ 未找到 registry 行 {TARGET}"); raise SystemExit(1)
if MARK in (before[0] or ""):
    print("ℹ️ 已含 DS-DE-069 注记，跳过（幂等）")
else:
    cur.execute("UPDATE data_source_registry SET notes = notes || ? WHERE name=?", (NOTE, TARGET))
    con.commit()
    print(f"✅ {TARGET}.notes 已追加 DS-DE-069 注记")
after = cur.execute("SELECT notes FROM data_source_registry WHERE name=?", (TARGET,)).fetchone()[0]
print("含标记:", MARK in after)
print("notes 长度:", len(before[0] or ""), "->", len(after))
con.close()
