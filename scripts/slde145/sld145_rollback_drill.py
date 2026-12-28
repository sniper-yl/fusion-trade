#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""龙虎榜席位历史回补 · 回滚演练（批次 C-1 单）。

派单 §四.8 要求：先在 /tmp 副本上演练「DROP 新表 + 删 alias 本批新增行」，**不得在生产库执行**。
做法：用 sqlite3 backup API 从生产库拉一份一致快照进本次新建的 /tmp 目录（不在 /tmp 里裸 copy 活库），
在快照上执行回滚，再对拍现役三表指纹与快照前后是否一致；演练结束保留报告并删除快照目录。

用法：
  .venv/bin/python -I scripts/slde145/sld145_rollback_drill.py --out <证据目录>/rollback_drill.json
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sld145_common import (ALIAS_TABLE, DETAIL_TABLE, MAIN_DB, SEAT_HISTORY,  # noqa: E402
                           SEAT_TABLE, readonly_fingerprint)

LIVE = (SEAT_TABLE, ALIAS_TABLE, DETAIL_TABLE)
NEW = SEAT_HISTORY


def rollback(con: sqlite3.Connection, alias_batch_note: str | None) -> dict:
    """回滚：按批次标记删 alias 本批新增行（若给出标记）+ DROP 新表。只影响传入连接所在的副本。

    批次标记删除（R7-8）：`DELETE ... WHERE note LIKE ?`，标记缺省 `SL-DE-145%`。
    不再按 rowid 倒序取 N 行——那会把人工确认行误删，且无法证明删的是本批行。
    """
    done = {"alias_batch_note": alias_batch_note,
            "alias_rows_before": 0, "alias_rows_deleted": 0, "alias_rows_after": 0,
            "table_dropped": False}
    if alias_batch_note is not None:
        before = con.execute(f"SELECT count(*) FROM {ALIAS_TABLE}").fetchone()[0]
        con.execute(f"DELETE FROM {ALIAS_TABLE} WHERE note LIKE ?", (alias_batch_note,))
        con.commit()
        after = con.execute(f"SELECT count(*) FROM {ALIAS_TABLE}").fetchone()[0]
        done["alias_rows_before"] = before
        done["alias_rows_deleted"] = before - after
        done["alias_rows_after"] = after
    if con.execute("SELECT 1 FROM sqlite_master WHERE name=?", (NEW,)).fetchone():
        con.execute(f"DROP TABLE {NEW}")
        con.commit()
        done["table_dropped"] = True
    return done


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--alias-batch-note", default="SL-DE-145%",
                    help="本批 alias 行的批次标记（默认 SL-DE-145%%）")
    ap.add_argument("--expect-alias-rows", type=int, default=27749,
                    help="期望实删的本批 alias 行数（默认 27,749，R7-8 判据）")
    args = ap.parse_args()

    work = Path(tempfile.mkdtemp(prefix="sld145_rollback_", dir="/tmp"))
    snap = work / "rehearsal.db"
    try:
        # 现役表指纹：从生产库只读 URI 取「演练前」，证明回滚只作用于 /tmp 快照
        prod = sqlite3.connect(f"file:{MAIN_DB}?mode=ro&query_only=1", uri=True)
        live_before = {t: readonly_fingerprint(prod, t) for t in LIVE}
        prod.close()

        src = sqlite3.connect(f"file:{MAIN_DB}?mode=ro&query_only=1", uri=True)
        dst = sqlite3.connect(str(snap))
        src.backup(dst)          # 在线一致快照（sqlite backup API）
        src.close()

        new_rows_before = dst.execute(f"SELECT count(*) FROM {NEW}").fetchone()[0]
        idx_before = dst.execute("SELECT count(*) FROM sqlite_master WHERE type='index' "
                                 f"AND tbl_name='{NEW}'").fetchone()[0]
        # R7-8：批次标记实删（WHERE note LIKE ?），非按 rowid 取 N 行
        done = rollback(dst, alias_batch_note=args.alias_batch_note)
        still = dst.execute("SELECT 1 FROM sqlite_master WHERE name=?", (NEW,)).fetchone()
        qa = dst.execute("PRAGMA quick_check").fetchone()[0]
        dst.close()

        # 现役表指纹：演练后再取一次，对拍生产库零写
        prod = sqlite3.connect(f"file:{MAIN_DB}?mode=ro&query_only=1", uri=True)
        live_after = {t: readonly_fingerprint(prod, t) for t in LIVE}
        prod.close()

        rep = {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
               "rehearsal_snapshot": str(snap),
               "new_table_rows_before": new_rows_before,
               "new_table_indexes_before": idx_before,
               "actions": done,
               "new_table_absent_after": still is None,
               "live_scope": "production（只读 URI；回滚只作用于 /tmp 快照）",
               "live_tables_unchanged": all(live_before[t] == live_after[t] for t in LIVE),
               "live_before": live_before, "live_after": live_after,
               "quick_check": qa}
        rep["status"] = ("通过" if rep["new_table_absent_after"] and rep["live_tables_unchanged"]
                         and qa == "ok"
                         and done["alias_rows_deleted"] == args.expect_alias_rows
                         and done["alias_rows_after"] == 0 else "失败")
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: rep[k] for k in ("status", "actions", "new_table_absent_after",
                                              "live_tables_unchanged", "quick_check")},
                         ensure_ascii=False))
        return 0 if rep["status"] == "通过" else 4
    finally:
        shutil.rmtree(work, ignore_errors=True)

if __name__ == "__main__":
    raise SystemExit(main())
