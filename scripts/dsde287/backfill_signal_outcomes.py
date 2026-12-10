#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-287 · signals 信号结果回填（幂等，可重复执行）

口径（唯一源：派单-DS-DE-287 §一 + 原型 SG2 第 1247 行）：
  - 前向收益/信号价/现价复用 src/trades/logger.py 既有
    _calc_subsequent_returns / _signal_price（前复权 apply_hfq，R5 同基准，不新造口径）；
  - 数据不足（后续 5/10 日无真实收盘 / adj_factor NULL）→ 一律 NULL（R1 不造数）；
  - outcome 判定（原型 SG2 口径：命中=前向 +3%、跌>3% 计正确、卖出后 5 日仍涨=卖飞）：
      buy  : fwd5 >= +3% → 命中；fwd5 <= -3% → 未命中；区间外 → 未定
      sell : fwd5 <= -3% → 命中（卖出正确）；fwd5 > 0 → 未命中（卖飞）；区间外 → 未定
      fwd5 为 NULL → outcome NULL（数据不足，不参与统计）
  - batch：库内无批次表（LGB-T5 批次无落点），留 NULL 如实，不硬凑；
  - data_date = stock_daily MAX(trade_date)（回填基准日）；cur_price = 该日现价（前复权）。

写库纪律（硬规矩 3）：
  - 写库前走 scripts/db_snapshot.py（sqlite backup API 在线一致快照 + keep=2 轮转），
    禁 shutil.copy2/cp 裸复制活库；
  - 涉库取证含前后 md5 data/fusiontrader.db 对照。

用法：python scripts/dsde287/backfill_signal_outcomes.py [--dry-run]
"""
from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import db_snapshot  # DS-DE-277 统一快照助手
from src.data.storage import migrate_schema, get_conn  # noqa: E402
from src.trades.logger import _calc_subsequent_returns, _signal_price  # noqa: E402

PROD = REPO / "data" / "fusiontrader.db"
EVIDENCE = REPO / "data" / "dsde287"

HIT_TH = 0.03        # 原型 SG2：前向 +3% 计命中 / 跌>3% 计正确
SELL_WRONG = 0.0     # 原型 SG2：卖出后 5 日仍涨 = 卖飞


def md5_of(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def md5_pair(db: Path) -> str:
    """WAL 模式下写库落 -wal：主文件 md5 不变，须 db+wal 双哈希才算前后对照。"""
    parts = [md5_of(db)]
    for suffix in ("-wal", "-shm"):
        p = Path(str(db) + suffix)
        if p.exists():
            parts.append(md5_of(p))
    return "+".join(parts)


def judge_outcome(signal_type: str, fwd5):
    """原型 SG2 口径；fwd5 为 None → None（数据不足）。"""
    if fwd5 is None:
        return None
    if signal_type == "sell":
        if fwd5 <= -HIT_TH:
            return "命中"
        if fwd5 > SELL_WRONG:
            return "未命中"
        return "未定"
    if fwd5 >= HIT_TH:
        return "命中"
    if fwd5 <= -HIT_TH:
        return "未命中"
    return "未定"


def main() -> int:
    dry = "--dry-run" in sys.argv
    EVIDENCE.mkdir(parents=True, exist_ok=True)

    # 0) 扩列迁移（幂等；仅 ADD COLUMN，不动既有 8 列）
    migrate_schema(str(PROD))

    conn = sqlite3.connect(f"file:{PROD}?mode=ro", uri=True)
    n_total = conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
    data_date = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
    if not data_date:
        print("ERROR: stock_daily 无 trade_date，回填基准日缺失，停手")
        return 1
    conn.close()
    print(f"[info] signals 总行数={n_total} 回填基准日={data_date}")

    # 1) 写库前快照（硬规矩 3；dry-run 不写库不落快照）
    md5_before = md5_pair(PROD)
    snapshot_path = None
    if not dry:
        snapshot_path = db_snapshot.snapshot(
            str(PROD), str(EVIDENCE), "fusiontrader_before_dsde287", keep=2, verify=True
        )
        print(f"[snapshot] {snapshot_path}")

    # 2) 回填（复用 logger.py 既有前复权函数；结果确定性，可重复执行）
    # 逐行计算（signal_date = 该行 ts 的日期）
    rows = []
    stats = {"命中": 0, "未命中": 0, "未定": 0, "NULL": 0}
    conn = sqlite3.connect(f"file:{PROD}?mode=ro", uri=True)
    sig_rows = conn.execute("SELECT id, ts, code, signal_type FROM signals ORDER BY id").fetchall()
    conn.close()

    for sid, ts, code, stype in sig_rows:
        signal_date = ts[:10]
        s5, s10 = _calc_subsequent_returns(code, signal_date)
        sp = _signal_price(code, signal_date)
        cp = _signal_price(code, data_date)
        outcome = judge_outcome(stype, s5)
        stats[outcome if outcome else "NULL"] += 1
        rows.append((outcome, s5, s10, sp, cp, None, data_date, sid))

    print(f"[calc] 完成 {len(rows)} 行：{stats}")

    # 3) 写回（幂等 UPDATE；dry-run 只打印）
    if dry:
        print("[dry-run] 不写库")
        return 0
    conn = get_conn(str(PROD))
    cur = conn.cursor()
    for outcome, s5, s10, sp, cp, batch, ddate, sid in rows:
        cur.execute(
            """UPDATE signals SET outcome=?, fwd_ret_5d=?, fwd_ret_10d=?, signal_price=?,
               cur_price=?, batch=?, data_date=? WHERE id=?""",
            (outcome, s5, s10, sp, cp, batch, ddate, sid),
        )
    conn.commit()
    conn.close()

    # 4) 写后核验 + 前后 md5 对照（db+wal 双哈希，WAL 语义）
    md5_after = md5_pair(PROD)
    conn = sqlite3.connect(f"file:{PROD}?mode=ro", uri=True)
    schema = [r[1] for r in conn.execute("PRAGMA table_info(signals)")]
    outcome_dist = conn.execute(
        "SELECT outcome, COUNT(*) FROM signals GROUP BY outcome ORDER BY outcome"
    ).fetchall()
    null_fwd5 = conn.execute("SELECT COUNT(*) FROM signals WHERE fwd_ret_5d IS NULL").fetchone()[0]
    sample = conn.execute(
        """SELECT id, code, signal_type, signal_price, cur_price, fwd_ret_5d,
                  ROUND(fwd_ret_10d,6), outcome, data_date FROM signals
           WHERE fwd_ret_5d IS NOT NULL ORDER BY id DESC LIMIT 5"""
    ).fetchall()
    conn.close()

    print(f"[schema] signals 列数={len(schema)} → {schema}")
    print(f"[outcome 分布] {outcome_dist}（fwd_ret_5d NULL={null_fwd5}）")
    for r in sample:
        print(f"[sample] {r}")
    print(f"[md5] before={md5_before[:12]}… after={md5_after[:12]}…")

    # 5) 取证落盘（data/dsde287/，逐文件非零）
    (EVIDENCE / "schema_after.txt").write_text(
        "signals 列数=%d\n%s\n" % (len(schema), "\n".join(schema)), encoding="utf-8")
    (EVIDENCE / "backfill_stats.txt").write_text(
        "总行数=%d\n回填基准日=%s\noutcome 分布=%s\nfwd_ret_5d NULL=%d\n"
        % (n_total, data_date, outcome_dist, null_fwd5), encoding="utf-8")
    (EVIDENCE / "sample_rows.txt").write_text(
        "\n".join(str(r) for r in sample), encoding="utf-8")
    (EVIDENCE / "md5_before_after.txt").write_text(
        f"before={md5_before}\nafter={md5_after}\nsnapshot={snapshot_path}\n",
        encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
