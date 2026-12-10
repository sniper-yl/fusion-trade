#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-293 · 设置配置读写（settings_kv + settings_history）— 数据工程

六源之六「设置配置读写」的数据侧实现。口径（顾问 §六·6 + 派单 §二.6）：

  * 真实配置文件 → settings_kv（YAML 扁平为叶子键 `config.<文件>.<点分路径>`；
    JSON 整档存 `config.<文件>`，避免键爆炸、保证原样可回读）。
  * 写前读快照对比：`set --expect-old <json>` 先读当前值与快照比对，不一致即拒绝写入
    （乐观锁，杜绝覆盖他人未察觉的改动）。
  * history 记录：每次 set / soft_delete / seed 都追加 settings_history 一行（old→new）。
  * 删除项永不删除：`soft-delete` 只置 deleted=1，行与历史一律保留；本模块无物理 DELETE。

CLI：
    python scripts/dsde293/settings_kv.py seed                     # 从 config/ 真实文件播种
    python scripts/dsde293/settings_kv.py get <key>
    python scripts/dsde293/settings_kv.py list [--prefix <p>]
    python scripts/dsde293/settings_kv.py set <key> <value_json> [--expect-old <json>] [--reason <r>]
    python scripts/dsde293/settings_kv.py soft-delete <key> [--reason <r>]
    python scripts/dsde293/settings_kv.py history <key>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "fusiontrader.db"
CONFIG_DIR = ROOT / "config"

SEED_YAML_FILES = ("daily_chain.yaml", "monitor_tasks.yaml", "proxy_pool.yaml")
SEED_JSON_FILES = ("factor_weight_config.json", "factor_weight.json",
                   "factor_catalog.json", "alpha158_subset_20.json")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def value_type(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "dict"
    return "other"


def flatten(prefix: str, node, out: dict) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            flatten(f"{prefix}.{k}" if prefix else str(k), v, out)
    elif isinstance(node, list):
        out[prefix] = node
    else:
        out[prefix] = node


def file_md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def collect_config_keys(config_dir: Path = CONFIG_DIR) -> list[tuple[str, object, str, Path]]:
    """返回 [(key, value, source_file, path)]；只读真实配置文件。"""
    import yaml  # PyYAML（.venv）

    items: list[tuple[str, object, str, Path]] = []
    for name in SEED_YAML_FILES:
        p = config_dir / name
        if not p.exists():
            continue
        doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        leaves: dict = {}
        flatten(f"config.{p.stem}", doc, leaves)
        for k, v in sorted(leaves.items()):
            items.append((k, v, str(p.relative_to(ROOT)), p))
    for name in SEED_JSON_FILES:
        p = config_dir / name
        if not p.exists():
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        items.append((f"config.{p.stem}", doc, str(p.relative_to(ROOT)), p))
    return items


def seed_from_config(con: sqlite3.Connection, ts: str | None = None,
                      actor: str = "de", config_dir: Path = CONFIG_DIR) -> tuple[int, int, list, list]:
    """把真实配置文件播种进 settings_kv；同回合追加 settings_history（op=seed）。

    软删键（deleted=1）**不复活、不物理删行**：跳过播种，保留行与历史。
    """
    ts = ts or now_iso()
    items = collect_config_keys(config_dir)
    files: list[str] = []
    skipped_deleted: list[str] = []
    for key, value, src_file, path in items:
        if src_file not in files:
            files.append(src_file)
        old = con.execute("SELECT deleted FROM settings_kv WHERE key=?", (key,)).fetchone()
        if old is not None and int(old["deleted"] or 0) == 1:
            skipped_deleted.append(key)
            continue
        vj = json.dumps(value, ensure_ascii=False, sort_keys=True)
        md5 = file_md5(path)
        if old is None:
            con.execute(
                """INSERT INTO settings_kv
                   (key, value_json, value_type, source_file, source_md5, deleted, revision,
                    created_at, updated_at, updated_by)
                   VALUES (?,?,?,?,?,0,1,?,?,?)""",
                (key, vj, value_type(value), src_file, md5, ts, ts, actor))
        else:
            con.execute(
                """UPDATE settings_kv SET value_json=?, value_type=?, source_md5=?, deleted=0,
                       revision=revision+1, updated_at=?, updated_by=? WHERE key=?""",
                (vj, value_type(value), md5, ts, actor, key))
        con.execute(
            """INSERT INTO settings_history
               (key, op, old_value_json, new_value_json, at, actor, reason, source_file)
               VALUES (?,?,?,?,?,?,?,?)""",
            (key, "seed", None, vj, ts, actor, "配置文件播种（真实文件原样）", src_file))
    n_hist = con.execute("SELECT COUNT(*) FROM settings_history").fetchone()[0]
    return len(items), n_hist, files, skipped_deleted


def set_key(con: sqlite3.Connection, key: str, value, expect_old=None,
            reason: str = "", actor: str = "de", ts: str | None = None) -> dict:
    """写前读快照对比 → 写入 → history 追加。expect_old 不一致即抛错（不写）。"""
    ts = ts or now_iso()
    row = con.execute(
        "SELECT value_json, deleted, revision, source_file FROM settings_kv WHERE key=?", (key,)
    ).fetchone()
    current = row["value_json"] if row else None
    if expect_old is not None:
        exp = json.dumps(expect_old, ensure_ascii=False, sort_keys=True)
        if current != exp:
            raise RuntimeError(f"写前快照对比不一致，拒绝写入：key={key} expect_old={exp} current={current}")
    vj = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if row is None:
        con.execute(
            """INSERT INTO settings_kv
               (key, value_json, value_type, source_file, source_md5, deleted, revision,
                created_at, updated_at, updated_by)
               VALUES (?,?,?,?,NULL,0,1,?,?,?)""",
            (key, vj, value_type(value), "manual", ts, ts, actor))
    else:
        con.execute(
            """UPDATE settings_kv SET value_json=?, value_type=?, deleted=0, revision=revision+1,
                   updated_at=?, updated_by=? WHERE key=?""",
            (vj, value_type(value), ts, actor, key))
    con.execute(
        """INSERT INTO settings_history
           (key, op, old_value_json, new_value_json, at, actor, reason, source_file)
           VALUES (?,?,?,?,?,?,?,?)""",
        (key, "set", current, vj, ts, actor, reason, row["source_file"] if row else "manual"))
    return {"key": key, "old": current, "new": vj}


def soft_delete(con: sqlite3.Connection, key: str, reason: str = "",
                actor: str = "de", ts: str | None = None) -> dict:
    """删除项永不删除：只置 deleted=1 + history 一行；行本身保留。"""
    ts = ts or now_iso()
    row = con.execute("SELECT value_json, deleted FROM settings_kv WHERE key=?", (key,)).fetchone()
    if row is None:
        raise KeyError(key)
    con.execute("UPDATE settings_kv SET deleted=1, revision=revision+1, updated_at=?, updated_by=? "
                "WHERE key=?", (ts, actor, key))
    con.execute(
        """INSERT INTO settings_history
           (key, op, old_value_json, new_value_json, at, actor, reason, source_file)
           VALUES (?,?,?,?,?,?,?,?)""",
        (key, "soft_delete", row["value_json"], row["value_json"], ts, actor,
         reason or "软删除（行与历史保留，永不物理删除）", ""))
    return {"key": key, "deleted": 1, "value_kept": row["value_json"]}


def main() -> int:
    ap = argparse.ArgumentParser(description="DS-DE-293 设置配置读写")
    ap.add_argument("cmd", choices=["seed", "get", "list", "set", "soft-delete", "history"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--db", default=str(DB))
    ap.add_argument("--expect-old", default=None)
    ap.add_argument("--reason", default="")
    ap.add_argument("--prefix", default="")
    ap.add_argument("--actor", default="de")
    args = ap.parse_args()

    con = sqlite3.connect(str(args.db))
    con.row_factory = sqlite3.Row
    try:
        if args.cmd == "seed":
            ts = now_iso()
            n_keys, n_hist, files, skipped = seed_from_config(con, ts=ts, actor=args.actor)
            con.commit()
            print(json.dumps({"seeded": n_keys, "history": n_hist, "files": files,
                              "skipped_soft_deleted": skipped}, ensure_ascii=False, indent=2))
        elif args.cmd == "get":
            row = con.execute("SELECT * FROM settings_kv WHERE key=?", (args.args[0],)).fetchone()
            print(json.dumps(dict(row) if row else {"key": args.args[0], "found": False},
                             ensure_ascii=False, indent=2))
        elif args.cmd == "list":
            rows = con.execute(
                "SELECT key, value_type, deleted, revision, source_file, updated_at "
                "FROM settings_kv WHERE key LIKE ? ORDER BY key", (args.prefix + "%",)).fetchall()
            print(json.dumps([dict(r) for r in rows], ensure_ascii=False, indent=2))
        elif args.cmd == "set":
            key, raw = args.args[0], args.args[1]
            expect_old = json.loads(args.expect_old) if args.expect_old is not None else None
            try:
                res = set_key(con, key, json.loads(raw), expect_old=expect_old,
                              reason=args.reason, actor=args.actor)
            except RuntimeError as exc:
                con.rollback()
                print(json.dumps({"error": "expect_old_mismatch", "detail": str(exc)},
                                 ensure_ascii=False, indent=2))
                return 2
            con.commit()
            print(json.dumps(res, ensure_ascii=False, indent=2))
        elif args.cmd == "soft-delete":
            try:
                res = soft_delete(con, args.args[0], reason=args.reason, actor=args.actor)
            except KeyError as exc:
                con.rollback()
                print(json.dumps({"error": "key_not_found", "key": str(exc)},
                                 ensure_ascii=False, indent=2))
                return 4
            con.commit()
            print(json.dumps(res, ensure_ascii=False, indent=2))
        elif args.cmd == "history":
            rows = con.execute(
                "SELECT id, key, op, at, actor, reason FROM settings_history WHERE key=? ORDER BY id",
                (args.args[0],)).fetchall()
            print(json.dumps([dict(r) for r in rows], ensure_ascii=False, indent=2))
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
