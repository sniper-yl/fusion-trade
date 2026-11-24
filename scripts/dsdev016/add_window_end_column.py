"""DS-DEV-016 · R-1 schema 加列：factor_validation_results 加 window_end（信息闭合日）。

用途（开发 DS-DEV-016，架构 AR-065 / DS-AR-062 放行落地）：
  仅做 schema 变更——ALTER TABLE ADD COLUMN window_end TEXT（可空，存交易日 YYYY-MM-DD）。
  **不回填任何存量行 window_end**（回填归数据工程单 DS-DE-158，勿越界）。
  **ts 一字不动**（AR-064 禁回填维持）。

六步留痕（DS-DE-008 + AR-063 新判据）：
  1. 备份（--backup，SQLite 在线备份 API，一致性安全）
  2. 改前指纹（--fp-before，全库逐表）
  3. 主库 ALTER（--apply，写前先备份+指纹）
  4. 改后指纹（--fp-after）
  5. fp_diff（--diff，仅目标表 factor_validation_results 变化、unexpected=[]）
  6. 自证（--verify，只读复跑查列存在）

AR-063 新判据（本单自比对）：fp_diff 仅 target_changed=[factor_validation_results]、
unexpected=[]；加列后存量行 window_end 全 NULL（尚未回填，预期）。

红线：不回填 ts（AR-064）、不造数（window_end 由截面清单+H 推导，回填归 DS-DE-158）、
不判 gate/admission/OOS、不改因子逻辑、不起子代理。
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "dsdev016"
TARGET = "factor_validation_results"


def backup(dst: Path) -> None:
    """SQLite 在线备份 API（一致性安全，可并发）。"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    out = sqlite3.connect(str(dst))
    with out:
        src.backup(out)
    out.close()
    src.close()
    print(f"[backup] {dst} ({dst.stat().st_size} bytes)")


def fingerprint(db_path: Path) -> dict:
    """全库逐表内容指纹（行数 + md5）。"""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()]
    out = {}
    for t in tables:
        h = __import__("hashlib").md5()
        n = 0
        for row in conn.execute(f'SELECT * FROM "{t}"'):
            h.update(repr(row).encode("utf-8", errors="replace"))
            h.update(b"\n")
            n += 1
        out[t] = {"rows": n, "md5": h.hexdigest()}
    conn.close()
    return out


def apply_changes() -> None:
    """ALTER 加 window_end TEXT 列（幂等：列已存在则跳过）。不回填、不动 ts。"""
    EV.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()
    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({TARGET})").fetchall()]
    if "window_end" not in cols:
        cur.execute(f"ALTER TABLE {TARGET} ADD COLUMN window_end TEXT")
        conn.commit()
        print(f"[apply] {TARGET}: +window_end TEXT")
    else:
        print(f"[apply] {TARGET}: window_end 已存在,跳过")
    # 自证：列在、ts 未动、存量行 window_end 全 NULL（未回填，预期）
    cols2 = [r[1] for r in cur.execute(f"PRAGMA table_info({TARGET})").fetchall()]
    assert "window_end" in cols2, "window_end 列未成功添加"
    assert "ts" in cols2, "ts 列丢失（AR-064 违规）"
    n_null = cur.execute(
        f"SELECT COUNT(*) FROM {TARGET} WHERE window_end IS NULL").fetchone()[0]
    n_all = cur.execute(f"SELECT COUNT(*) FROM {TARGET}").fetchone()[0]
    print(f"[apply] 存量行 window_end NULL={n_null}/{n_all}（未回填，预期——回填归 DS-DE-158）")
    conn.close()


def diff(before: dict, after: dict) -> dict:
    only = [t for t in after if before.get(t) != after[t]]
    unexpected = [t for t in only if t != TARGET]
    return {"changed_tables": only, "unexpected": unexpected,
            "target_changed": sorted(set(only) & {TARGET})}


def verify() -> None:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    cur = conn.cursor()
    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({TARGET})").fetchall()]
    print(f"[verify] {TARGET} 列数: {len(cols)}")
    print(f"[verify] window_end 在列: {'window_end' in cols}")
    print(f"[verify] ts 在列(AR-064): {'ts' in cols}")
    print(f"[verify] fv 总行数: {cur.execute(f'SELECT COUNT(*) FROM {TARGET}').fetchone()[0]}")
    print(f"[verify] window_end 非空行数: "
          f"{cur.execute(f'SELECT COUNT(*) FROM {TARGET} WHERE window_end IS NOT NULL').fetchone()[0]}")
    conn.close()


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "--backup":
        ts = time.strftime("%Y%m%d_%H%M%S")
        backup(EV / f"backup_dsdev016_{ts}.db")
    elif cmd == "--fp-before":
        fp = fingerprint(DB)
        (EV / "fp_before.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-before] tables:", len(fp), "| target:", fp.get(TARGET))
    elif cmd == "--apply":
        apply_changes()
    elif cmd == "--fp-after":
        fp = fingerprint(DB)
        (EV / "fp_after.json").write_text(json.dumps(fp, indent=1, sort_keys=True))
        print("[fp-after] tables:", len(fp), "| target:", fp.get(TARGET))
    elif cmd == "--diff":
        b = json.loads((EV / "fp_before.json").read_text())
        a = json.loads((EV / "fp_after.json").read_text())
        d = diff(b, a)
        (EV / "fp_diff.json").write_text(json.dumps(d, indent=1))
        print(json.dumps(d, indent=1))
    elif cmd == "--verify":
        verify()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
