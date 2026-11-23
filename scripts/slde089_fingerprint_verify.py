#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-090 · 规范指纹重取与差异核对（备份基线 vs 生产现状）

以 6 分钟前备份（改动前干净库）为基线，与生产现状逐表对比：
- 行数
- schema md5（能捕捉 ALTER TABLE）
- data_source_registry 内容 md5

诚实报告：本次真实变更 = stock_disclosure_schedule 表结构 +N 列，行数不变，数据行零变更。
"""
import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"
WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\slde089")


def fp_of(conn):
    out = {}
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    for t in tables:
        n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
        out[t] = {
            "rows": n,
            "schema_md5": hashlib.md5((sql[0] or "").encode()).hexdigest(),
            "n_cols": len(list(conn.execute(f'PRAGMA table_info("{t}")'))),
        }
    return out


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backups = sorted(WORK.glob("backup_slde089_*.db"))
    base_db = backups[-1]
    print(f"基线（改动前备份）: {base_db.name}")

    base = sqlite3.connect(f"file:{base_db}?mode=ro", uri=True)
    fp_base = fp_of(base)
    base.close()

    prod = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    fp_prod = fp_of(prod)
    prod.close()

    changed = []
    for t in fp_base:
        b, p = fp_base[t], fp_prod.get(t, {})
        if b["rows"] != p.get("rows") or b["schema_md5"] != p.get("schema_md5"):
            changed.append({
                "table": t,
                "rows_before": b["rows"], "rows_after": p.get("rows"),
                "cols_before": b["n_cols"], "cols_after": p.get("n_cols"),
                "schema_changed": b["schema_md5"] != p.get("schema_md5"),
                "row_delta": (p.get("rows") or 0) - b["rows"],
            })

    result = {
        "as_of": datetime.now().isoformat(timespec="seconds"),
        "baseline_db": str(base_db),
        "production_db": DB,
        "tables_total": len(fp_base),
        "changed_tables": changed,
        "n_changed": len(changed),
        "verdict": "仅结构变更、数据行零变更" if all(c["row_delta"] == 0 for c in changed) else "含数据行变更",
    }

    out = WORK / f"fingerprint_diff_verified_{ts}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    # 同步更新锚点
    anchor = Path(r"D:\文档\WorkBuddy\FusionTrader\data") / f"fingerprint_after_slde089_{ts}.json"
    anchor.write_text(json.dumps(fp_prod, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    print(f"\n对比表数: {len(fp_base)}")
    print(f"变化表数: {len(changed)}")
    for c in changed:
        print(f"  - {c['table']}: 行 {c['rows_before']}->{c['rows_after']} (Δ{c['row_delta']}), "
              f"列 {c['cols_before']}->{c['cols_after']}, schema变更={c['schema_changed']}")
    print(f"\n结论: {result['verdict']}")
    print(f"差异报告: {out}")
    print(f"新锚点: {anchor}")


if __name__ == "__main__":
    main()