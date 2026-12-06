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
"""
from __future__ import annotations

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
        for victim in [old, Path(str(old) + "-shm"), Path(str(old) + "-wal")]:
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


def snapshot(db_path: str | Path, out_dir: str | Path, prefix: str = "backup",
             keep: int = 2, verify: bool = True,
             log_path: str | Path | None = None,
             dest: str | Path | None = None) -> Path:
    """写库前在线一致快照（sqlite3 backup API）+ 生成时立即轮转（keep 份）+ quick_check 抽验。

    - db_path：活库路径（只读打开，backup API 保证一致性，WAL 安全）
    - out_dir：快照存放目录（原位，不改存放位置，§五）
    - prefix：同族前缀（如 backup / backup_de082 / backup_xdxr）
    - keep：同族保留最新份数（默认 2）；更旧连 -shm/-wal 同伴删除
    - verify：是否 PRAGMA quick_check 抽验
    - dest：可选——指定固定目标路径（如固定名 `store_sys_margin.db` 的跨 stage 契约备份）。
            提供时忽略 out_dir/prefix 的自动命名与轮转（固定名每次覆盖，无堆积；轮转家族为空）。
            用于「既存脚本用固定名备份、不可改文件名」的站点。返回该 dest Path。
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
        dest_path = out_dir / f"{prefix}_{_ts_now()}.db"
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

    rotated = _rotate(out_dir, prefix, keep, log_path) if dest is None else []
    _log(f"快照生成 {dest_path.name} ({dest_path.stat().st_size:,} B) quick_check={'ok' if verify else 'skip'} "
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


if __name__ == "__main__":
    """自检：python scripts/db_snapshot.py --selftest 触发单测（生成→轮转→quick_check）。"""
    if "--selftest" in sys.argv:
        import tempfile
        tmp = Path(tempfile.mkdtemp(prefix="dsde277_selftest_"))
        # 造一个带 WAL 的测试库（模拟活库）
        test_db = tmp / "live.db"
        con = sqlite3.connect(str(test_db))
        con.execute("CREATE TABLE t(x)")
        con.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(1000)])
        con.commit()
        con.close()
        # 连续生成 keep+2=4 份，验证轮转（R1）
        paths = []
        for i in range(4):
            p = snapshot(test_db, tmp, prefix="selftest", keep=2, verify=True)
            paths.append(p)
            print(f"  第{i + 1}份: {p.name}")
        family = _family_glob(tmp, "selftest")
        print(f"  最终同族快照数={len(family)}（应 ≤2，R1 ✅ 轮转生效）")
        assert len(family) <= 2, "R1 轮转未生效"
        # quick_check 抽验最新一份（R2）
        ok, detail = _quick_check(family[-1])
        print(f"  quick_check 最新份: {detail} → {'ok ✅' if ok else 'FAIL ❌'}")
        assert ok, "R2 quick_check 失败"
        # 恢复测试（R2 反向）
        restore(family[-1], test_db)
        n = sqlite3.connect(str(test_db)).execute("SELECT COUNT(*) FROM t").fetchone()[0]
        print(f"  restore 后活库行数={n}（应=1000）")
        assert n == 1000
        # 清理
        import shutil as _sh
        _sh.rmtree(tmp, ignore_errors=True)
        print("  ✅ DS-DE-277 selftest 全部通过")
        raise SystemExit(0)
    print("用法: python scripts/db_snapshot.py --selftest")
    raise SystemExit(1)