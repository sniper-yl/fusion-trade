#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-088 · 声明值≠实测值 三处标注 + registry 回写（不判 admission）

标注三处（红线 §3.2-2）：
  1. 表注释（sqlite_comment 表存元数据，SQLite 无原生 COMMENT）
  2. 字段注释（同上，逐字段存声明值≠实测值说明）
  3. 交付件正文（在交付 md 显式标注，另脚本完成）

registry 回写（仅 validation 行）：
  - notes 追加「单源/声明值/预告区间口径偏差」注记（R7 纯追加不删）
  - quality_status 不动（仍 admission: pending，复签权归守门人）
  - cover_start/cover_end 不动（数据按 announce_date 供下游截断）

口径偏差如实记录：东财主源为单值（预测数值/变动幅度 float64），
  非派单 §3.1 期望的 change_pct_low/high、net_profit_low/high 区间字段。
"""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

CST = timezone(timedelta(hours=8))
ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")
DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "slde088"
ts = datetime.now(CST).strftime("%Y%m%d_%H%M%S")

TABLE = "stock_yjyg_report"

# 声明值≠实测值 字段级标注
DECL_FIELD_NOTES = {
    "forecast_value": "声明值≠实测值: 公司『预计』净利润/指标数值(单值), 非实际业绩。东财源为单值非区间。",
    "change_pct": "声明值≠实测值: 公司『预计』业绩变动幅度%(单值), 非实际变动。东财源为单值, 非派单期望的 change_pct_low/high 区间。",
    "forecast_type": "预告类型(预增/预减/扭亏/首亏/续盈/续亏/略增/略减), 原样保留供应商取值。",
    "last_year_value": "上年同期实际值(基数), 供计算变动幅度参考。",
}
TABLE_NOTE = (
    "业绩预告(yjyg)声明值表, ≠业绩快报(yjkb)实际值。as-of 严格用 announce_date(真实公告日,非报告期/抓取日)。"
    "forecast_value/change_pct 为公司预测声明值, 非实测业绩, 下游禁当实际值使用。"
    "单源(eastmoney), 无第二源对拍, DA-CMN-14 validation 维持 pending。"
    "多版本口径: 同(code,report_period)多公告日版本全保留, 以 announce_date 区分, 不覆盖。"
)


def reg_notes_fp(conn):
    rows = conn.execute(
        "SELECT name, quality_status, cover_start, cover_end, frequency, notes "
        "FROM data_source_registry ORDER BY name"
    ).fetchall()
    parts = ["|".join(str(x or "") for x in r) for r in rows]
    return {"rows": len(rows), "md5": hashlib.md5("\n".join(parts).encode()).hexdigest()}


def main():
    print(f"=== SL-DE-088 标注 + registry 回写 ({ts}) ===")
    conn = sqlite3.connect(str(DB), timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")
    try:
        conn.execute("begin immediate")

        # 1. 建元数据注释表（幂等）
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ft_column_comment (
                table_name TEXT NOT NULL,
                column_name TEXT NOT NULL,
                comment TEXT NOT NULL,
                as_of TEXT NOT NULL,
                PRIMARY KEY (table_name, column_name)
            )
        """)
        conn.execute("DELETE FROM ft_column_comment WHERE table_name=?", (TABLE,))
        for col, note in DECL_FIELD_NOTES.items():
            conn.execute(
                "INSERT OR REPLACE INTO ft_column_comment(table_name,column_name,comment,as_of) VALUES(?,?,?,?)",
                (TABLE, col, note, datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S")),
            )
        print(f"  [1] 字段注释已写: ft_column_comment {len(DECL_FIELD_NOTES)} 条 (声明值≠实测值)")

        # 2. 表注释（借 ft_column_comment 存 table-level, column_name='__TABLE__'）
        conn.execute(
            "INSERT OR REPLACE INTO ft_column_comment(table_name,column_name,comment,as_of) VALUES(?,?,?,?)",
            (TABLE, "__TABLE__", TABLE_NOTE, datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S")),
        )
        print(f"  [2] 表注释已写: __TABLE__ (as-of/声明值/单源/多版本口径)")

        # 3. registry 回写（仅 validation 行 notes 追加，不动 quality_status）
        before = reg_notes_fp(conn)
        row = conn.execute(
            "SELECT name, quality_status, notes FROM data_source_registry WHERE name='DA-CMN-14-validation'"
        ).fetchone()
        if row is None:
            raise RuntimeError("DA-CMN-14-validation 行不存在")
        name, qstatus, old_notes = row
        add_note = (
            f" [SL-DE-088 2026-11-19] yjyg数值已入库 stock_yjyg_report(105231行,20080331~20260930); "
            f"单源(eastmoney stock_yjyg_em), 第二源检索无(详见 data/slde088/dual_source_search.json), "
            f"validation维持pending(复签权守门人); "
            f"forecast_value/change_pct=公司预测声明值≠实测值; "
            f"东财源单值, 非change_pct_low/high区间; "
            f"as-of=announce_date; 多版本按announce_date全保留。"
        )
        new_notes = (old_notes or "") + add_note
        conn.execute(
            "UPDATE data_source_registry SET notes=? WHERE name='DA-CMN-14-validation'",
            (new_notes,),
        )
        # 断言 quality_status 未被改动
        q_after = conn.execute(
            "SELECT quality_status FROM data_source_registry WHERE name='DA-CMN-14-validation'"
        ).fetchone()[0]
        assert q_after == qstatus, f"quality_status 被改动! {qstatus} -> {q_after}"
        print(f"  [3] registry notes 追加 {len(add_note)} 字符; quality_status 保持 '{q_after}' (不判admission) ✅")

        conn.commit()

        after = reg_notes_fp(conn)
        changed = before["md5"] != after["md5"]
        print(f"\n  registry md5 变化: {changed} (仅 validation.notes 追加, 预期 True)")
        print(f"  ft_column_comment 行数: {conn.execute('SELECT COUNT(*) FROM ft_column_comment').fetchone()[0]}")
        print("\n✅ SL-DE-088 标注 + registry 回写完成")

        # 落一份回写留痕
        trace = {
            "ts": ts,
            "table_note_written": True,
            "field_notes_written": list(DECL_FIELD_NOTES.keys()),
            "registry_validation_notes_appended": len(add_note),
            "registry_quality_status_unchanged": q_after,
            "registry_md5_changed": changed,
        }
        (OUT / f"annotate_trace_{ts}.json").write_text(
            json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    except Exception as e:
        conn.rollback()
        print(f"\n❌ 失败回滚: {e}", file=sys.stderr)
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()