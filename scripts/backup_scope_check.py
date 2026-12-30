#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DEV-728 · 备份范围核查（粗评用只读工具）— 开发

判据唯一源：`scripts/db_snapshot.py` 生成的 `{快照名}.manifest.json`（DS-DEV-728 起新增）。
用途：粗评/受理时机械核对「派单声明的改动表清单」与「实际备份范围」是否匹配，
      防止「整库复制但改动仅 1 张表」类超范围备份（规格第 3 条）。

判定（与派单 §一 第 2 条一致）：
  - `--write-op`（写库单）+ `full` 模式               → **FAIL**（规格第 3 条，优先于下列全部判据）
  - `table` 模式且备份表清单与声明一致           → PASS
  - `table` 模式但缺声明表 / 多出未声明表          → FAIL
  - `full` 模式无 `full_db_reason`               → FAIL
  - `full` 模式有理由但体积 > 阈值（默认 1 GiB）  → WARN
  - 无 manifest / manifest 缺 `mode` 字段（旧格式）→ FAIL（不默认按 full 处理，提示升级快照工具）
  - 快照文件不存在 / manifest 非法 JSON            → FAIL

退出码：PASS=0，WARN=0（不阻断，打印 VERDICT: WARN），FAIL=2。
       `--strict-warn` 时 WARN 也返回 1（需要「零告警」的闸门用）。
       `--json` 输出机器可读结果（verdict / reason / 明细）。

用法：
  python scripts/backup_scope_check.py --snapshot /path/backup_x.db --declared t1,t2
  python scripts/backup_scope_check.py --snapshot /path/backup_x.db --declared-file tables.txt
  # 写库单（将改库内数据）：full 模式一律 FAIL
  python scripts/backup_scope_check.py --snapshot /path/backup_full.db --write-op
  python scripts/backup_scope_check.py --snapshot /path/backup_full.db --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULT_THRESHOLD_BYTES = 1 * 1024 ** 3  # 1 GiB


def manifest_path(snapshot: Path) -> Path:
    """与 db_snapshot._manifest_path 同规则：`{快照名}.manifest.json`。"""
    return Path(str(snapshot) + ".manifest.json")


def _split_declared(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [t.strip() for t in raw.replace("\n", ",").split(",") if t.strip()]


def check(snapshot: Path, declared: list[str], threshold: int = DEFAULT_THRESHOLD_BYTES,
          write_op: bool = False) -> dict:
    """核查单个快照的备份范围，返回结果 dict（含 verdict / reason / 明细）。

    - write_op：派单是否为**写库单**（将修改库内数据）。True 时 `full` 模式直接 FAIL
      ——规格第 3 条「写库单禁止整库复制」，须改用表级模式 `snapshot_tables()`。
      该判据优先于「full 无 full_db_reason」判据（DS-QA-368 §三-2 阻断项返工）。
    """
    res: dict = {
        "snapshot": str(snapshot),
        "verdict": "FAIL",
        "reason": "",
        "mode": None,
        "snapshot_tables": [],
        "declared_tables": list(declared),
        "missing": [],
        "extra": [],
        "bytes": None,
        "full_db_reason": None,
        "threshold_bytes": threshold,
        "write_op": write_op,
    }

    if not snapshot.exists():
        res["reason"] = f"快照文件不存在: {snapshot}"
        return res

    mpath = manifest_path(snapshot)
    if not mpath.exists():
        res["reason"] = f"无 manifest: {mpath}（快照须由 DS-DEV-728 版 db_snapshot.py 生成）"
        return res

    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        res["reason"] = f"manifest 非法 JSON: {mpath}（{e}）"
        return res

    if "mode" not in manifest:
        res["reason"] = ("manifest 缺 `mode` 字段（旧格式快照）；不默认按 full 处理，"
                         "请用 DS-DEV-728 版 db_snapshot.py 重新生成")
        return res

    mode = manifest.get("mode")
    res["mode"] = mode
    res["bytes"] = manifest.get("bytes", snapshot.stat().st_size)
    res["snapshot_tables"] = list(manifest.get("tables") or [])

    if mode == "table":
        if not declared:
            res["reason"] = "table 模式核查需要 --declared / --declared-file 提供派单声明的表清单"
            return res
        snap_set = set(res["snapshot_tables"])
        dec_set = set(declared)
        res["missing"] = sorted(dec_set - snap_set)
        res["extra"] = sorted(snap_set - dec_set)
        if res["missing"] or res["extra"]:
            parts = []
            if res["missing"]:
                parts.append(f"缺声明表 {res['missing']}")
            if res["extra"]:
                parts.append(f"多出未声明表 {res['extra']}")
            res["reason"] = "table 模式备份范围与声明不一致: " + "；".join(parts)
            return res
        res["verdict"] = "PASS"
        res["reason"] = (f"table 模式，备份表 {sorted(snap_set)} 与声明一致；"
                         f"bytes={res['bytes']:,} rows={manifest.get('rows')}")
        return res

    if mode == "full":
        reason = manifest.get("full_db_reason")
        res["full_db_reason"] = reason
        # R1 闸门（DS-QA-368 §三-2 返工）：写库单禁止整库复制，与理由是否填写无关，一律 FAIL
        if write_op:
            res["reason"] = ("写库单 + full 模式：规格第 3 条「写库单禁止整库复制」，"
                             "须改用表级模式 snapshot_tables()（db_snapshot.py --tables t1,t2）"
                             + (f"；已填 full_db_reason={reason!r} 但不豁免" if reason else ""))
            return res
        if not reason or not str(reason).strip():
            res["reason"] = "full 模式缺 `full_db_reason`（整库备份须显式声明理由）"
            return res
        if res["bytes"] is not None and res["bytes"] > threshold:
            res["verdict"] = "WARN"
            res["reason"] = (f"full 模式有理由但体积 {res['bytes']:,} B > 阈值 {threshold:,} B"
                             f"（理由：{reason}）")
            return res
        res["verdict"] = "PASS"
        res["reason"] = f"full 模式，理由：{reason}；bytes={res['bytes']:,}（≤ 阈值 {threshold:,} B）"
        return res

    res["reason"] = f"未知 mode={mode!r}（只认 table / full）"
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="备份范围核查（粗评用只读工具，DS-DEV-728）")
    ap.add_argument("--snapshot", required=True, help="快照 .db 路径")
    ap.add_argument("--declared", help="派单声明的改动表清单（逗号分隔）")
    ap.add_argument("--declared-file", help="派单声明的改动表清单文件（每行/逗号分隔）")
    ap.add_argument("--threshold-bytes", type=int, default=DEFAULT_THRESHOLD_BYTES,
                    help=f"full 模式体积告警阈值（字节，默认 {DEFAULT_THRESHOLD_BYTES} = 1 GiB）")
    ap.add_argument("--write-op", action="store_true",
                    help="派单为写库单（将修改库内数据）时必传：full 模式一律 FAIL（规格第 3 条）")
    ap.add_argument("--strict-warn", action="store_true", help="WARN 也返回非零退出码（1）")
    ap.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    args = ap.parse_args(argv)

    declared = _split_declared(args.declared)
    if args.declared_file:
        declared += _split_declared(Path(args.declared_file).read_text(encoding="utf-8"))

    res = check(Path(args.snapshot), declared, args.threshold_bytes, write_op=args.write_op)

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"VERDICT: {res['verdict']}")
        print(f"  snapshot : {res['snapshot']}")
        print(f"  mode     : {res['mode']}")
        print(f"  write_op : {res['write_op']}")
        print(f"  bytes    : {res['bytes']}")
        print(f"  reason   : {res['reason']}")

    if res["verdict"] == "FAIL":
        return 2
    if res["verdict"] == "WARN":
        return 1 if args.strict_warn else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
