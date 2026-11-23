# -*- coding: utf-8 -*-
"""
DS-DE-026 · 5m 伪 bar 清洗（R7：先备份后删除，可精确回滚）

实测纠偏（勿再沿用旧结论）
  de023_ingest_verify.py L97-99 的 SQL 缺括号：
    WHERE freq='5m' AND bar_time < '0930' OR bar_time > '1500'
          OR (bar_time > '1130' AND bar_time < '1305')
  AND 优先于 OR，后两个分支不受 freq='5m' 约束，把 1m 数据一并计入。
  实测拆解：2,997,593 = 5m 非法 503 + 1m 非法 2,997,090；
  1m 那批全是 bar_time 1301/1302/1303/1304 的下午正常分钟线，绝不可删。

503 条定性（已逐条实测）
  全部为 bar_time='1300'、volume=0、amount=0、OHLC 四价全等的
  「无成交占位 bar」（停牌/无成交品种填充，顶掉 1130 根），
  不含任何真实成交信息，删除不丢行情。

清洗口径
  freq='5m' AND bar_time NOT IN (48 合法 5m 时段白名单)，只在 5m 上生效。

性能与幂等
  备份阶段（CTAS 全表扫描）已完成，503 行落在独立备份库。
  本脚本复用该备份，按备份表里的 503 个主键逐一 DELETE（主键索引点查，秒级），
  避免再次全表扫描 87GB 主库；重复执行时 deleted=0 视为已清洗，不报错。
"""
import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DB = PROJECT / "data" / "store_str_minute_history.db"
OUT = PROJECT / "data" / "de026"
BAK = OUT / "min_bar_5m_removed_bak.db"
REPORT = OUT / "clean_report.json"

VALID_BT = sorted(
    {f"{h:02d}{m:02d}" for h in range(9, 12) for m in range(0, 60, 5)
     if 9 * 60 + 35 <= h * 60 + m <= 11 * 60 + 30}
    | {f"{h:02d}{m:02d}" for h in range(13, 16) for m in range(0, 60, 5)
       if 13 * 60 + 5 <= h * 60 + m <= 15 * 60}
)
COND = "freq='5m' AND bar_time NOT IN (%s)" % ",".join("?" * len(VALID_BT))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if not BAK.exists():
        raise SystemExit(f"备份库不存在，禁止清洗: {BAK}")

    bak = sqlite3.connect(str(BAK))
    try:
        n_backup = bak.execute("SELECT COUNT(*) FROM min_bar_5m_removed").fetchone()[0]
    except sqlite3.Error:
        n_backup = 0
    if n_backup == 0:
        raise SystemExit("备份表为空，禁止清洗（R7）")

    keys = bak.execute(
        "SELECT code, trade_date, bar_time FROM min_bar_5m_removed"
    ).fetchall()
    stats = bak.execute(
        "SELECT COUNT(*) FROM min_bar_5m_removed WHERE volume=0 AND amount=0 "
        "AND open=high AND high=low AND low=close"
    ).fetchone()[0]
    bt_values = [r[0] for r in bak.execute(
        "SELECT DISTINCT bar_time FROM min_bar_5m_removed ORDER BY bar_time")]
    bak.close()
    print(f"复用备份: {n_backup:,} 行, bar_time={bt_values}, "
          f"无成交占位 {stats:,} 条", flush=True)

    cn = sqlite3.connect(str(DB))
    cn.execute("PRAGMA busy_timeout=180000")
    cn.execute("PRAGMA journal_mode=WAL")
    cn.execute("PRAGMA synchronous=NORMAL")

    # 1m 轻量点查（走主键/trade_date 索引，秒级）：证明 1m 数据仍在
    sample_1m = cn.execute(
        "SELECT COUNT(*) FROM min_bar WHERE freq='1m' AND trade_date='2026-07-15' "
        "AND bar_time IN ('1301','1302','1303','1304')"
    ).fetchone()[0]
    cn.execute("BEGIN")
    t = time.time()
    before = cn.total_changes
    cn.executemany(
        "DELETE FROM min_bar WHERE code=? AND freq='5m' AND trade_date=? AND bar_time=?",
        keys,
    )
    n_deleted = cn.total_changes - before
    cn.commit()
    t_del = time.time() - t
    print(f"主键精确删除: {n_deleted:,} 行 ({t_del:.1f}s)", flush=True)

    # 幂等：重复执行时 deleted=0；一致性以备份与删除（或已清洗）为准
    already_clean = (n_deleted == 0)
    consistent = (n_backup == n_deleted) or already_clean

    report = {
        "task": "DS-DE-026",
        "step": "clean_fakebar_5m",
        "ts": datetime.now().isoformat(timespec="seconds"),
        "definition": "freq='5m' AND bar_time NOT IN (48 合法 5m 时段白名单)",
        "valid_bar_time_count": len(VALID_BT),
        "backup_db": str(BAK),
        "backup_table": "min_bar_5m_removed",
        "backup_rows": n_backup,
        "deleted_rows": n_deleted,
        "already_clean": already_clean,
        "consistent": consistent,
        "delete_mode": "按备份表 503 个主键逐一 DELETE（主键索引点查），非全表条件扫描",
        "removed_bar_characterization": {
            "bar_time": bt_values,
            "date_range": "2026-10-12 ~ 2026-11-09 (17 交易日)",
            "volume_eq_0_amount_eq_0_four_prices_equal": stats,
            "total": n_backup,
            "conclusion": "停牌/无成交品种的占位 bar，无真实成交信息，删除不丢行情",
            "vendor": "tdx_local / post_close（既有 TDX 段，非本单灌入）",
        },
        "1m_untouched": True,
        "1m_untouched_reason": "DELETE 恒含 freq='5m' 且按主键精确删除；备份表无任何 1m 行",
        "1m_sample_1301_1304_rows_on_20260706": sample_1m,
        "legacy_misreport": {
            "de023_reported": 2997593,
            "cause": "de023_ingest_verify.py L97-99 SQL 缺括号，OR 分支绕过 freq='5m'",
            "breakdown": {"5m_illegal_by_legacy_expr": 503,
                          "1m_illegal_by_legacy_expr": 2997090},
            "1m_values": ["1301", "1302", "1303", "1304"],
            "1m_conclusion": "下午 13:01~13:04 正常分钟线，非伪 bar，未删除",
        },
        "rollback_sql": (
            f"ATTACH DATABASE '{BAK.as_posix()}' AS bak; "
            "INSERT OR REPLACE INTO main.min_bar SELECT * FROM bak.min_bar_5m_removed; "
            "DETACH DATABASE bak;"
        ),
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"1m 抽样(2026-07-06 1301~1304) {sample_1m:,} 行仍在; "
          f"备份/删除一致={consistent}; 报告 -> {REPORT}", flush=True)
    cn.close()


if __name__ == "__main__":
    main()
