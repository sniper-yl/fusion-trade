#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-277 · 写库前快照统一助手（sqlite backup API + keep=N 自动轮转）— 数据工程

根治 PM-1034 快照堆积 285G 的根因：
  - 旧：`shutil.copy2` **裸复制活库文件** —— WAL 模式下 -shm/-wal 同伴撕裂风险（dsde155 快照带
    -shm/-wal 为佐证）+ **无轮转**（实测 145 份堆积，单目录 8.3G）
  - 新：`sqlite3.Connection.backup()` **在线一致快照**（sqlite.org/backup.html 官方推荐）+
    **生成时立即轮转**（同族保留最新 keep 份，更旧连 -shm/-wal 同伴删除）+ `PRAGMA quick_check` 抽验

API：
  snapshot(db_path, out_dir, prefix="backup", keep=2, verify=True) -> Path
      写库前在线一致快照。生成 `{prefix}_{YYYYmmdd_HHMMSS}.db`（WAL 安全、无撕裂）；
      生成后立即轮转：同目录同族（正则 `{prefix}_\\d{8}_\\d{6}.db`，防家族前缀碰撞）只保留最新
      keep 份，更旧者连 -shm/-wal 同伴删除，删除逐文件记日志；verify 时 PRAGMA quick_check。
      返回新快照 Path。
  replica(src_path, dst_path) -> Path
      从【已闭合静态备份】做字节副本（供 R11 / 独立复核）。src 必须是已关闭的一致性备份文件
      （非活库），故 byte-copy 安全；此为本模块内唯一 shutil.copy2 使用点（全仓 grep 豁免点，
      理由：副本语义需字节一致，且源非活库）。返回 dst_path。
  restore(src_path, db_path) -> None
      从备份恢复进活库：用 backup API 反向（src → db_path），替代旧的 `shutil.copy2(backup, DB)`
      （旧法对 WAL 活库直写有撕裂风险）。

禁用：任何脚本不得再对活库 .db 文件直接 `shutil.copy2`；快照一律走 snapshot()。

DS-DEV-728 增补（2026-12-29）：
  - 表级模式 `snapshot_tables()`：只备份指定表（建表 DDL + 索引 + 触发器 + 数据 +
    sqlite_sequence），产出单库文件，不含其它表数据。写库单**只准用此模式**，
    整库模式须显式声明 `--full-db-reason`。
  - 每次快照（整库/表级）在同目录写 `{快照名}.manifest.json`，字段：
    `mode`（`table` / `full`）、`tables`（表名数组）、`bytes`、`rows`（各表行数）、
    `full_db_reason`，供粗评工具 `scripts/backup_scope_check.py` 判定备份范围。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

# 家族匹配：`{prefix}_YYYYMMDD_HHMMSS[NN].db`（精确正则，避免前缀子串碰撞，如 backup 不吞 backup_de082；
# `NN` 为同秒固定宽 2 位计数器，保证同秒多份时字典序=时间序）
_TS_RE = re.compile(r"^\d{8}_\d{6}(_\d{2})?\.db$")

# 同秒计数器（防同一秒生成多份快照时文件名碰撞互相覆盖）
_last_ts: list[str] = [""]
_last_n: list[int] = [0]


def _next_ts() -> str:
    """时间戳，含同秒固定宽计数器；保证文件名字典序 == 生成先后序（轮转排序正确）。"""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    if ts == _last_ts[0]:
        _last_n[0] += 1
        return f"{ts}_{_last_n[0]:02d}"
    _last_ts[0] = ts
    _last_n[0] = 0
    return ts


def _log(msg: str, log_path: Path | None = None) -> None:
    print(f"[db_snapshot] {msg}")
    if log_path is not None:
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now().isoformat()}  {msg}\n")
        except OSError:
            pass  # 日志失败不影响快照（如实静默，主结果已 stdout）


def _ts_now() -> str:
    return _next_ts()


def _family_glob(out_dir: Path, prefix: str) -> list[Path]:
    """同族快照文件（严格 `{prefix}_YYYYMMDD_HHMMSS[NN].db`）。"""
    out = []
    for p in out_dir.glob(f"{prefix}_*.db"):
        if _TS_RE.match(p.name[len(prefix) + 1:]):
            out.append(p)
    return sorted(out)


def _rotate(out_dir: Path, prefix: str, keep: int, log_path: Path | None = None) -> list[Path]:
    """同族轮转：只保留最新 keep 份，更旧连 -shm/-wal 同伴删除；返回被删文件清单。"""
    family = _family_glob(out_dir, prefix)
    deleted: list[Path] = []
    if len(family) <= keep:
        return deleted
    for old in family[:-keep]:
        for victim in [old, Path(str(old) + "-shm"), Path(str(old) + "-wal"),
                       Path(str(old) + ".manifest.json")]:
            if victim.exists():
                try:
                    victim.unlink()
                    deleted.append(victim)
                    _log(f"轮转删除 {victim.name}（保留最新 {keep} 份）", log_path)
                except OSError as e:
                    _log(f"轮转删除失败 {victim.name}: {e}", log_path)
    return deleted


def _quick_check(snapshot_path: Path) -> tuple[bool, str]:
    """PRAGMA quick_check 抽验备份完整性（只读打开快照）。"""
    con = sqlite3.connect(f"file:{snapshot_path}?mode=ro", uri=True)
    try:
        rows = con.execute("PRAGMA quick_check").fetchall()
        ok = rows == [("ok",)] or (len(rows) == 1 and rows[0][0] == "ok")
        return ok, str(rows[:1])
    finally:
        con.close()


# ---------- DS-DEV-728：manifest / 表级快照 ----------

# 整库模式逐表统计行数的大小阈值：源库超过此值则跳过逐表 count(*)
#（分钟线库等超大库禁 count(*)，避免红线误触）
_ROW_STATS_SIZE_LIMIT = 10 * 1024 ** 3  # 10 GiB


def _manifest_path(snapshot_path: str | Path) -> Path:
    """快照同目录同前缀的 manifest 路径：`{快照名}.manifest.json`。"""
    return Path(str(snapshot_path) + ".manifest.json")


def _claim_dest(out_dir: Path, prefix: str) -> Path:
    """原子占名（DS-DEV-728）：跨进程同秒并发时避免快照文件名碰撞。

    同进程内 `_ts_now()` 已带同秒计数器；但不同进程各自从 0 起，同秒首个文件名会撞。
    用 `O_CREAT|O_EXCL` 原子创建空文件占名，撞名则换下一个计数器重试。
    """
    for _ in range(500):
        cand = out_dir / f"{prefix}_{_ts_now()}.db"
        try:
            fd = os.open(cand, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            return cand
        except FileExistsError:
            continue
    raise RuntimeError(f"无法为前缀 {prefix} 分配唯一快照文件名（{out_dir} 同秒冲突过多）")


def _q(name: str) -> str:
    """SQLite 标识符双引号转义（表名来自 sqlite_master 或已校验输入）。"""
    return '"' + name.replace('"', '""') + '"'


def _count_rows(con: sqlite3.Connection, table: str) -> int:
    """单表行数（count(*)；调用方保证表小或已授权统计）。"""
    return int(con.execute(f"SELECT count(*) FROM {_q(table)}").fetchone()[0])


def _full_row_stats(con: sqlite3.Connection, db_size: int) -> tuple[dict[str, int], bool, str]:
    """整库模式逐表行数；库超过阈值时跳过逐表 count(*) 并标注原因（防误扫大库）。"""
    if db_size > _ROW_STATS_SIZE_LIMIT:
        return {}, True, (f"源库 {db_size:,} B > 阈值 {_ROW_STATS_SIZE_LIMIT:,} B，"
                          "跳过逐表 count(*)（防误扫大库）")
    names = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return {t: _count_rows(con, t) for t in names}, False, ""


def _write_manifest(snapshot_path: Path, manifest: dict, log_path: Path | None = None) -> Path:
    """写 manifest JSON（快照同目录 `{快照名}.manifest.json`，UTF-8，键按插入序便于人读）。"""
    mpath = _manifest_path(snapshot_path)
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    _log(f"manifest 写入 {mpath.name}", log_path)
    return mpath


def _verify_tables_exist(con: sqlite3.Connection, tables: list[str]) -> None:
    """校验表级模式目标表：必须存在于源库且为普通表（虚拟表不支持）。"""
    existing = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    missing = [t for t in tables if t not in existing]
    if missing:
        raise ValueError(f"表不存在于源库: {missing}（拒绝生成不完整快照）")
    for t in tables:
        sql = con.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()[0]
        if not sql or sql.lstrip().upper().startswith("CREATE VIRTUAL TABLE"):
            raise ValueError(f"表 {t} 为虚拟表/无 DDL，表级快照不支持（拒绝生成不完整快照）")


def snapshot(db_path: str | Path, out_dir: str | Path, prefix: str = "backup",
             keep: int = 2, verify: bool = True,
             log_path: str | Path | None = None,
             dest: str | Path | None = None,
             full_db_reason: str | None = None) -> Path:
    """写库前在线一致快照（sqlite3 backup API）+ 生成时立即轮转（keep 份）+ quick_check 抽验。

    - db_path：活库路径（只读打开，backup API 保证一致性，WAL 安全）
    - out_dir：快照存放目录（原位，不改存放位置，§五）
    - prefix：同族前缀（如 backup / backup_de082 / backup_xdxr）
    - keep：同族保留最新份数（默认 2）；更旧连 -shm/-wal 同伴删除
    - verify：是否 PRAGMA quick_check 抽验
    - dest：可选——指定固定目标路径（如固定名 `store_sys_margin.db` 的跨 stage 契约备份）。
            提供时忽略 out_dir/prefix 的自动命名与轮转（固定名每次覆盖，无堆积；轮转家族为空）。
            用于「既存脚本用固定名备份、不可改文件名」的站点。返回该 dest Path。
    - full_db_reason：整库模式的理由说明（DS-DEV-728 返工后：**API 层不再强制**）。
            API 层向后兼容——存量调用点（scripts/snapshot.py、dsde155_main、
            model_freshness_guardian、risk_controllers/model_health、slde147/self_alarm 等
            约 60 处）只传 db_path/out_dir/prefix，不传本参；为空时照常生成整库快照，
            manifest 记 `full_db_reason=null`，不抛异常、不阻断 20:00/21:45 定时链路。
            **CLI 层仍强制**（见 `_main()`）：`--tables` 为空且 `--full-db-reason` 缺省
            即 rc=2 且不产快照。粗评侧由 `scripts/backup_scope_check.py --write-op`
            对「写库单 + mode=full」判 FAIL（R1 闸门，见 DS-QA-368 §三-2）。
    返回：新快照 Path。
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = Path(log_path) if log_path else None

    src_path = Path(db_path)
    if not src_path.exists():
        raise FileNotFoundError(f"快照源不存在: {src_path}")

    if dest is not None:
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest_path = dest
    else:
        dest_path = _claim_dest(out_dir, prefix)
    # 打开源为只读，backup API 拷入新快照（在线一致性，无 -shm/-wal 撕裂）
    src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True, timeout=30)
    dst = sqlite3.connect(str(dest_path), timeout=30)
    try:
        with dst:
            src.backup(dst)
    finally:
        src.close()
        dst.close()

    if verify:
        ok, detail = _quick_check(dest_path)
        if not ok:
            # 抽验失败：删除坏快照并抛错（不把坏快照留作「备份」）
            dest_path.unlink(missing_ok=True)
            raise RuntimeError(f"快照 quick_check 未通过: {dest_path} {detail}")

    # manifest：整库模式逐表行数（超大库跳过 count(*)，防误扫分钟线库）
    con = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True, timeout=30)
    try:
        rows, rows_skipped, rows_skip_reason = _full_row_stats(con, src_path.stat().st_size)
    finally:
        con.close()
    _write_manifest(dest_path, {
        "mode": "full",
        "tables": [],
        "bytes": dest_path.stat().st_size,
        "rows": rows,
        # API 层不强制理由（向后兼容）：未传记 null，由粗评工具判 FAIL 提示补理由
        "full_db_reason": str(full_db_reason).strip() if full_db_reason and str(full_db_reason).strip() else None,
        "source_db": str(src_path),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "table_count": len(rows),
        "total_rows": sum(rows.values()),
        "rows_skipped": rows_skipped,
        "rows_skip_reason": rows_skip_reason,
    }, log_path)

    rotated = _rotate(out_dir, prefix, keep, log_path) if dest is None else []
    _log(f"快照生成 {dest_path.name} ({dest_path.stat().st_size:,} B) quick_check={'ok' if verify else 'skip'} "
         f"| 轮转删除 {len(rotated)} 文件，同族现存 {len(_family_glob(out_dir, prefix))} 份", log_path)
    return dest_path


def snapshot_tables(db_path: str | Path, tables: list[str], out_dir: str | Path,
                    prefix: str = "backup", keep: int = 2, verify: bool = True,
                    log_path: str | Path | None = None) -> Path:
    """表级在线一致快照（DS-DEV-728）：只备份指定表（DDL + 索引 + 触发器 + 数据 +
    sqlite_sequence），产出单库文件，**不含其它表数据**。写库单只准用此模式。

    - db_path：活库路径（只读打开，WAL 安全）
    - tables：要备份的表名列表（顺序无关；必须是已存在的普通表，虚拟表/缺表报错）
    - out_dir / prefix / keep / verify / log_path：同 snapshot()
    - 表级模式无 full_db_reason（整库理由仅整库模式需要）
    返回：新快照 Path（单库文件，仅含指定表）。
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = Path(log_path) if log_path else None
    tables = [t.strip() for t in tables if t and t.strip()]
    if not tables:
        raise ValueError("表级模式必须指定至少一张表（--tables t1,t2,...）")

    src_path = Path(db_path)
    if not src_path.exists():
        raise FileNotFoundError(f"快照源不存在: {src_path}")

    src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True, timeout=30)
    try:
        _verify_tables_exist(src, tables)
        dest_path = _claim_dest(out_dir, prefix)
        dst = sqlite3.connect(str(dest_path), uri=True, timeout=30)
        try:
            with dst:
                dst.execute("ATTACH DATABASE ? AS src", (f"file:{src_path}?mode=ro",))
                # 1) 建表 DDL + 数据（按传入顺序，先建全部表再灌数据，避免外键顺序问题）
                for t in tables:
                    ddl = src.execute(
                        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()[0]
                    dst.execute(ddl)
                for t in tables:
                    dst.execute(f"INSERT INTO main.{_q(t)} SELECT * FROM src.{_q(t)}")
                # 2) 索引（sql 非空的显式索引；隐式 autoindex 无 sql，随表自动重建）
                idx_sqls = src.execute(
                    "SELECT sql FROM sqlite_master WHERE type='index' AND sql IS NOT NULL "
                    f"AND tbl_name IN ({','.join('?' for _ in tables)})", tables).fetchall()
                for (sql,) in idx_sqls:
                    dst.execute(sql)
                # 3) 触发器
                trg_sqls = src.execute(
                    "SELECT sql FROM sqlite_master WHERE type='trigger' "
                    f"AND tbl_name IN ({','.join('?' for _ in tables)})", tables).fetchall()
                for (sql,) in trg_sqls:
                    dst.execute(sql)
                # 4) sqlite_sequence（AUTOINCREMENT 计数延续）。
                #    灌数据时 AUTOINCREMENT 已把 seq 抬到 max(rowid)，但源库可能删过行、
                #    seq 高于 max(id)；故先删后插覆盖，避免出现重复行。目标库无该表时跳过。
                try:
                    seq_rows = src.execute(
                        "SELECT name, seq FROM sqlite_sequence "
                        f"WHERE name IN ({','.join('?' for _ in tables)})", tables).fetchall()
                    for name, seq in seq_rows:
                        dst.execute("DELETE FROM sqlite_sequence WHERE name = ?", (name,))
                        dst.execute("INSERT INTO sqlite_sequence(name, seq) VALUES (?, ?)", (name, seq))
                except sqlite3.OperationalError:
                    pass  # 源库无 AUTOINCREMENT 表，无 sqlite_sequence，忽略
        finally:
            dst.close()
    finally:
        src.close()

    if verify:
        ok, detail = _quick_check(dest_path)
        if not ok:
            dest_path.unlink(missing_ok=True)
            raise RuntimeError(f"表级快照 quick_check 未通过: {dest_path} {detail}")

    # manifest：表级模式只统计指定表行数
    with sqlite3.connect(f"file:{dest_path}?mode=ro", uri=True, timeout=30) as chk:
        rows = {t: _count_rows(chk, t) for t in tables}
    _write_manifest(dest_path, {
        "mode": "table",
        "tables": tables,
        "bytes": dest_path.stat().st_size,
        "rows": rows,
        "full_db_reason": None,
        "source_db": str(src_path),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "table_count": len(tables),
        "total_rows": sum(rows.values()),
    }, log_path)

    rotated = _rotate(out_dir, prefix, keep, log_path)
    _log(f"表级快照生成 {dest_path.name} ({dest_path.stat().st_size:,} B, 表 {len(tables)} 张: "
         f"{','.join(tables)}) quick_check={'ok' if verify else 'skip'} "
         f"| 轮转删除 {len(rotated)} 文件，同族现存 {len(_family_glob(out_dir, prefix))} 份", log_path)
    return dest_path


def replica(src_path: str | Path, dst_path: str | Path) -> Path:
    """从【已闭合静态备份】做字节副本（R11/独立复核用）。

    仅此处集中使用 shutil.copy2 —— 全仓 grep 豁免点。豁免理由：
      ① 源必须是已关闭的一致性备份文件（非活库），byte-copy 无 WAL 撕裂风险；
      ② 副本语义需与原备份字节一致（供独立复核对拍 md5），不能用 backup API 重生成。
    """
    src_path, dst_path = Path(src_path), Path(dst_path)
    if not src_path.exists():
        raise FileNotFoundError(f"副本源不存在: {src_path}")
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_path, dst_path)
    _log(f"副本生成 {dst_path.name} ({dst_path.stat().st_size:,} B) 源 {src_path.name}")
    return dst_path


def restore(src_path: str | Path, db_path: str | Path) -> None:
    """从备份恢复进活库（backup API 反向），替代旧的 shutil.copy2(backup, DB)。

    backup API 拷入活库为在线一致操作；旧 copy2 对 WAL 活库直写有撕裂风险。
    """
    src_path, db_path = Path(src_path), Path(db_path)
    if not src_path.exists():
        raise FileNotFoundError(f"恢复源不存在: {src_path}")
    src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True, timeout=30)
    dst = sqlite3.connect(str(db_path), timeout=30)
    try:
        with dst:
            src.backup(dst)
    finally:
        src.close()
        dst.close()
    _log(f"恢复完成 {src_path.name} → {db_path.name}（backup API 反向）")


def _selftest() -> int:
    """内置单测：整库/表级生成 → 轮转 → manifest → quick_check → API 兼容/CLI 强制。"""
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="dsde277_selftest_"))
    test_db = tmp / "live.db"
    con = sqlite3.connect(str(test_db))
    con.execute("CREATE TABLE t(x)")
    con.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(1000)])
    con.execute("CREATE TABLE other(y)")
    con.executemany("INSERT INTO other VALUES (?)", [(i,) for i in range(10)])
    con.commit()
    con.close()

    # R3a（DS-QA-368 返工）：API 层缺 full_db_reason **不再拒绝**——存量 ~60 调用点向后兼容
    before = len(_family_glob(tmp, "selftest"))
    p_api = snapshot(test_db, tmp, prefix="selftest", keep=2, verify=True)
    after = len(_family_glob(tmp, "selftest"))
    m_api = json.loads(_manifest_path(p_api).read_text(encoding="utf-8"))
    print(f"  R3a API 缺 full_db_reason 向后兼容 ✅（快照数 {before}→{after}；"
          f"manifest.full_db_reason={m_api['full_db_reason']!r}）")
    assert after == before + 1, "R3a API 层应产出快照（存量调用点兼容）"
    assert m_api["full_db_reason"] is None, "R3a manifest 应记 null（未传理由）"

    # R3b：CLI 层缺 --full-db-reason → rc=2 且不产快照（强制点只在 CLI）
    before_cli = len(_family_glob(tmp, "selftest_cli"))
    rc_cli = _main(["--db", str(test_db), "--out-dir", str(tmp), "--prefix", "selftest_cli"])
    after_cli = len(_family_glob(tmp, "selftest_cli"))
    print(f"  R3b CLI 缺 --full-db-reason rc={rc_cli}（应 2）；快照数 {before_cli}→{after_cli}（应不增）")
    assert rc_cli == 2 and after_cli == before_cli, "R3b CLI 强制未生效"

    # R1/R2：整库模式 + full_db_reason，连续 4 份验证轮转
    paths = []
    for i in range(4):
        p = snapshot(test_db, tmp, prefix="selftest", keep=2, verify=True,
                     full_db_reason="selftest 整库基线")
        paths.append(p)
        print(f"  第{i + 1}份: {p.name}")
    family = _family_glob(tmp, "selftest")
    print(f"  最终同族快照数={len(family)}（应 ≤2，R1 ✅ 轮转生效）")
    assert len(family) <= 2, "R1 轮转未生效"
    ok, detail = _quick_check(family[-1])
    print(f"  quick_check 最新份: {detail} → {'ok ✅' if ok else 'FAIL ❌'}")
    assert ok, "R2 quick_check 失败"
    m = json.loads(_manifest_path(family[-1]).read_text(encoding="utf-8"))
    print(f"  manifest: mode={m['mode']} bytes={m['bytes']} rows={m['rows']} reason={m['full_db_reason']}")
    assert m["mode"] == "full" and m["rows"].get("t") == 1000, "整库 manifest 字段不符"

    # R4：表级模式只含指定表 + manifest mode=table
    tp = snapshot_tables(test_db, ["t"], tmp, prefix="selftest_tab", keep=2, verify=True)
    tcon = sqlite3.connect(f"file:{tp}?mode=ro", uri=True)
    tabs = {r[0] for r in tcon.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    n = tcon.execute("SELECT count(*) FROM t").fetchone()[0]
    tcon.close()
    print(f"  表级快照表集合={sorted(tabs)} 行数 t={n}（应仅 t，R4 ✅ 不含 other）")
    assert tabs == {"t"}, f"R4 表级快照混入非指定表: {tabs}"
    tm = json.loads(_manifest_path(tp).read_text(encoding="utf-8"))
    print(f"  manifest: mode={tm['mode']} tables={tm['tables']} rows={tm['rows']}")
    assert tm["mode"] == "table" and tm["tables"] == ["t"] and tm["rows"]["t"] == 1000

    # R5：表级模式缺表 → 拒绝
    try:
        snapshot_tables(test_db, ["t", "nope"], tmp, prefix="selftest_tab", keep=2)
        print("  ❌ R5 缺表未拒绝")
        raise SystemExit(1)
    except ValueError as e:
        print(f"  R5 缺表拒绝 ✅（{e}）")

    # 恢复测试（R2 反向）
    restore(family[-1], test_db)
    n = sqlite3.connect(str(test_db)).execute("SELECT COUNT(*) FROM t").fetchone()[0]
    print(f"  restore 后活库行数={n}（应=1000）")
    assert n == 1000
    import shutil as _sh
    _sh.rmtree(tmp, ignore_errors=True)
    print("  ✅ DS-DE-277/DS-DEV-728 selftest 全部通过")
    return 0


def _main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="写库前快照：整库模式须 --full-db-reason；写库单只准表级 --tables")
    parser.add_argument("--db", help="源库路径")
    parser.add_argument("--out-dir", default=".", help="快照存放目录（默认当前目录）")
    parser.add_argument("--prefix", default="backup", help="同族前缀（默认 backup）")
    parser.add_argument("--keep", type=int, default=2, help="同族保留份数（默认 2）")
    parser.add_argument("--tables", help="表级模式：逗号分隔表名；给了即只备份这些表")
    parser.add_argument("--full-db-reason", help="整库模式必填理由（表级模式勿填）")
    parser.add_argument("--dest", help="固定目标路径（整库模式专用，跨 stage 契约备份）")
    parser.add_argument("--no-verify", action="store_true", help="跳过 quick_check")
    parser.add_argument("--selftest", action="store_true", help="跑内置单测")
    args = parser.parse_args(argv)

    if args.selftest:
        return _selftest()
    if not args.db:
        parser.error("必须指定 --db 源库路径")

    if args.tables is not None:
        if args.full_db_reason:
            parser.error("--tables 与 --full-db-reason 互斥（表级模式不需要整库理由）")
        tables = [t.strip() for t in args.tables.split(",") if t.strip()]
        if not tables:
            print("[db_snapshot] 拒绝：表级模式 --tables 不能为空（写库单须列明将修改的表）",
                  file=sys.stderr)
            return 2
        try:
            p = snapshot_tables(args.db, tables, args.out_dir, prefix=args.prefix,
                                keep=args.keep, verify=not args.no_verify)
        except (ValueError, FileNotFoundError, RuntimeError) as e:
            print(f"[db_snapshot] 表级快照失败: {e}", file=sys.stderr)
            return 2
        print(f"[db_snapshot] 表级快照完成: {p}")
        return 0

    if not args.full_db_reason:
        print('[db_snapshot] 拒绝：整库模式必须提供 --full-db-reason "<理由>"'
              "（写库单只准表级模式 --tables）", file=sys.stderr)
        return 2
    try:
        p = snapshot(args.db, args.out_dir, prefix=args.prefix, keep=args.keep,
                     verify=not args.no_verify, dest=args.dest,
                     full_db_reason=args.full_db_reason)
    except (ValueError, FileNotFoundError, RuntimeError) as e:
        print(f"[db_snapshot] 整库快照失败: {e}", file=sys.stderr)
        return 2
    print(f"[db_snapshot] 整库快照完成: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))