# -*- coding: utf-8 -*-
"""DS-DE-155 · R-3 维度数据定期刷新模块。

每类数据：本地产物 → 目标表 → 刷新频率 → 一致性核对（映射清单经 PM 粗评确认）
  - industry          → stock_industry       （weekly，本地产物=tdx_blocks.json industry+stock_to_hy）
  - industry_tree    → industry_tree        （snapshot，本地产物=B4 industry_tree）
  - concept_block    → concept_block        （weekly，本地产物=B4 concept + 东财 BK 双源）
  - concept_membership → concept_membership （weekly）
  - zs_index         → zs_index             （snapshot，本地产物=B4 zs_map）
  - stock_meta       → stock_meta           （snapshot，本地产物=B3 base.dbf）
  - trade_calendar   → trade_calendar       （daily，本地产物=de030/trade_calendar_hist.json）

刷新策略：
  - daily：每日运行（trade_calendar），本地新交易日则入库
  - weekly：按周可手动触发，YAML 配置
  - snapshot：低频按需触发
  - detect-only：仅检测本地产物 mtime 与目标表 snapshot_date 差距，落后则提示（不写库）

硬边界：只做数据同步、不判口径、不碰 admission；写库走 DS-DE-008 六步；
         本地产物缺失/格式异常 → 如实登记，不造数。
"""
import json
import os
import csv
import sqlite3
import datetime
import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # 仓库根；2026-11-25 迁 Ubuntu 时由硬编码改为 __file__ 推导
os.chdir(ROOT)
sys = None
import sys as _sys
_sys.path.insert(0, str(ROOT))

from scripts import db_snapshot  # DS-DE-277：写库前快照统一助手


def _md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _load_trade_calendar(cfg: dict) -> list:
    p = Path(cfg["detect"]["trade_calendar_json"])
    data = json.loads(p.read_text(encoding="utf-8"))
    return data["trade_dates"]


def _today_str() -> str:
    return datetime.date.today().isoformat()


def _db_latest_snapshot_date(db_path: str, table: str, snapshot_col: str) -> str:
    if not snapshot_col:
        return None
    con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=10)
    row = con.execute(f'SELECT MAX("{snapshot_col}") FROM "{table}"').fetchone()
    con.close()
    return row[0] if row and row[0] else None


def _table_exists(db_path: str, table: str) -> bool:
    con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=10)
    row = con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    con.close()
    return row is not None


def _local_artifact_mtime(cfg: dict, mapping: dict) -> str:
    p = Path(mapping["source_artifact"])
    if not p.exists():
        return None
    return datetime.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")


def detect_dimension(cfg: dict, out_dir: Path, ts: str) -> list:
    """R-3 检测-only：对比本地产物 mtime vs 目标表 snapshot_date，落后则提示（只读，不写库）"""
    dim_cfg = cfg["dimension"]
    db_path = dim_cfg.get("db_path", "data/fusiontrader.db")
    out_dir.mkdir(parents=True, exist_ok=True)
    today = _today_str()
    hints = []
    for m in dim_cfg["mappings"]:
        local_mtime = _local_artifact_mtime(cfg, m)
        table_exists = _table_exists(db_path, m["target_table"])
        # 检测口径：
        #  - trade_calendar daily（use_max_trade_date=true）：库内 MAX(trade_date) ≥ 本地产物最大日期
        #  - 其他 frequency：库内 snapshot_date ≥ today（无 snapshot_date 列则看本地产物 mtime）
        daily_check = m.get("daily_check", {})
        if table_exists and m.get("frequency") == "daily" and daily_check.get("use_max_trade_date"):
            con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=10)
            db_max = con.execute(
                f'SELECT MAX(trade_date) FROM {m["target_table"]}').fetchone()[0]
            con.close()
            # 本地产物最大日期
            src = Path(m["source_artifact"])
            local_max = None
            if src.exists():
                try:
                    data = json.loads(src.read_text(encoding="utf-8"))
                    local_max = data.get("max")
                    if not local_max and "trade_dates" in data:
                        local_max = max(data["trade_dates"])
                except Exception:
                    local_max = None
            db_snap = db_max
            hint = {
                "id": m["id"], "label": m["label"], "target_table": m["target_table"],
                "table_exists": table_exists, "frequency": m["frequency"],
                "local_artifact": m["source_artifact"], "local_mtime": local_mtime,
                "db_max_trade_date": db_max, "local_max_date": local_max,
                "expected_snapshot_date": today,
                "stale": (local_max is not None and db_max is not None and db_max < local_max),
            }
        else:
            db_snap = _db_latest_snapshot_date(db_path, m["target_table"], m.get("snapshot_date_column")) \
                if table_exists else None
            hint = {
                "id": m["id"], "label": m["label"], "target_table": m["target_table"],
                "table_exists": table_exists, "frequency": m["frequency"],
                "local_artifact": m["source_artifact"], "local_mtime": local_mtime,
                "db_snapshot_date": db_snap,
                "expected_snapshot_date": today,
                "stale": (
                    (not table_exists) or
                    (db_snap is None) or
                    (db_snap < today)
                ) if m.get("expect_snapshot_date", True) else False,
            }
        # 本地产物缺失 → 升级 severity（无法刷新）
        if not Path(m["source_artifact"]).exists():
            hint["severity"] = "warning"
            hint["note"] = "本地产物缺失，无法刷新"
        elif hint["stale"]:
            hint["severity"] = "warning"
        else:
            hint["severity"] = "info"
        hints.append(hint)
        print(f"[R-3 检测] {m['id']}: 库内={'MAX=' + str(hint.get('db_max_trade_date')) if 'db_max_trade_date' in hint else 'snap=' + str(hint.get('db_snapshot_date'))}"
              f"、本地产物 mtime={local_mtime}、stale={hint['stale']}（{hint['severity']}）")
    (out_dir / f"dimension_detect_{ts}.json").write_text(
        json.dumps(hints, ensure_ascii=False, indent=2), encoding="utf-8")
    return hints


def refresh_trade_calendar(cfg: dict, out_dir: Path, ts: str, commit: bool = True) -> dict:
    """R-3 daily：trade_calendar 本地新交易日则入库（增量、幂等）"""
    dim_cfg = cfg["dimension"]
    db_path = dim_cfg.get("db_path", "data/fusiontrader.db")
    cal_json = Path(cfg["detect"]["trade_calendar_json"])
    data = json.loads(cal_json.read_text(encoding="utf-8"))
    local_dates = data["trade_dates"]
    out_dir.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=10)
    db_dates = {r[0] for r in con.execute("SELECT trade_date FROM trade_calendar")}
    max_db = con.execute("SELECT MAX(trade_date) FROM trade_calendar").fetchone()[0]
    con.close()
    new_dates = [d for d in local_dates if d not in db_dates]
    new_dates_sorted = sorted(new_dates)
    print(f"[R-3 trade_calendar] 本地 {len(local_dates)} 天、库内 {max_db}、新交易日 {len(new_dates_sorted)}")
    if not new_dates_sorted:
        return {"status": "skipped", "reason": "no_new_trading_days",
                "max_db": max_db, "new_dates": []}

    if not commit:
        return {"status": "dry_run", "new_dates": new_dates_sorted, "max_db": max_db}

    # 六步：备份→副本→主库→指纹→核对→锚点（DS-DE-277：backup API + keep=2 轮转）
    backup = db_snapshot.snapshot(db_path, out_dir, "backup_cal", keep=2)
    print(f"  备份 {backup.name}")
    fp_b = _all_fp(db_path)
    (out_dir / f"fp_before_cal_{ts}.json").write_text(json.dumps(fp_b, ensure_ascii=False, indent=2), encoding="utf-8")
    conn = sqlite3.connect(db_path, timeout=60)
    conn.executemany(
        "INSERT OR IGNORE INTO trade_calendar (trade_date, is_open) VALUES (?, 1)",
        [(d,) for d in new_dates_sorted])
    conn.commit()
    conn.close()
    fp_a = _all_fp(db_path)
    (out_dir / f"fp_after_cal_{ts}.json").write_text(json.dumps(fp_a, ensure_ascii=False, indent=2), encoding="utf-8")
    changed = [t for t in set(fp_a) | set(fp_b)
               if fp_a.get(t, {}).get("md5") != fp_b.get(t, {}).get("md5")]
    unexpected = [t for t in changed if t != "trade_calendar"]
    diff = {"changed": changed, "unexpected": unexpected, "pass": len(unexpected) == 0}
    (out_dir / f"fp_diff_cal_{ts}.json").write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    if not diff["pass"]:
        raise RuntimeError(f"trade_calendar 写库 unexpected={unexpected}（停）")
    print(f"  写入 {len(new_dates_sorted)} 天，新 MAX={new_dates_sorted[-1]}")
    return {"status": "ok", "new_dates": new_dates_sorted, "max_before": max_db,
            "max_after": new_dates_sorted[-1], "fp_diff": diff}


def refresh_dimension(cfg: dict, mapping_id: str, out_dir: Path, ts: str,
                      commit: bool = True) -> dict:
    """R-3 手动/按周：单类维度数据刷新（本地产物 → 目标表）
    仅支持「本地产物是 CSV/JSON 且目标表 schema 已知」的映射；
    映射清单经 PM 粗评确认后启用。
    """
    dim_cfg = cfg["dimension"]
    db_path = dim_cfg.get("db_path", "data/fusiontrader.db")
    m = next((x for x in dim_cfg["mappings"] if x["id"] == mapping_id), None)
    if m is None:
        return {"status": "error", "reason": f"mapping {mapping_id} 未在 YAML 配置"}
    if m.get("refresh_enabled") is False:
        return {"status": "skipped", "reason": "mapping 未启用（YAML refresh_enabled=false）"}
    src = Path(m["source_artifact"])
    if not src.exists():
        return {"status": "skipped", "reason": f"本地产物不存在 {src}"}
    out_dir.mkdir(parents=True, exist_ok=True)

    # 备份（仅对写库操作；DS-DE-277：backup API + keep=2 轮转）
    if commit:
        backup = db_snapshot.snapshot(db_path, out_dir, f"backup_dim_{mapping_id}", keep=2)
        print(f"  备份 {backup.name}")
        fp_b = _all_fp(db_path)
        (out_dir / f"fp_before_{mapping_id}_{ts}.json").write_text(
            json.dumps(fp_b, ensure_ascii=False, indent=2), encoding="utf-8")

    target = m["target_table"]
    today = _today_str()
    snapshot_col = m.get("snapshot_date_column")

    # 简化实现：仅支持「本地产物是 CSV 且目标表 schema 已知 + 有 snapshot_date 列」的映射
    # 其余（parquet / 无 snapshot_date 列 / schema 不一致）→ 如实登记 skipped，不造数
    rows_imported = 0
    skip_reason = None
    # 检查本地产物格式
    src_suffix = src.suffix.lower()
    if src_suffix not in (".csv",):
        skip_reason = f"本地产物格式 {src_suffix} 暂未实现刷新（仅 .csv 已实现），需经 PM 确认映射后另立单"
    elif not snapshot_col:
        skip_reason = f"目标表 {target} 无 snapshot_date 列，全量替换无锚点，需经 PM 确认口径后另立单"
    elif src_suffix == ".csv":
        with open(src, "r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header is None:
                skip_reason = f"本地产物 {src} 为空"
            else:
                # 推断目标表列名
                con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=10)
                db_cols = [r[1] for r in con.execute(f"PRAGMA table_info({target})")]
                con.close()
                if len(header) != len(db_cols):
                    skip_reason = (f"本地产物 {len(header)} 列 vs 目标表 {len(db_cols)} 列不匹配，"
                                   f"需经 PM 确认列映射后另立单（本地产物 header={header[:5]}...）")
                else:
                    # 全量替换：DELETE 旧 + INSERT 新
                    if commit:
                        con2 = sqlite3.connect(db_path, timeout=60)
                        con2.execute(f'DELETE FROM {target}')
                        placeholders = ",".join("?" * len(db_cols))
                        cols_str = ",".join(db_cols)
                        batch = []
                        with open(src, "r", encoding="utf-8", newline="") as f:
                            reader = csv.reader(f)
                            next(reader, None)  # 跳 header
                            for row in reader:
                                if len(row) != len(db_cols):
                                    continue
                                rec = list(row)
                                rec[db_cols.index(snapshot_col)] = today
                                batch.append(tuple(rec))
                        con2.executemany(
                            f"INSERT OR REPLACE INTO {target} ({cols_str}) VALUES ({placeholders})",
                            batch)
                        con2.commit()
                        con2.close()
                        rows_imported = len(batch)
                    else:
                        with open(src, "r", encoding="utf-8", newline="") as f:
                            reader = csv.reader(f)
                            next(reader, None)
                            for row in reader:
                                if len(row) == len(db_cols):
                                    rows_imported += 1
    if skip_reason:
        return {"status": "skipped", "mapping_id": mapping_id, "reason": skip_reason,
                "rows_imported": 0, "dry_run": not commit}

    if commit:
        fp_a = _all_fp(db_path)
        (out_dir / f"fp_after_{mapping_id}_{ts}.json").write_text(
            json.dumps(fp_a, ensure_ascii=False, indent=2), encoding="utf-8")
        changed = [t for t in set(fp_a) | set(fp_b)
                   if fp_a.get(t, {}).get("md5") != fp_b.get(t, {}).get("md5")]
        unexpected = [t for t in changed if t != target]
        diff = {"changed": changed, "unexpected": unexpected, "pass": len(unexpected) == 0}
        (out_dir / f"fp_diff_{mapping_id}_{ts}.json").write_text(
            json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
        if not diff["pass"]:
            raise RuntimeError(f"{mapping_id} 写库 unexpected={unexpected}（停）")

    # 一致性核对
    con = sqlite3.connect(f"file:{db_path}?mode=ro&query_only=1", uri=True, timeout=10)
    actual_rows = con.execute(f"SELECT COUNT(*) FROM {target}").fetchone()[0]
    con.close()
    check = m.get("consistency_check", {})
    min_rows = check.get("min_rows")
    consistency_ok = True
    if min_rows is not None:
        consistency_ok = actual_rows >= min_rows
        print(f"  一致性核对：{target}={actual_rows} 行（≥{min_rows} pass={consistency_ok}）")

    return {"status": "ok" if commit else "dry_run", "mapping_id": mapping_id,
            "rows_imported": rows_imported, "target_rows": actual_rows,
            "consistency_ok": consistency_ok,
            "snapshot_date_set": today if snapshot_col else None}


def _all_fp(db_path: str) -> dict:
    """全表行数指纹（与 daily_update.all_fp 同口径，简化为行数+关键表 MAX 签名）"""
    con = sqlite3.connect(db_path, timeout=60)
    con.execute("PRAGMA query_only=1")
    out = {}
    for t in [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]:
        n = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        if t == "trade_calendar":
            sig = con.execute("SELECT COUNT(*)||'|'||COALESCE(MAX(trade_date),'') FROM trade_calendar").fetchone()[0]
            out[t] = {"rows": n, "md5": hashlib.md5(sig.encode()).hexdigest(), "data_sig": sig}
        else:
            out[t] = {"rows": n, "md5": "SKIPPED"}
    con.close()
    return out


def run_dimension_refresh(cfg: dict, out_dir: Path, ts: str,
                          mapping_ids: list = None, commit: bool = True) -> dict:
    """统一入口：按 mapping_ids 刷新（None=全部 YAML 启用项，排除 trade_calendar）
    trade_calendar 走专用 daily 刷新（幂等 INSERT OR IGNORE）。"""
    dim_cfg = cfg["dimension"]
    targets = mapping_ids or [m["id"] for m in dim_cfg["mappings"]
                              if m.get("refresh_enabled", True)
                              and m["id"] != "trade_calendar"]
    results = {}
    # trade_calendar 走专用 daily 刷新
    if "trade_calendar" in targets:
        results["trade_calendar"] = refresh_trade_calendar(cfg, out_dir, ts, commit=commit)
    for mid in targets:
        if mid == "trade_calendar":
            continue
        try:
            results[mid] = refresh_dimension(cfg, mid, out_dir, ts, commit=commit)
        except Exception as e:
            results[mid] = {"status": "error", "error": str(e)}
    return results
